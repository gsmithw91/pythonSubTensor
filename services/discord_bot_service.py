#!/usr/bin/env python3
"""
Discord Bot Service

Lightweight Discord bot integration to:
- Notify on OHLC snapshot completion
- Allow simple agent/orchestrator interactions via Discord commands

Environment variables:
- DISCORD_BOT_TOKEN: Bot token
- DISCORD_CHANNEL_ID: Optional default channel for notifications

Notes:
- Requires discord.py >= 2.x
- Runs in a background thread with its own asyncio loop
"""

from __future__ import annotations

import asyncio
import os
import threading
from typing import Optional, Dict, Any, List
from queue import Queue, Empty
import uuid
import requests
import time

try:
    import discord
    from discord.ext import commands
    from discord import app_commands
except Exception:
    discord = None
    commands = None
    app_commands = None

from logs.logger import setup_logger

logger = setup_logger("discord_bot", "logs/discord_bot.log")


class DiscordBotService:
    def __init__(
        self,
        token: str,
        default_channel_id: Optional[int] = None,
        orchestrator=None,
    ) -> None:
        self.token = token
        self.default_channel_id = default_channel_id
        self.orchestrator = orchestrator

        self._thread: Optional[threading.Thread] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._bot = None
        self._running = False

        # Simple outbound queue to send messages/alerts from non-async threads
        self._outbound: "Queue[Dict[str, Any]]" = Queue()
        # Session mapping for chat: channel/thread id -> session_id
        self._sessions: Dict[int, str] = {}
        self._backend_base = os.getenv("BACKEND_BASE_URL", "http://127.0.0.1:5001").rstrip("/")
        # Access control and behavior
        self._allowed_guilds = _parse_int_list(os.getenv("DISCORD_ALLOWED_GUILDS", ""))
        self._allowed_channels = _parse_int_list(os.getenv("DISCORD_ALLOWED_CHANNELS", ""))
        self._allowed_roles = _parse_str_list(os.getenv("DISCORD_ALLOWED_ROLES", ""))
        self._admin_role = os.getenv("DISCORD_ADMIN_ROLE")
        self._log_channel_id = _parse_int(os.getenv("DISCORD_LOG_CHANNEL_ID"))
        self._alert_dm_user_id = _parse_int(os.getenv("DISCORD_ALERT_DM_USER_ID"))
        self._create_threads = os.getenv("DISCORD_CREATE_THREADS", "1") in ("1","true","True")
        self._rate_limit_sec = int(os.getenv("COMMAND_RATE_LIMIT_SECONDS", "2"))
        self._last_used: Dict[int, float] = {}
        self._verbose = os.getenv("VERBOSE_TOOL_CALLS", "0") in ("1","true","True")
        self._metrics: Dict[str, int] = {"commands": 0, "errors": 0, "backfills": 0}
        # Chat relay timeout (match backend orchestrator chat timeout with buffer)
        try:
            self._chat_timeout_sec = int(
                os.getenv("DISCORD_CHAT_TIMEOUT_SECONDS")
                or os.getenv("ORCHESTRATOR_CHAT_TIMEOUT_SECONDS")
                or "120"
            )
        except Exception:
            self._chat_timeout_sec = 120
        # Admin gating for all commands/messages and DM-only for sensitive
        self._admin_user_ids = _parse_int_list(os.getenv("DISCORD_ADMIN_USER_IDS", ""))
        self._sensitive_dm_only = os.getenv("DISCORD_SENSITIVE_DM_ONLY", "1") in ("1","true","True")
        # Session persistence
        self._session_file = os.getenv("DISCORD_SESSION_PATH", "data/bot_sessions.json")
        self._load_sessions()

    def _build_bot(self):
        if discord is None:
            raise RuntimeError("discord.py is not installed. Add 'discord.py' to dependencies.")

        intents = discord.Intents.default()
        intents.message_content = True
        bot = commands.Bot(command_prefix="!", intents=intents)

        # Sync slash commands once on ready
        @bot.event
        async def on_ready():
            logger.info(f"Discord bot connected as {bot.user}")
            try:
                await bot.tree.sync()
                logger.info(f"Synced {len(bot.tree.get_commands())} slash command(s)")
            except Exception as e:
                logger.warning(f"Slash command sync failed: {e}")
            # Start background task for outbound queue
            bot.loop.create_task(self._drain_outbound())

        @bot.event
        async def on_message(message: discord.Message):
            # Ignore messages from ourselves or other bots
            if message.author.bot:
                return
            # Admin-only if configured
            if self._admin_user_ids and int(message.author.id) not in self._admin_user_ids:
                return
            # Access control: guild/channel allowlist (DMs always allowed)
            if message.guild is not None:
                if self._allowed_guilds and message.guild.id not in self._allowed_guilds:
                    return
                if self._allowed_channels and message.channel.id not in self._allowed_channels:
                    return
            # Simple per-user rate limit
            if not self._rate_ok(message.author.id):
                return
            # Determine if the bot is being addressed: mention or DM
            addressed = False
            content = message.content or ""
            if message.guild is None:
                addressed = True  # DM
            else:
                # Mention formats: <@id> or <@!id>
                mention_variants = [f"<@{bot.user.id}>", f"<@!{bot.user.id}>"] if bot.user else []
                if any(m in content for m in mention_variants):
                    addressed = True
                    for m in mention_variants:
                        content = content.replace(m, "")
                    content = content.strip()

            if not addressed:
                return

            if not content:
                return

            # Respond with orchestrator chat via backend /api/chat
            try:
                # Create a thread for conversation if configured and not already in thread
                target_channel: discord.abc.Messageable = message.channel
                if self._create_threads and message.guild is not None and isinstance(message.channel, discord.TextChannel) and message.thread is None:
                    try:
                        thread = await message.create_thread(name=f"Chat with {bot.user.name}")
                        target_channel = thread
                    except Exception as e:
                        logger.warning(f"Failed to create thread: {e}")

                async with target_channel.typing():
                    # Resolve session id per channel
                    chan_id = (target_channel.id if hasattr(target_channel, 'id') else message.channel.id)
                    session_id = self._sessions.get(chan_id)
                    if not session_id:
                        session_id = str(uuid.uuid4())
                        self._sessions[chan_id] = session_id
                        self._save_sessions()

                    def _chat():
                        url = f"{self._backend_base}/api/chat"
                        # Use longer read timeout to allow multi-agent workflows to complete
                        r = requests.post(
                            url,
                            json={"message": content, "session_id": session_id},
                            timeout=(10, self._chat_timeout_sec + 15),
                        )
                        r.raise_for_status()
                        return r.json()

                    resp = await asyncio.to_thread(_chat)
                    text = resp.get("response") or "(no response)"
                    # Discord message length cap 2000
                    for i in range(0, len(text), 1900):
                        await target_channel.send(text[i:i+1900])
                    self._metrics["commands"] += 1
                    if self._verbose:
                        meta = resp.get("orchestrator_result")
                        if isinstance(meta, dict) and meta:
                            preview = ', '.join(list(meta.keys())[:5])
                            await target_channel.send(f"(verbose) agent_results keys: {preview}")
                    await self._post_log("chat", f"{message.author} said: {content[:80]}", ok=True)
            except Exception as e:
                logger.exception("Chat handler failed: %s", e)
                await target_channel.send(f"Error: {e}")
                self._metrics["errors"] += 1
                await self._post_log("chat_error", str(e), ok=False)

        @bot.command(name="ping")
        async def ping(ctx):
            await ctx.send("pong")

        @bot.command(name="status")
        async def status_cmd(ctx):
            await ctx.send("Bot is running. Use !portfolio or !help for commands.")

        @bot.command(name="portfolio")
        async def portfolio_cmd(ctx):
            try:
                # Resolve tool
                tool = None
                if self.orchestrator is None:
                    tool = None
                elif hasattr(self.orchestrator, 'execute_agent_command'):
                    tool = getattr(self.orchestrator, 'execute_agent_command')
                elif isinstance(self.orchestrator, dict) and 'execute_agent_command' in self.orchestrator:
                    tool = self.orchestrator['execute_agent_command']

                if tool is None:
                    await ctx.send("Orchestrator not available.")
                    return
                # Example: call stake_agent get_portfolio_status
                payload = {
                    "agent_name": "stake_agent",
                    "command": "get_portfolio_status",
                    "parameters": {"include_performance": True}
                }
                if hasattr(tool, 'invoke'):
                    result = tool.invoke(payload)
                else:
                    result = tool(**payload)  # type: ignore[misc]
                if result and result.get("success", True):
                    await ctx.send("Portfolio fetched. (See logs for details)")
                else:
                    await ctx.send("Failed to fetch portfolio.")
            except Exception as e:
                logger.exception("Portfolio command failed: %s", e)
                await ctx.send(f"Error: {e}")

        @bot.command(name="agent")
        async def agent_cmd(ctx, agent_name: str, command: str, *, params: str = ""):
            """Run an agent command. Usage: !agent stake_agent get_portfolio_status {""}"""
            try:
                # Resolve tool
                tool = None
                if self.orchestrator is None:
                    tool = None
                elif hasattr(self.orchestrator, 'execute_agent_command'):
                    tool = getattr(self.orchestrator, 'execute_agent_command')
                elif isinstance(self.orchestrator, dict) and 'execute_agent_command' in self.orchestrator:
                    tool = self.orchestrator['execute_agent_command']

                if tool is None:
                    await ctx.send("Orchestrator not available.")
                    return
                import json
                parameters = json.loads(params) if params.strip() else {}
                payload = {
                    "agent_name": agent_name,
                    "command": command,
                    "parameters": parameters,
                }
                if hasattr(tool, 'invoke'):
                    result = tool.invoke(payload)
                else:
                    result = tool(**payload)  # type: ignore[misc]
                ok = result and result.get("success", True)
                await ctx.send(f"Agent '{agent_name}.{command}' => {'ok' if ok else 'failed'}")
            except Exception as e:
                logger.exception("Agent command failed: %s", e)
                await ctx.send(f"Error: {e}")

        self._bot = bot

        # ----- Slash Commands -----
        @bot.tree.command(name="ping", description="Health check")
        async def ping_slash(interaction: discord.Interaction):
            await interaction.response.send_message("pong")

        @bot.tree.command(name="status", description="Bot status")
        async def status_slash(interaction: discord.Interaction):
            await interaction.response.send_message("Bot is running. Use /portfolio or /agent.")

        @bot.tree.command(name="portfolio", description="Get portfolio status via stake_agent")
        async def portfolio_slash(interaction: discord.Interaction):
            await interaction.response.defer()
            try:
                if not self._interaction_allowed(interaction):
                    await interaction.followup.send("Not authorized for this command.")
                    return

                # Prefer direct tool call for structured output and reliability
                def _fetch_portfolio():
                    try:
                        from tools.tools_stake_enhanced import get_portfolio_status as _get_portfolio
                        return _get_portfolio.invoke({"include_performance": True})
                    except Exception as _e:
                        return {"success": False, "error": str(_e)}

                result = await asyncio.to_thread(_fetch_portfolio)
                ok = bool(result and result.get("success", False))

                # Build concise summary if available
                summary = None
                try:
                    data = result.get("data", {}) if isinstance(result, dict) else {}
                    port = data.get("portfolio", {})
                    psum = port.get("portfolio_summary", {})
                    total_staked = psum.get("total_staked")
                    free_bal = psum.get("available_balance")
                    total_val = psum.get("total_value")
                    pos_count = psum.get("position_count")
                    if all(v is not None for v in (total_staked, free_bal, total_val, pos_count)):
                        summary = f"Staked: {float(total_staked):.6f} TAO | Free: {float(free_bal):.6f} TAO | Total: {float(total_val):.6f} TAO | Positions: {int(pos_count)}"
                except Exception:
                    summary = None

                if ok and summary:
                    await interaction.followup.send(f"Portfolio fetched. {summary}")
                elif ok:
                    await interaction.followup.send("Portfolio fetched.")
                else:
                    err = result.get("error") if isinstance(result, dict) else None
                    await interaction.followup.send(f"Failed to fetch portfolio.{f' Error: {err}' if err else ''}")

                self._metrics["commands"] += 1
                await self._post_log("/portfolio", f"ok={ok}", ok=ok)
            except Exception as e:
                logger.exception("/portfolio failed: %s", e)
                await interaction.followup.send(f"Error: {e}")
                self._metrics["errors"] += 1
                await self._post_log("/portfolio_error", str(e), ok=False)

        @bot.tree.command(name="returns", description="Quick returns summary (last hour) for subnets")
        async def returns_slash(
            interaction: discord.Interaction,
            scope: str = "staked",  # staked|all
            res_hint: str = "1m",
            top_n: int = 10,
            mode: str = "gainers",  # gainers|decliners|volatility|all
        ):
            await interaction.response.defer()
            try:
                if not self._interaction_allowed(interaction):
                    await interaction.followup.send("Not authorized for this command.")
                    return

                # Resolve netuids based on scope
                netuids: List[int] = []
                if scope.lower() == "staked":
                    try:
                        from tools.tools_stake_enhanced import get_portfolio_status as _get_portfolio
                        port = await asyncio.to_thread(lambda: _get_portfolio.invoke({}))
                        positions = (
                            port.get("data", {})
                            .get("portfolio", {})
                            .get("positions", [])
                            if isinstance(port, dict)
                            else []
                        )
                        netuids = sorted({int(p.get("netuid")) for p in positions if p.get("netuid") is not None})
                    except Exception:
                        netuids = []

                # Call quick returns summary tool
                def _returns():
                    from tools.tools_returns_quick import quick_returns_summary
                    payload = {"timeframe": "1h", "res_hint": res_hint, "top_n": int(top_n), "mode": mode}
                    if netuids:
                        payload["netuids"] = netuids
                    return quick_returns_summary.invoke(payload) if hasattr(quick_returns_summary, 'invoke') else quick_returns_summary(**payload)

                result = await asyncio.to_thread(_returns)
                ok = bool(result and result.get("success", False))

                if ok:
                    msg = result.get("message") or "Quick returns summary ready."
                    # keep message concise for Discord
                    await interaction.followup.send(msg[:1900])
                    await self._post_log("/returns", f"ok=True scope={scope} res={res_hint} top_n={top_n} mode={mode}", ok=True)
                else:
                    await interaction.followup.send(f"Failed to compute returns. {result.get('error','')} ")
                    await self._post_log("/returns_error", str(result.get('error')), ok=False)
            except Exception as e:
                logger.exception("/returns failed: %s", e)
                await interaction.followup.send(f"Error: {e}")
                await self._post_log("/returns_error", str(e), ok=False)

        @bot.tree.command(name="agent", description="Run an agent command")
        async def agent_slash(
            interaction: discord.Interaction,
            agent_name: str,
            command: str,
            params_json: str = "",
        ):
            await interaction.response.defer()
            try:
                if not self._interaction_allowed(interaction):
                    await interaction.followup.send("Not authorized for this command.")
                    return
                tool = None
                if self.orchestrator is None:
                    tool = None
                elif hasattr(self.orchestrator, 'execute_agent_command'):
                    tool = getattr(self.orchestrator, 'execute_agent_command')
                elif isinstance(self.orchestrator, dict) and 'execute_agent_command' in self.orchestrator:
                    tool = self.orchestrator['execute_agent_command']
                if tool is None:
                    await interaction.followup.send("Orchestrator not available.")
                    return
                import json
                parameters = json.loads(params_json) if params_json.strip() else {}
                payload = {"agent_name": agent_name, "command": command, "parameters": parameters}
                if hasattr(tool, 'invoke'):
                    result = tool.invoke(payload)
                else:
                    result = tool(**payload)  # type: ignore[misc]
                ok = result and result.get("success", True)
                await interaction.followup.send(f"Agent '{agent_name}.{command}' => {'ok' if ok else 'failed'}")
                self._metrics["commands"] += 1
                await self._post_log("/agent", f"{agent_name}.{command}", ok=ok)
            except Exception as e:
                logger.exception("/agent failed: %s", e)
                await interaction.followup.send(f"Error: {e}")
                self._metrics["errors"] += 1
                await self._post_log("/agent_error", str(e), ok=False)

        # ----- Presets listing -----
        @bot.tree.command(name="presets", description="List available OHLC backfill presets")
        async def presets_slash(interaction: discord.Interaction):
            await interaction.response.defer()
            try:
                data = await asyncio.to_thread(lambda: requests.get(f"{self._backend_base}/api/services/ohlc/backfill/presets", timeout=15).json())
                presets = data.get("presets", {})
                embed = discord.Embed(title="OHLC Presets", color=0x2b7)
                for name, cfg in presets.items():
                    embed.add_field(name=name, value=f"{cfg.get('description','')}\nHours: {cfg.get('hours_from_end')} | Res: {cfg.get('res')}", inline=False)
                await interaction.followup.send(embed=embed)
                self._metrics["commands"] += 1
            except Exception as e:
                logger.exception("/presets failed: %s", e)
                await interaction.followup.send(f"Error: {e}")
                self._metrics["errors"] += 1
                await self._post_log("/presets_error", str(e), ok=False)

        # ----- Preset backfill with choices -----
        @bot.tree.command(name="preset_backfill", description="Backfill using a preset")
        @app_commands.describe(preset="Choose a preset", netuids="Optional CSV of subnet IDs")
        @app_commands.choices(preset=[
            app_commands.Choice(name="last_1h_1m", value="last_1h_1m"),
            app_commands.Choice(name="last_24h_1h", value="last_24h_1h"),
            app_commands.Choice(name="last_7d_4h", value="last_7d_4h"),
            app_commands.Choice(name="last_30d_1d", value="last_30d_1d"),
        ])
        async def preset_backfill_slash(interaction: discord.Interaction, preset: app_commands.Choice[str], netuids: str = ""):
            await interaction.response.defer()
            try:
                if not self._interaction_allowed(interaction):
                    await interaction.followup.send("Not authorized for this command.")
                    return
                payload = {"preset": preset.value}
                if netuids.strip():
                    ids = [int(x) for x in netuids.replace(" ", "").split(",") if x]
                    payload["netuids"] = ids
                def _call():
                    r = requests.post(f"{self._backend_base}/api/services/ohlc/backfill/preset", json=payload, timeout=600)
                    r.raise_for_status()
                    return r.json()
                result = await asyncio.to_thread(_call)
                embed = _embed_backfill_result(result)
                view = _preset_action_view(self._backend_base)
                await interaction.followup.send(embed=embed, view=view)
                self._metrics["commands"] += 1
                self._metrics["backfills"] += 1
                await self._post_log("/preset_backfill", f"preset={preset.value}", ok=True)
            except Exception as e:
                logger.exception("/preset_backfill failed: %s", e)
                await interaction.followup.send(f"Error: {e}")
                self._metrics["errors"] += 1
                await self._post_log("/preset_backfill_error", str(e), ok=False)

        # ----- Modal-based backfill -----
        from discord import ui
        class BackfillModal(ui.Modal, title="OHLC Backfill"):
            hours = ui.TextInput(label="Hours from end", placeholder="e.g., 6", required=True)
            res = ui.TextInput(label="Resolution", placeholder="1m,5m,15m,1h,4h,1d", required=True, default="1m")
            netuids = ui.TextInput(label="Subnet IDs (CSV)", required=False, placeholder="62,83,93")

            def __init__(self, outer):
                super().__init__()
                self._outer = outer

            async def on_submit(self, interaction: discord.Interaction):
                await interaction.response.defer()
                try:
                    if not self._outer._interaction_allowed(interaction):
                        await interaction.followup.send("Not authorized for this command.")
                        return
                    payload: Dict[str, Any] = {
                        "hours_from_end": int(str(self.hours).strip()),
                        "res": str(self.res).strip(),
                    }
                    if str(self.netuids).strip():
                        ids = [int(x) for x in str(self.netuids).replace(" ", "").split(",") if x]
                        payload["netuids"] = ids
                    def _call():
                        r = requests.post(f"{self._outer._backend_base}/api/services/ohlc/backfill", json=payload, timeout=1200)
                        r.raise_for_status()
                        return r.json()
                    result = await asyncio.to_thread(_call)
                    embed = _embed_backfill_result(result)
                    view = _preset_action_view(self._outer._backend_base)
                    await interaction.followup.send(embed=embed, view=view)
                    self._outer._metrics["commands"] += 1
                    self._outer._metrics["backfills"] += 1
                    await self._outer._post_log("/backfill", f"hours={payload.get('hours_from_end')} res={payload.get('res')}", ok=True)
                except Exception as e:
                    logger.exception("Backfill modal failed: %s", e)
                    await interaction.followup.send(f"Error: {e}")
                    self._outer._metrics["errors"] += 1
                    await self._outer._post_log("/backfill_error", str(e), ok=False)

        @bot.tree.command(name="backfill", description="Backfill with custom parameters (modal)")
        async def backfill_slash(interaction: discord.Interaction):
            try:
                if not self._interaction_allowed(interaction):
                    await interaction.response.send_message("Not authorized for this command.", ephemeral=True)
                    return
                modal = BackfillModal(self)
                await interaction.response.send_modal(modal)
            except Exception as e:
                logger.exception("/backfill modal failed: %s", e)
                try:
                    await interaction.response.send_message(f"Error: {e}", ephemeral=True)
                except Exception:
                    pass

        # ----- Stake modal -----
        class StakeModal(ui.Modal, title="Stake to Subnet"):
            netuid = ui.TextInput(label="Subnet ID", placeholder="e.g., 83", required=True)
            amount = ui.TextInput(label="Amount (TAO)", placeholder="e.g., 0.1", required=True)
            wallet_name = ui.TextInput(label="Wallet Name (optional)", required=False)
            wallet_hotkey = ui.TextInput(label="Hotkey (optional)", required=False)

            def __init__(self, outer):
                super().__init__()
                self._outer = outer

            async def on_submit(self, interaction: discord.Interaction):
                await interaction.response.defer()
                try:
                    if not self._outer._interaction_allowed(interaction):
                        await interaction.followup.send("Not authorized for this command.")
                        return
                    tool = None
                    if self._outer.orchestrator is None:
                        tool = None
                    elif hasattr(self._outer.orchestrator, 'execute_agent_command'):
                        tool = getattr(self._outer.orchestrator, 'execute_agent_command')
                    elif isinstance(self._outer.orchestrator, dict) and 'execute_agent_command' in self._outer.orchestrator:
                        tool = self._outer.orchestrator['execute_agent_command']
                    if tool is None:
                        await interaction.followup.send("Orchestrator not available.")
                        return
                    params: Dict[str, Any] = {
                        "netuid": int(str(self.netuid).strip()),
                        "amount": str(self.amount).strip(),
                    }
                    if str(self.wallet_name).strip():
                        params["wallet_name"] = str(self.wallet_name).strip()
                    if str(self.wallet_hotkey).strip():
                        params["wallet_hotkey"] = str(self.wallet_hotkey).strip()
                    payload = {
                        "agent_name": "stake_agent",
                        "command": "stake",
                        "parameters": params,
                    }
                    result = await asyncio.to_thread(lambda: tool.invoke(payload) if hasattr(tool, 'invoke') else tool(**payload))
                    ok = result and result.get("success", True)
                    msg = "Stake submitted." if ok else f"Stake failed: {result.get('error')}"
                    await interaction.followup.send(msg)
                    self._outer._metrics["commands"] += 1
                    await self._outer._post_log("/stake", f"netuid={params.get('netuid')} amount={params.get('amount')}", ok=ok)
                except Exception as e:
                    logger.exception("Stake modal failed: %s", e)
                    await interaction.followup.send(f"Error: {e}")
                    self._outer._metrics["errors"] += 1
                    await self._outer._post_log("/stake_error", str(e), ok=False)

        @bot.tree.command(name="stake", description="Stake TAO to a subnet (modal)")
        async def stake_slash(interaction: discord.Interaction):
            try:
                if not self._interaction_allowed(interaction):
                    await interaction.response.send_message("Not authorized for this command.", ephemeral=True)
                    return
                modal = StakeModal(self)
                await interaction.response.send_modal(modal)
            except Exception as e:
                logger.exception("/stake modal failed: %s", e)
                try:
                    await interaction.response.send_message(f"Error: {e}", ephemeral=True)
                except Exception:
                    pass

        # ----- Stake quick (slash options with autocomplete) -----
        @bot.tree.command(name="stake_quick", description="Stake TAO to a subnet (quick form with autocomplete)")
        @app_commands.describe(netuid="Subnet ID", amount="Amount (TAO)", wallet_name="Optional wallet name", wallet_hotkey="Optional hotkey")
        async def stake_quick_slash(
            interaction: discord.Interaction,
            netuid: str,
            amount: str,
            wallet_name: str = "",
            wallet_hotkey: str = "",
        ):
            await interaction.response.defer()
            try:
                t0 = time.time()
                if not self._interaction_allowed(interaction) or not self._sensitive_allowed(interaction):
                    await interaction.followup.send("Not authorized for this command.")
                    return
                # Resolve orchestrator tool
                tool = None
                if self.orchestrator is None:
                    tool = None
                elif hasattr(self.orchestrator, 'execute_agent_command'):
                    tool = getattr(self.orchestrator, 'execute_agent_command')
                elif isinstance(self.orchestrator, dict) and 'execute_agent_command' in self.orchestrator:
                    tool = self.orchestrator['execute_agent_command']
                if tool is None:
                    await interaction.followup.send("Orchestrator not available.")
                    return
                params: Dict[str, Any] = {
                    "netuid": int(str(netuid).strip()),
                    "amount": str(amount).strip(),
                }
                if wallet_name.strip():
                    params["wallet_name"] = wallet_name.strip()
                if wallet_hotkey.strip():
                    params["wallet_hotkey"] = wallet_hotkey.strip()
                payload = {"agent_name": "stake_agent", "command": "stake", "parameters": params}
                result = await asyncio.to_thread(lambda: tool.invoke(payload) if hasattr(tool, 'invoke') else tool(**payload))
                ok = result and result.get("success", True)
                msg = "Stake submitted." if ok else f"Stake failed: {result.get('error')}"
                await interaction.followup.send(msg)
                self._metrics["commands"] += 1
                await self._post_log("/stake_quick", f"netuid={params.get('netuid')} amount={params.get('amount')} | dur={time.time()-t0:.2f}s", ok=ok)
            except Exception as e:
                logger.exception("/stake_quick failed: %s", e)
                await interaction.followup.send(f"Error: {e}")
                self._metrics["errors"] += 1
                await self._post_log("/stake_quick_error", str(e), ok=False)

        async def _fetch_subnets_live_names() -> List[str]:
            try:
                data = requests.get(f"{self._backend_base}/api/subnets/live/preview", timeout=10).json()
                rows = data.get("rows") or []
                names: List[str] = []
                for r in rows:
                    try:
                        n = int(r.get("netuid"))
                        name = r.get("subnet_name") or f"SUB-{n}"
                        names.append(f"{n} | {name}")
                    except Exception:
                        continue
                # Deduplicate and limit
                seen = set()
                uniq = []
                for s in names:
                    if s not in seen:
                        seen.add(s)
                        uniq.append(s)
                return uniq[:100]
            except Exception:
                return ["62 | Ridges","83 | CliqueAI","93 | Bitcast","36 | Datura","18 | Mimic"]

        @stake_quick_slash.autocomplete("netuid")
        async def stake_netuid_autocomplete(interaction: discord.Interaction, current: str) -> List[app_commands.Choice[str]]:
            try:
                options = await asyncio.to_thread(_fetch_subnets_live_names)
                cur = (current or "").lower()
                filtered = [o for o in options if cur in o.lower()]
                choices: List[app_commands.Choice[str]] = []
                for o in filtered[:20]:
                    val = o.split("|")[0].strip()
                    choices.append(app_commands.Choice(name=o, value=val))
                return choices
            except Exception:
                return []
        # ----- Services status -----
        @bot.tree.command(name="services", description="Show backend services status")
        async def services_slash(interaction: discord.Interaction):
            await interaction.response.defer(ephemeral=True)
            try:
                def _fetch(url):
                    r = requests.get(url, timeout=10)
                    r.raise_for_status()
                    return r.json()
                status = await asyncio.to_thread(_fetch, f"{self._backend_base}/api/status")
                ohlc = await asyncio.to_thread(_fetch, f"{self._backend_base}/api/services/ohlc-minute/status")
                botstat = await asyncio.to_thread(_fetch, f"{self._backend_base}/api/services/discord-bot/status")
                embed = discord.Embed(title="Services Status", color=0x4fc3f7)
                embed.add_field(name="Server", value=f"Uptime: {int(status.get('server_uptime',0))}s\nAgents: {status.get('active_agents',0)}", inline=True)
                svc = status.get('services',{}).get('ohlc_minute',{})
                embed.add_field(name="OHLC Service", value=f"Running: {svc.get('running')}\nInterval: {svc.get('interval_seconds')}\nLast: {svc.get('last_cycle','-')}", inline=True)
                bsvc = botstat.get('service',{}) if botstat.get('success') else {}
                embed.add_field(name="Discord Bot", value=f"Running: {bsvc.get('running')}\nDefault Channel: {bsvc.get('default_channel_id','-')}", inline=True)
                await interaction.followup.send(embed=embed, ephemeral=True)
                self._metrics["commands"] += 1
                await self._post_log("/services", "ok", ok=True)
            except Exception as e:
                logger.exception("/services failed: %s", e)
                await interaction.followup.send(f"Error: {e}", ephemeral=True)
                self._metrics["errors"] += 1
                await self._post_log("/services_error", str(e), ok=False)

        # ----- Help -----
        @bot.tree.command(name="help", description="Show bot commands and examples")
        async def help_slash(interaction: discord.Interaction):
            embed = discord.Embed(title="Bot Help", color=0x90caf9)
            embed.add_field(name="Chat", value="Mention me or DM to chat.", inline=False)
            embed.add_field(name="Presets", value="/presets, /preset_backfill preset:<pick> [netuids:CSV]", inline=False)
            embed.add_field(name="Backfill Modal", value="/backfill → enter hours/res/netuids", inline=False)
            embed.add_field(name="Stake Modal", value="/stake → enter netuid/amount [wallet/hotkey]", inline=False)
            embed.add_field(name="Agent Runner", value="/agent agent_name:<name> command:<cmd> params_json:{...}", inline=False)
            embed.add_field(name="Services", value="/services → system health", inline=False)
            embed.add_field(name="Examples", value="preset: last_24h_1h | backfill: hours=2,res=1m,netuids=62,83,93 | agent: data_loader_agent ohlc_backfill_preset_tool {preset:'last_24h_1h'}", inline=False)
            await interaction.response.send_message(embed=embed, ephemeral=True)

        @bot.tree.command(name="whoami", description="Show your Discord user ID")
        async def whoami_slash(interaction: discord.Interaction):
            await interaction.response.send_message(f"Your ID: {interaction.user.id}", ephemeral=True)

        @bot.tree.command(name="config", description="Show bot config flags (no secrets)")
        async def config_slash(interaction: discord.Interaction):
            embed = discord.Embed(title="Bot Config", color=0x81c784)
            embed.add_field(name="Threads", value=str(self._create_threads), inline=True)
            embed.add_field(name="Rate Limit (s)", value=str(self._rate_limit_sec), inline=True)
            embed.add_field(name="Verbose", value=str(self._verbose), inline=True)
            embed.add_field(name="Admin Users", value=",".join([str(x) for x in getattr(self, '_admin_user_ids', [])]) or '-', inline=False)
            embed.add_field(name="Sensitive DM Only", value=str(getattr(self, '_sensitive_dm_only', True)), inline=True)
            embed.add_field(name="Log Channel", value=str(self._log_channel_id or '-'), inline=True)
            embed.add_field(name="Alert DM User", value=str(self._alert_dm_user_id or '-'), inline=True)
            await interaction.response.send_message(embed=embed, ephemeral=True)

        # ----- Autocomplete for /agent -----
        async def _fetch_agents() -> List[str]:
            try:
                data = requests.get(f"{self._backend_base}/api/orchestrator/agents", timeout=10).json()
                agents = list((data.get("agents") or {}).keys())
                return agents
            except Exception:
                return ["strategy_agent","data_loader_agent","subnet_data_agent","stake_agent","analysis_agent","decision_agent","database_agent"]

        @agent_slash.autocomplete("agent_name")
        async def agent_name_autocomplete(interaction: discord.Interaction, current: str) -> List[app_commands.Choice[str]]:
            names = await asyncio.to_thread(_fetch_agents)
            current_lower = (current or "").lower()
            filtered = [n for n in names if current_lower in n.lower()]
            return [app_commands.Choice(name=n, value=n) for n in filtered[:20]]

        async def _fetch_agent_commands(name: str) -> List[str]:
            try:
                data = requests.get(f"{self._backend_base}/api/orchestrator/agent/{name}/info", timeout=10).json()
                cmds = data.get("available_commands") or []
                return cmds
            except Exception:
                return []

        @agent_slash.autocomplete("command")
        async def command_autocomplete(interaction: discord.Interaction, current: str) -> List[app_commands.Choice[str]]:
            try:
                agent_name = getattr(interaction.namespace, 'agent_name', '') or ''
            except Exception:
                agent_name = ''
            cmds = await asyncio.to_thread(_fetch_agent_commands, agent_name) if agent_name else []
            current_lower = (current or "").lower()
            filtered = [c for c in cmds if current_lower in c.lower()]
            return [app_commands.Choice(name=c, value=c) for c in filtered[:20]]

        # Dynamic preset autocomplete command
        @bot.tree.command(name="preset_backfill_auto", description="Backfill using a preset (dynamic autocomplete)")
        @app_commands.describe(preset_name="Preset name", netuids="Optional CSV of subnet IDs")
        async def preset_backfill_auto(interaction: discord.Interaction, preset_name: str, netuids: str = ""):
            await interaction.response.defer()
            try:
                if not self._interaction_allowed(interaction) or not self._sensitive_allowed(interaction):
                    await interaction.followup.send("Not authorized for this command.")
                    return
                payload: Dict[str, Any] = {"preset": preset_name}
                if netuids.strip():
                    ids = [int(x) for x in netuids.replace(" ", "").split(",") if x]
                    payload["netuids"] = ids
                def _call():
                    r = requests.post(f"{self._backend_base}/api/services/ohlc/backfill/preset", json=payload, timeout=600)
                    r.raise_for_status()
                    return r.json()
                result = await asyncio.to_thread(_call)
                embed = _embed_backfill_result(result)
                view = _preset_action_view(self._backend_base)
                await interaction.followup.send(embed=embed, view=view)
                self._metrics["commands"] += 1
                self._metrics["backfills"] += 1
                await self._post_log("/preset_backfill_auto", f"preset={preset_name}", ok=True)
            except Exception as e:
                logger.exception("/preset_backfill_auto failed: %s", e)
                await interaction.followup.send(f"Error: {e}")
                self._metrics["errors"] += 1
                await self._post_log("/preset_backfill_auto_error", str(e), ok=False)

        @preset_backfill_auto.autocomplete("preset_name")
        async def preset_name_autocomplete(interaction: discord.Interaction, current: str) -> List[app_commands.Choice[str]]:
            try:
                data = await asyncio.to_thread(lambda: requests.get(f"{self._backend_base}/api/services/ohlc/backfill/presets", timeout=10).json())
                names = list((data.get('presets') or {}).keys())
            except Exception:
                names = ["last_1h_1m","last_24h_1h","last_7d_4h","last_30d_1d"]
            cur = (current or "").lower()
            filtered = [n for n in names if cur in n.lower()]
            return [app_commands.Choice(name=n, value=n) for n in filtered[:20]]

    async def _drain_outbound(self):
        await asyncio.sleep(0.1)
        while self._running:
            try:
                item = self._outbound.get(timeout=0.5)
            except Empty:
                await asyncio.sleep(0.1)
                continue
            try:
                if item.get("type") == "message":
                    await self._send_message_async(item["content"], item.get("channel_id"))
                elif item.get("type") == "ohlc_summary":
                    await self._send_ohlc_summary_async(item["summary"], item.get("channel_id"))
            except Exception as e:
                logger.exception("Outbound processing error: %s", e)

    async def _send_message_async(self, content: str, channel_id: Optional[int] = None):
        chan = await self._resolve_channel(channel_id)
        if chan is not None:
            await chan.send(content)

    async def _send_ohlc_summary_async(self, summary: Dict[str, Any], channel_id: Optional[int] = None):
        embed = discord.Embed(title="OHLC Snapshot Complete", color=0x58b9ff)
        embed.add_field(name="Files", value=str(summary.get('files')), inline=True)
        embed.add_field(name="Rows", value=str(summary.get('rows')), inline=True)
        embed.add_field(name="Imported Rows", value=str(summary.get('imported_rows')), inline=True)
        embed.add_field(name="Snapshot Dir", value=str(summary.get('snapshot_dir')), inline=False)
        view = _preset_action_view(self._backend_base)
        # Send to default or specified channel
        chan = await self._resolve_channel(channel_id)
        if chan is not None:
            await chan.send(embed=embed, view=view)
        # Optional DM alert
        if self._alert_dm_user_id:
            try:
                user = await self._bot.fetch_user(self._alert_dm_user_id)
                await user.send(embed=embed, view=view)
            except Exception as e:
                logger.warning(f"Failed to DM alert: {e}")

    async def _resolve_channel(self, channel_id: Optional[int]):
        cid = int(channel_id or self.default_channel_id or 0)
        if cid and self._bot is not None:
            chan = self._bot.get_channel(cid)
            if chan is None:
                # Try fetching
                try:
                    chan = await self._bot.fetch_channel(cid)
                except Exception:
                    chan = None
            return chan
        return None

    def _save_sessions(self) -> None:
        try:
            os.makedirs(os.path.dirname(self._session_file), exist_ok=True)
            import json
            with open(self._session_file, 'w') as f:
                json.dump(self._sessions, f)
        except Exception as e:
            logger.warning(f"Failed to save sessions: {e}")

    def _load_sessions(self) -> None:
        try:
            import json
            if os.path.exists(self._session_file):
                with open(self._session_file, 'r') as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        self._sessions = {int(k): str(v) for k, v in data.items()}
        except Exception as e:
            logger.warning(f"Failed to load sessions: {e}")

    def _interaction_allowed(self, interaction: 'discord.Interaction') -> bool:
        try:
            # DMs allowed
            if interaction.guild is None:
                return True
            # Admin-only if configured
            if self._admin_user_ids and int(interaction.user.id) not in self._admin_user_ids:
                return False
            # Guild allowlist
            if self._allowed_guilds and interaction.guild.id not in self._allowed_guilds:
                return False
            # Channel allowlist
            if self._allowed_channels and interaction.channel_id not in self._allowed_channels:
                return False
            # Role allowlist
            if self._allowed_roles:
                role_names = {r.name for r in getattr(interaction.user, 'roles', [])}
                if not any(r in role_names for r in self._allowed_roles):
                    return False
            return True
        except Exception:
            return True

    def _sensitive_allowed(self, interaction: 'discord.Interaction') -> bool:
        """DM-only and/or admin user gating for sensitive commands (stake/backfill)."""
        try:
            # DM-only if configured
            if self._sensitive_dm_only and interaction.guild is not None:
                return False
            # If admin_user_ids configured, enforce membership
            if self._admin_user_ids:
                return int(interaction.user.id) in self._admin_user_ids
            return True
        except Exception:
            return False

    def _rate_ok(self, user_id: int) -> bool:
        try:
            now = time.monotonic()
        except Exception:
            now = time.time()
        last = self._last_used.get(user_id, 0.0)
        if now - last < max(0, self._rate_limit_sec):
            return False
        self._last_used[user_id] = now
        return True

    def notify_message(self, content: str, channel_id: Optional[int] = None):
        self._outbound.put({"type": "message", "content": content, "channel_id": channel_id})

    def notify_ohlc_summary(self, summary: Dict[str, Any], channel_id: Optional[int] = None):
        self._outbound.put({"type": "ohlc_summary", "summary": summary, "channel_id": channel_id})

    def start(self) -> bool:
        if self._running:
            return False
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        return True

    def _run_loop(self):
        try:
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)
            self._build_bot()
            self._loop.run_until_complete(self._bot.start(self.token))
        except Exception as e:
            logger.exception("Discord bot crashed: %s", e)
        finally:
            self._running = False

    def stop(self) -> bool:
        if not self._running:
            return False
        self._running = False
        try:
            if self._bot:
                coro = self._bot.close()
                if self._loop:
                    asyncio.run_coroutine_threadsafe(coro, self._loop)
        except Exception:
            pass
        return True

    def status(self) -> Dict[str, Any]:
        return {
            "running": self._running,
            "default_channel_id": self.default_channel_id,
            "orchestrator_attached": bool(self.orchestrator),
            "metrics": self._metrics,
        }

    async def _post_log(self, title: str, description: str, ok: bool = True):
        """Post a log message to the configured log channel"""
        try:
            if not self._log_channel_id:
                return
            chan = await self._resolve_channel(self._log_channel_id)
            if not chan:
                return
            color = 0x43a047 if ok else 0xe53935
            embed = discord.Embed(title=title, description=description[:1900], color=color)
            await chan.send(embed=embed)
        except Exception:
            pass


# ---------- Helpers ----------
def _parse_int(val: Optional[str]) -> Optional[int]:
    try:
        return int(val) if val else None
    except Exception:
        return None

def _parse_int_list(val: Optional[str]) -> List[int]:
    try:
        if not val:
            return []
        return [int(x) for x in val.replace(" ", "").split(",") if x]
    except Exception:
        return []

def _parse_str_list(val: Optional[str]) -> List[str]:
    try:
        if not val:
            return []
        return [x.strip() for x in val.split(",") if x.strip()]
    except Exception:
        return []

def _embed_backfill_result(result: Dict[str, Any]) -> discord.Embed:
    embed = discord.Embed(title="Backfill Result", color=0x43a047 if result.get('success') else 0xe53935)
    params = result.get('parameters', {})
    embed.add_field(name="Preset/Hours", value=str(params.get('hours_from_end', '')) or '-', inline=True)
    embed.add_field(name="Res", value=str(params.get('res', '')) or '-', inline=True)
    embed.add_field(name="Files", value=str(result.get('files', 0)), inline=True)
    embed.add_field(name="Rows", value=str(result.get('rows', 0)), inline=True)
    embed.add_field(name="Imported", value=str(result.get('imported_rows', 0)), inline=True)
    if 'snapshot_dir' in params:
        embed.add_field(name="Snapshot Dir", value=str(params.get('snapshot_dir')), inline=False)
    return embed

def _preset_action_view(base_url: str) -> discord.ui.View:
    view = discord.ui.View()
    try:
        view.add_item(discord.ui.Button(label="Service Status", url=f"{base_url}/api/status"))
        view.add_item(discord.ui.Button(label="List Presets", url=f"{base_url}/api/services/ohlc/backfill/presets"))
    except Exception:
        pass
    return view
