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
        # Stake permissions: who can perform write/balance actions
        self._stake_write_admin_ids = _parse_int_list(os.getenv("DISCORD_STAKE_WRITE_ADMIN_USER_IDS", "")) or self._admin_user_ids
        # Session persistence
        self._session_file = os.getenv("DISCORD_SESSION_PATH", "data/bot_sessions.json")
        self._load_sessions()

    # --- Standard card helper for consistent embeds ---
    def _make_card(self, title: str, description: str = "", color: int = 0x2563EB, fields: Optional[List[Dict[str, Any]]] = None, buttons: Optional[List[Dict[str, str]]] = None):
        try:
            import discord
            embed = discord.Embed(title=title or "", description=description or "", color=int(color))
            for f in fields or []:
                if not isinstance(f, dict):
                    continue
                embed.add_field(
                    name=str(f.get("name", ""))[:256],
                    value=str(f.get("value", ""))[:1024],
                    inline=bool(f.get("inline", False))
                )
            view = None
            if buttons:
                view = discord.ui.View()
                for b in buttons[:3]:
                    try:
                        view.add_item(discord.ui.Button(label=str(b.get("label","Open"))[:80], url=str(b.get("url"))))
                    except Exception:
                        continue
            return embed, view
        except Exception:
            return None, None

    def _is_stake_write_command(self, agent_name: str, command: str) -> bool:
        try:
            a = (agent_name or "").strip().lower()
            c = (command or "").strip().lower()
            if a != "stake_agent":
                return False
            blocked = {
                "stake", "stake_add", "stake_remove", "unstake",
                "execute_staking_actions", "auto_rebalance_portfolio",
                "btcli_stake_add", "btcli_stake_remove", "btcli_stake_transfer", "btcli_stake_move",
                "stake_transfer", "stake_move",
                "wallet_balance", "btcli_wallet_balance",
            }
            # Also block any obvious batch/move/transfer variants
            if c in blocked:
                return True
            for token in ("stake_add", "stake_remove", "unstake", "transfer", "move"):
                if token in c:
                    return True
            return False
        except Exception:
            return False

    def _agent_command_allowed(self, user_id: int, agent_name: str, command: str) -> bool:
        # Allow all if no special stake admin list defined
        if not self._is_stake_write_command(agent_name, command):
            return True
        try:
            return int(user_id) in self._stake_write_admin_ids
        except Exception:
            return False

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
                    # Optional interim status embed to reduce uncertainty during longer runs
                    interim_enabled = os.getenv("DISCORD_INTERIM_STATUS", "1") in ("1","true","True")
                    status_msg = None
                    start_monotonic = time.monotonic() if hasattr(time, 'monotonic') else time.time()
                    if interim_enabled:
                        try:
                            embed, view = self._make_card(
                                title="Processing your request…",
                                description="Running orchestrator and agents. I’ll update you shortly.",
                                color=0x2563EB,
                                fields=[
                                    {"name": "Status", "value": "Working", "inline": True},
                                ],
                            )
                            status_msg = await target_channel.send(embed=embed, view=view)
                        except Exception as e:
                            logger.debug(f"Interim status send skipped: {e}")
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
                    # Update interim status or start workflow watch if workflow_id present
                    if status_msg is not None:
                        try:
                            wf_id = resp.get("workflow_id")
                            meta = resp.get("orchestrator_result") or {}
                            if isinstance(meta, dict):
                                wf_id = wf_id or meta.get("workflow_id") or (meta.get("data", {}) if isinstance(meta.get("data"), dict) else {}).get("workflow_id")
                            if wf_id:
                                async def _watch(msg_obj, workflow_id: str):
                                    try:
                                        while True:
                                            def _get():
                                                r = requests.get(f"{self._backend_base}/api/orchestrator/workflow/{workflow_id}/status", timeout=15)
                                                r.raise_for_status()
                                                return r.json()
                                            st = await asyncio.to_thread(_get)
                                            cur = st.get("current_step", 0)
                                            total = st.get("total_steps", 0)
                                            pct = st.get("progress_percentage", 0)
                                            status_val = st.get("status", "running")
                                            em, _ = self._make_card(
                                                title=f"Workflow {workflow_id}",
                                                description=f"{cur}/{total} steps • {pct}%",
                                                color=0xfbbf24 if status_val not in ("completed","failed") else (0x22c55e if status_val=="completed" else 0xef4444),
                                            )
                                            await msg_obj.edit(embed=em)
                                            if status_val in ("completed","failed","stopped"):
                                                break
                                            await asyncio.sleep(3)
                                    except Exception as e:
                                        logger.debug(f"workflow watch failed: {e}")
                                asyncio.create_task(_watch(status_msg, wf_id))
                            else:
                                elapsed = (time.monotonic() - start_monotonic) if hasattr(time, 'monotonic') else 0
                                embed_done, view_done = self._make_card(
                                    title="Completed",
                                    description=f"Response ready in {elapsed:.1f}s",
                                    color=0x22c55e,
                                    fields=[
                                        {"name": "Result", "value": "See message below", "inline": False}
                                    ],
                                )
                                await status_msg.edit(embed=embed_done, view=view_done)
                        except Exception as e:
                            logger.debug(f"Interim status update skipped: {e}")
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
                # Try to update interim status with error if present
                try:
                    if 'status_msg' in locals() and status_msg is not None:
                        embed_err, view_err = self._make_card(
                            title="Error",
                            description=str(e)[:1800],
                            color=0xEF4444,
                        )
                        await status_msg.edit(embed=embed_err, view=view_err)
                except Exception:
                    pass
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
                # Permission gate for stake write/balance operations
                if not self._agent_command_allowed(ctx.author.id, agent_name, command):
                    await ctx.send("Not authorized to run this agent command.")
                    return
                # Guarded confirmation for stake write operations
                if self._is_stake_write_command(agent_name, command):
                    class ConfirmView(discord.ui.View):
                        def __init__(self, outer: 'DiscordBotService', agent_name: str, command: str, params_text: str):
                            super().__init__(timeout=60)
                            self._outer = outer
                            self._agent = agent_name
                            self._command = command
                            self._params_text = params_text
                        @discord.ui.button(label="Confirm", style=discord.ButtonStyle.danger)
                        async def confirm(self, interaction: discord.Interaction, button: discord.ui.Button):  # type: ignore
                            try:
                                import json as _json
                                payload = {
                                    "agent_name": self._agent,
                                    "command": self._command,
                                    "parameters": _json.loads(self._params_text) if self._params_text.strip() else {},
                                }
                                def _call():
                                    r = requests.post(f"{self._outer._backend_base}/api/orchestrator/agent/execute", json=payload, timeout=120)
                                    r.raise_for_status()
                                    return r.json()
                                res = await asyncio.to_thread(_call)
                                ok = bool(res.get("success", True))
                                await interaction.response.send_message(f"Executed: {self._agent}.{self._command} => {'ok' if ok else 'failed'}", ephemeral=True)
                            except Exception as e:
                                await interaction.response.send_message(f"Error: {e}", ephemeral=True)
                                return
                            finally:
                                self.stop()
                        @discord.ui.button(label="Cancel", style=discord.ButtonStyle.secondary)
                        async def cancel(self, interaction: discord.Interaction, button: discord.ui.Button):  # type: ignore
                            await interaction.response.send_message("Cancelled.", ephemeral=True)
                            self.stop()
                    embed, _ = self._make_card(
                        title="Confirm Stake Operation",
                        description=f"Agent: {agent_name}\nCommand: {command}\nParams: {params[:2000]}",
                        color=0xf59e0b,
                    )
                    await ctx.send(embed=embed, view=ConfirmView(self, agent_name, command, params))
                    return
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
            embed, view = self._make_card("Bot Status", "Bot is running. Use /portfolio or /agent.", 0x4ade80, [], [])
            await interaction.response.send_message(embed=embed, view=view)

        # ----- Alerts watchlist -----
        @bot.tree.command(name="alerts_watchlist", description="Show or modify alert watchlist tiers")
        async def alerts_watchlist_slash(
            interaction: discord.Interaction,
            action: str = "show",
            netuid: int = 0,
            tier: str = "15m",
        ):
            await interaction.response.defer(ephemeral=True)
            try:
                base = self._backend_base.rstrip('/')
                if action == "show":
                    res = await asyncio.to_thread(lambda: requests.get(f"{base}/api/services/alerts/tiers/snapshot", timeout=20).json())
                    tiers = (res.get('tiers') or {}) if isinstance(res, dict) else {}
                    fields = []
                    for k in ("1m","5m","15m"):
                        vals = ", ".join(str(n) for n in tiers.get(k, [])) or "(none)"
                        fields.append({"name": k, "value": vals, "inline": False})
                    embed, _ = self._make_card("Alerts Watchlist", "Current tiers", 0x60a5fa, fields, [])
                    await interaction.followup.send(embed=embed, ephemeral=True)
                    return
                elif action == "promote" and netuid:
                    _ = await asyncio.to_thread(lambda: requests.post(f"{base}/api/services/alerts/tiers/promote", json={"netuid": netuid, "tier": tier}, timeout=20))
                    await interaction.followup.send(f"Promoted {netuid} to {tier}.", ephemeral=True)
                elif action in ("demote","remove") and netuid:
                    path = "demote" if action == "demote" else "remove"
                    _ = await asyncio.to_thread(lambda: requests.post(f"{base}/api/services/alerts/tiers/{path}", json={"netuid": netuid}, timeout=20))
                    await interaction.followup.send(f"{action.title()}d {netuid}.", ephemeral=True)
                else:
                    await interaction.followup.send("Invalid arguments.", ephemeral=True)
            except Exception as e:
                await interaction.followup.send(f"Error: {e}", ephemeral=True)

        # ----- Alerts config -----
        @bot.tree.command(name="alerts_config", description="Show or update alert thresholds and caps")
        async def alerts_config_slash(
            interaction: discord.Interaction,
            key: str = "",
            value: str = "",
        ):
            await interaction.response.defer(ephemeral=True)
            try:
                base = self._backend_base.rstrip('/')
                if not key:
                    res = await asyncio.to_thread(lambda: requests.get(f"{base}/api/services/alerts/config", timeout=20).json())
                    cfg = (res.get('config') or {}) if isinstance(res, dict) else {}
                    fields = [{"name": k, "value": str(v), "inline": True} for k, v in cfg.items()]
                    embed, _ = self._make_card("Alerts Config", "Current thresholds and caps", 0x22c55e, fields, [])
                    await interaction.followup.send(embed=embed, ephemeral=True)
                    return
                else:
                    # update
                    def _upd():
                        import json
                        # Try numeric coercion where possible
                        try:
                            v2 = float(value) if "." in value else int(value)
                        except Exception:
                            v2 = value
                        r = requests.post(f"{base}/api/services/alerts/config", json={key: v2}, timeout=20)
                        r.raise_for_status();
                        return r.json()
                    res2 = await asyncio.to_thread(_upd)
                    ok = bool(res2.get('success', True))
                    await interaction.followup.send(f"Update {'ok' if ok else 'failed'}.", ephemeral=True)
            except Exception as e:
                await interaction.followup.send(f"Error: {e}", ephemeral=True)

        # ----- Stake paper (modal) -----
        @bot.tree.command(name="stake_paper", description="Simulate a paper buy/sell for a subnet")
        async def stake_paper_slash(interaction: discord.Interaction):
            try:
                class StakePaperModal(discord.ui.Modal, title="Stake Paper Simulation"):
                    netuid = discord.ui.TextInput(label="Subnet ID (netuid)", placeholder="e.g., 82", required=True, max_length=6)
                    amount = discord.ui.TextInput(label="Amount (TAO or alpha)", placeholder="e.g., 1.0", required=True)
                    side = discord.ui.TextInput(label="Side (buy/sell)", placeholder="buy or sell", required=True, max_length=8)

                    async def on_submit(self, modal_interaction: discord.Interaction):
                        try:
                            n = int(str(self.netuid.value).strip())
                            amt = str(self.amount.value).strip()
                            sd = str(self.side.value).strip().lower()
                            if sd not in ("buy","sell"):
                                await modal_interaction.response.send_message("Side must be 'buy' or 'sell'", ephemeral=True)
                                return
                            payload = {
                                "agent_name": "stake_agent",
                                "command": "auto_rebalance_portfolio_dry_run",
                                "parameters": {"netuid": n, "amount": amt, "side": sd}
                            }
                            def _call():
                                r = requests.post(f"{self_view._backend_base}/api/orchestrator/agent/execute", json=payload, timeout=90)
                                r.raise_for_status()
                                return r.json()
                            res = await asyncio.to_thread(_call)
                            ok = bool(res.get("success", True))
                            # Build a compact results preview
                            preview_fields = []
                            try:
                                raw = (res.get("data") or {}).get("raw_result") if isinstance(res, dict) else None
                                if isinstance(raw, dict):
                                    # Show a couple of generic fields if present
                                    for k in ("status","message","summary","proposed_actions","risk_metrics"):
                                        v = raw.get(k)
                                        if v is None:
                                            continue
                                        if isinstance(v, (list, dict)):
                                            v_str = json.dumps(v)[:1000]
                                        else:
                                            v_str = str(v)
                                        preview_fields.append({"name": k.replace('_',' ').title(), "value": v_str[:1000], "inline": False})
                            except Exception:
                                pass
                            color = 0x22c55e if ok else 0xef4444
                            embed, _ = self_view._make_card(
                                title=f"Paper {sd.title()} Simulation",
                                description=f"Subnet {n} — {'ok' if ok else 'failed'}",
                                color=color,
                                fields=preview_fields[:4],
                            )
                            await modal_interaction.response.send_message(embed=embed, ephemeral=True)
                        except Exception as e:
                            await modal_interaction.response.send_message(f"Error: {e}", ephemeral=True)

                # Bind self into modal
                self_view = self
                await interaction.response.send_modal(StakePaperModal())
            except Exception as e:
                await interaction.response.send_message(f"Error: {e}", ephemeral=True)

        # ----- Stake execute (admin-only, guarded) -----
        @bot.tree.command(name="stake_execute", description="Execute a stake operation (admin-only, confirmation required)")
        async def stake_execute_slash(interaction: discord.Interaction, command: str, params_json: str = "{}", plan_path: str = ""):
            try:
                # Enforce admin and sensitive DM-only policy
                if self._sensitive_dm_only and interaction.guild is not None:
                    await interaction.response.send_message("This command is only available in DM.", ephemeral=True)
                    return
                if self._admin_user_ids and int(interaction.user.id) not in self._admin_user_ids:
                    await interaction.response.send_message("Not authorized for this command.", ephemeral=True)
                    return
                # Only allow stake_agent commands; block if not clearly write
                if not self._is_stake_write_command("stake_agent", command):
                    await interaction.response.send_message("Command is not a guarded stake write operation.", ephemeral=True)
                    return
                # Validate params JSON or load plan_path (under data/decisions)
                import json as _json
                try:
                    if plan_path and plan_path.strip():
                        # Resolve under data/decisions for safety
                        base = os.path.abspath("data/decisions")
                        abs_path = os.path.abspath(os.path.join(base, plan_path.lstrip("/\\")))
                        if not abs_path.startswith(base + os.sep) and abs_path != base:
                            await interaction.response.send_message("Invalid plan_path (must be under data/decisions)", ephemeral=True)
                            return
                        if not os.path.exists(abs_path) or not os.path.isfile(abs_path):
                            await interaction.response.send_message("Plan file not found.", ephemeral=True)
                            return
                        with open(abs_path, 'r') as f:
                            parsed = _json.load(f)
                    else:
                        parsed = _json.loads(params_json) if params_json.strip() else {}
                except Exception as e:
                    await interaction.response.send_message(f"Invalid params_json: {e}", ephemeral=True)
                    return

                class ExecConfirmView(discord.ui.View):
                    def __init__(self, outer: 'DiscordBotService', cmd: str, params: dict):
                        super().__init__(timeout=60)
                        self._outer = outer
                        self._cmd = cmd
                        self._params = params
                    @discord.ui.button(label="Confirm Execute", style=discord.ButtonStyle.danger)
                    async def confirm(self, inter: discord.Interaction, button: discord.ui.Button):  # type: ignore
                        try:
                            payload = {"agent_name":"stake_agent","command":self._cmd,"parameters":self._params}
                            def _call():
                                r = requests.post(f"{self._outer._backend_base}/api/orchestrator/agent/execute", json=payload, timeout=180)
                                r.raise_for_status()
                                return r.json()
                            res = await asyncio.to_thread(_call)
                            ok = bool(res.get("success", True))
                            await inter.response.send_message(f"Execution => {'ok' if ok else 'failed'}", ephemeral=True)
                        except Exception as e:
                            await inter.response.send_message(f"Error: {e}", ephemeral=True)
                        finally:
                            self.stop()
                    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.secondary)
                    async def cancel(self, inter: discord.Interaction, button: discord.ui.Button):  # type: ignore
                        await inter.response.send_message("Cancelled.", ephemeral=True)
                        self.stop()

                embed, view = self._make_card(
                    title="Confirm Stake Execution",
                    description=f"Command: {command}\nParams: {str(parsed)[:1000]}\nThis may move funds.",
                    color=0xf59e0b,
                )
                await interaction.response.send_message(embed=embed, view=ExecConfirmView(self, command, parsed), ephemeral=True)
            except Exception as e:
                await interaction.response.send_message(f"Error: {e}", ephemeral=True)

        # ----- Files search (calls orchestrator direct file-ops) -----
        @bot.tree.command(name="files_search", description="Find files by pattern under data/")
        async def files_search_slash(
            interaction: discord.Interaction,
            pattern: str,
            file_extension: str = "",
            search_path: str = "data",
            max_results: int = 10,
        ):
            await interaction.response.defer(ephemeral=True)
            try:
                payload = {
                    "agent_name": "orchestrator",
                    "command": "find_files_by_pattern",
                    "parameters": {
                        "search_path": search_path or "data",
                        "pattern": pattern,
                        "file_extension": (file_extension or None),
                        "max_results": int(max_results)
                    }
                }
                def _call():
                    r = requests.post(f"{self._backend_base}/api/orchestrator/agent/execute", json=payload, timeout=30)
                    r.raise_for_status()
                    return r.json()
                res = await asyncio.to_thread(_call)
                raw = (res.get("data") or {}).get("raw_result") if isinstance(res, dict) else None
                files = (raw or {}).get("files", []) if isinstance(raw, dict) else []
                fields = []
                for f in files[:10]:
                    fields.append({"name": f.get("name","(file)"), "value": f.get("path",""), "inline": False})
                # Add up to 3 "Send" buttons for top files
                class FileSendView(discord.ui.View):
                    def __init__(self, outer: 'DiscordBotService', paths: list[str]):
                        super().__init__(timeout=60)
                        self._outer = outer
                        self._paths = paths[:3]
                        for idx, p in enumerate(self._paths):
                            label = f"Send {idx+1}"
                            async def _cb(inter: discord.Interaction, path=p):
                                try:
                                    base = os.path.abspath("data")
                                    abs_path = os.path.abspath(os.path.join(base, path.lstrip("/\\")))
                                    if not abs_path.startswith(base + os.sep) and abs_path != base:
                                        await inter.response.send_message("Invalid path.", ephemeral=True)
                                        return
                                    if not os.path.exists(abs_path) or not os.path.isfile(abs_path):
                                        await inter.response.send_message("File not found.", ephemeral=True)
                                        return
                                    max_bytes = int(os.getenv("DISCORD_MAX_ATTACHMENT_BYTES", str(8 * 1024 * 1024)))
                                    if os.path.getsize(abs_path) > max_bytes:
                                        await inter.response.send_message(f"File too large (> {max_bytes} bytes)", ephemeral=True)
                                        return
                                    await inter.response.send_message(file=discord.File(abs_path, filename=os.path.basename(abs_path)), ephemeral=True)
                                except Exception as e:
                                    await inter.response.send_message(f"Error: {e}", ephemeral=True)
                            self.add_item(discord.ui.Button(label=label, style=discord.ButtonStyle.primary, custom_id=f"send_{idx+1}"))
                            # Bind the callback dynamically
                            self.children[-1].callback = _cb  # type: ignore[attr-defined]

                embed, view = self._make_card("File Search Results", f"Pattern: {pattern}", 0x60a5fa, fields, [])
                paths_list = [f.get("path","") for f in files[:3] if f.get("path")]
                extra_view = FileSendView(self, paths_list) if paths_list else None
                await interaction.followup.send(embed=embed, view=extra_view, ephemeral=True)
                self._metrics["commands"] += 1
                await self._post_log("/files_search", f"pattern={pattern}", ok=True)
            except Exception as e:
                logger.exception("/files_search failed: %s", e)
                await interaction.followup.send(f"Error: {e}", ephemeral=True)
                self._metrics["errors"] += 1
                await self._post_log("/files_search_error", str(e), ok=False)

        @bot.tree.command(name="files_send", description="Send a file from data/ as an attachment (size-limited)")
        async def files_send_slash(
            interaction: discord.Interaction,
            path: str,
        ):
            await interaction.response.defer(ephemeral=True)
            try:
                # Validate and resolve path under data/
                base = os.path.abspath("data")
                abs_path = os.path.abspath(os.path.join(base, path.lstrip("/\\")))
                if not abs_path.startswith(base + os.sep) and abs_path != base:
                    await interaction.followup.send("Invalid path.", ephemeral=True)
                    return
                if not os.path.exists(abs_path) or not os.path.isfile(abs_path):
                    await interaction.followup.send("File not found.", ephemeral=True)
                    return
                max_bytes = int(os.getenv("DISCORD_MAX_ATTACHMENT_BYTES", str(8 * 1024 * 1024)))
                if os.path.getsize(abs_path) > max_bytes:
                    await interaction.followup.send(f"File too large (> {max_bytes} bytes)", ephemeral=True)
                    return
                import discord
                await interaction.followup.send(file=discord.File(abs_path, filename=os.path.basename(abs_path)), ephemeral=True)
                self._metrics["commands"] += 1
                await self._post_log("/files_send", f"path={path}", ok=True)
            except Exception as e:
                logger.exception("/files_send failed: %s", e)
                await interaction.followup.send(f"Error: {e}", ephemeral=True)
                self._metrics["errors"] += 1
                await self._post_log("/files_send_error", str(e), ok=False)

        # ----- Workflow watcher -----
        @bot.tree.command(name="workflow_watch", description="Watch orchestrator workflow progress and updates")
        async def workflow_watch_slash(interaction: discord.Interaction, workflow_id: str):
            await interaction.response.defer()
            try:
                title = f"Workflow {workflow_id}"
                embed, _ = self._make_card(title, "Starting monitoring…", 0xfbbf24, [], [])
                msg = await interaction.followup.send(embed=embed)

                async def _poll_and_update(message_obj):
                    try:
                        while True:
                            def _get():
                                r = requests.get(f"{self._backend_base}/api/orchestrator/workflow/{workflow_id}/status", timeout=20)
                                r.raise_for_status()
                                return r.json()
                            status = await asyncio.to_thread(_get)
                            cur = status.get("current_step", 0)
                            total = status.get("total_steps", 0)
                            pct = status.get("progress_percentage", 0)
                            st = status.get("status", "unknown")
                            fields = [
                                {"name": "Status", "value": st, "inline": True},
                                {"name": "Progress", "value": f"{cur}/{total} ({pct}%)", "inline": True},
                            ]
                            em, _ = self._make_card(title, "Monitoring…", 0xfbbf24 if st not in ("completed","failed") else (0x22c55e if st=="completed" else 0xef4444), fields, [])
                            await message_obj.edit(embed=em)
                            if st in ("completed", "failed", "stopped"):
                                break
                            await asyncio.sleep(3)
                    except Exception as e:
                        try:
                            em, _ = self._make_card(title, f"Watcher error: {e}", 0xef4444, [], [])
                            await message_obj.edit(embed=em)
                        except Exception:
                            pass

                asyncio.create_task(_poll_and_update(msg))
            except Exception as e:
                await interaction.followup.send(f"Error: {e}")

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

                if ok:
                    # Build card with core metrics and link to returns explorer (staked)
                    data = result.get("data", {}) if isinstance(result, dict) else {}
                    port = data.get("portfolio", {})
                    psum = port.get("portfolio_summary", {})
                    fields = []
                    try:
                        fields = [
                            {"name": "Staked", "value": f"{float(psum.get('total_staked',0.0)):.6f} TAO", "inline": True},
                            {"name": "Free", "value": f"{float(psum.get('available_balance',0.0)):.6f} TAO", "inline": True},
                            {"name": "Total", "value": f"{float(psum.get('total_value',0.0)):.6f} TAO", "inline": True},
                            {"name": "Positions", "value": str(int(psum.get('position_count',0))), "inline": True},
                        ]
                    except Exception:
                        pass
                    # Button to open returns explorer for staked
                    try:
                        base = self._backend_base.rstrip('/')
                        url = f"{base}/returns?scope=staked&timeframe=1h&res_hint=1m&mode=all&top_n=10"
                        embed, view = self._make_card("Portfolio", summary or "Portfolio fetched.", 0x22c55e, fields, [{"label":"Open Returns","url":url}])
                    except Exception:
                        embed, view = self._make_card("Portfolio", summary or "Portfolio fetched.", 0x22c55e, fields, [])
                    await interaction.followup.send(embed=embed, view=view)
                else:
                    err = result.get("error") if isinstance(result, dict) else None
                    embed, view = self._make_card("Portfolio Error", f"Failed to fetch portfolio.{f' Error: {err}' if err else ''}", 0xef4444, [], [])
                    await interaction.followup.send(embed=embed, view=view)

                self._metrics["commands"] += 1
                await self._post_log("/portfolio", f"ok={ok}", ok=ok)
            except Exception as e:
                logger.exception("/portfolio failed: %s", e)
                await interaction.followup.send(f"Error: {e}")
                self._metrics["errors"] += 1
                await self._post_log("/portfolio_error", str(e), ok=False)

        # (help command defined later; avoid duplicate)

        @bot.tree.command(name="returns", description="Quick returns summary (last hour) for subnets")
        @app_commands.choices(
            scope=[app_commands.Choice(name="staked", value="staked"), app_commands.Choice(name="all", value="all")],
            mode=[
                app_commands.Choice(name="gainers", value="gainers"),
                app_commands.Choice(name="decliners", value="decliners"),
                app_commands.Choice(name="volatility", value="volatility"),
                app_commands.Choice(name="all", value="all"),
            ],
            res_hint=[
                app_commands.Choice(name="1m", value="1m"),
                app_commands.Choice(name="5m", value="5m"),
                app_commands.Choice(name="15m", value="15m"),
                app_commands.Choice(name="1h", value="1h"),
                app_commands.Choice(name="4h", value="4h"),
                app_commands.Choice(name="1d", value="1d"),
            ],
        )
        async def returns_slash(
            interaction: discord.Interaction,
            scope: app_commands.Choice[str],  # staked|all
            res_hint: app_commands.Choice[str],
            top_n: int = 10,
            mode: app_commands.Choice[str] = None,  # gainers|decliners|volatility|all
        ):
            await interaction.response.defer()
            try:
                if not self._interaction_allowed(interaction):
                    await interaction.followup.send("Not authorized for this command.")
                    return

                # Resolve netuids based on scope
                netuids: List[int] = []
                scope_val = (scope.value if isinstance(scope, app_commands.Choice) else str(scope)).lower()
                if scope_val == "staked":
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
                    mode_val = (mode.value if isinstance(mode, app_commands.Choice) and mode else str(mode or 'gainers'))
                    payload = {"timeframe": "1h", "res_hint": (res_hint.value if isinstance(res_hint, app_commands.Choice) else str(res_hint)), "top_n": int(top_n), "mode": mode_val}
                    if netuids:
                        payload["netuids"] = netuids
                    return quick_returns_summary.invoke(payload) if hasattr(quick_returns_summary, 'invoke') else quick_returns_summary(**payload)

                result = await asyncio.to_thread(_returns)
                ok = bool(result and result.get("success", False))

                if ok:
                    msg = result.get("message") or "Quick returns summary ready."
                    # Build fields from sections
                    try:
                        summary = (result.get("summary") or {}) if isinstance(result, dict) else {}
                        sections = (summary.get("sections") or {})
                        tg = sections.get("top_gainers") or []
                        td = sections.get("top_decliners") or []
                        mv = sections.get("most_volatile") or []
                        def fmt(rows, key):
                            out = []
                            for r in rows[:min(int(top_n), 10)]:
                                if key == "return_pct":
                                    out.append(f"{r.get('netuid')} — {r.get('return_pct',0):+.2f}%")
                                else:
                                    out.append(f"{r.get('netuid')} — {r.get(key,0):.2f}%")
                            return "\n".join(out) or "(none)"
                        fields = []
                        mode_val = (mode.value if isinstance(mode, app_commands.Choice) and mode else str(mode or 'gainers'))
                        if mode_val in ("gainers","all") and tg:
                            fields.append({"name": f"Top Gainers (1h)", "value": fmt(tg, "return_pct")[:1000], "inline": True})
                        if mode_val in ("decliners","all") and td:
                            fields.append({"name": f"Top Decliners (1h)", "value": fmt(td, "return_pct")[:1000], "inline": True})
                        if mode_val in ("volatility","all") and mv:
                            key = "stdev_pct" if any('stdev_pct' in r for r in mv) else "range_pct"
                            fields.append({"name": f"Most Volatile (1h)", "value": fmt(mv, key)[:1000], "inline": True})
                        has_more = any(len(lst) > 10 for lst in (tg, td, mv))
                        # Precompute full text if needed
                        def fmt_full(rows, key):
                            out = []
                            for r in rows[:int(top_n)]:
                                if key == "return_pct":
                                    out.append(f"{r.get('netuid')} — {r.get('return_pct',0):+.2f}%")
                                else:
                                    out.append(f"{r.get('netuid')} — {r.get(key,0):.2f}%")
                            return "\n".join(out) or "(none)"
                        full_text = None
                        if has_more:
                            parts = []
                            if mode_val in ("gainers","all") and tg:
                                parts.append("Top Gainers\n" + fmt_full(tg, "return_pct"))
                            if mode_val in ("decliners","all") and td:
                                parts.append("Top Decliners\n" + fmt_full(td, "return_pct"))
                            if mode_val in ("volatility","all") and mv:
                                k2 = "stdev_pct" if any('stdev_pct' in r for r in mv) else "range_pct"
                                parts.append("Most Volatile\n" + fmt_full(mv, k2))
                            full_text = "\n\n".join(parts)
                    except Exception:
                        fields = []
                        has_more = False
                        full_text = None
                    # Button link
                    try:
                        base = self._backend_base.rstrip('/')
                        scope_q = (scope.value if isinstance(scope, app_commands.Choice) else str(scope))
                        res_q = (res_hint.value if isinstance(res_hint, app_commands.Choice) else str(res_hint))
                        mode_q = (mode.value if isinstance(mode, app_commands.Choice) and mode else str(mode or 'gainers'))
                        q = f"scope={scope_q}&timeframe=1h&res_hint={res_q}&mode={mode_q}&top_n={int(top_n)}"
                        url = f"{base}/returns?{q}"
                        # Build view: URL button + optional Show More
                        if has_more and full_text:
                            class ReturnsMoreView(discord.ui.View):
                                def __init__(self, url_btn_label: str, url_btn: str, text: str, backend_base: str):
                                    super().__init__()
                                    self._text = text
                                    self._backend = backend_base
                                    self.add_item(discord.ui.Button(label=url_btn_label, url=url_btn))
                                @discord.ui.button(label="Show More", style=discord.ButtonStyle.secondary)
                                async def show_more(self, interaction2: discord.Interaction, button: discord.ui.Button):  # type: ignore
                                    try:
                                        await interaction2.response.send_message(self._text[:1900], ephemeral=True)
                                    except Exception:
                                        pass
                                @discord.ui.button(label="Paper Buy", style=discord.ButtonStyle.success)
                                async def paper_buy(self, interaction2: discord.Interaction, button: discord.ui.Button):  # type: ignore
                                    try:
                                        payload = {"agent_name":"stake_agent","command":"auto_rebalance_portfolio_dry_run","parameters":{}}
                                        def _call():
                                            r = requests.post(f"{self._backend}/api/orchestrator/agent/execute", json=payload, timeout=60)
                                            r.raise_for_status()
                                            return r.json()
                                        res = await asyncio.to_thread(_call)
                                        await interaction2.response.send_message("Paper Buy simulation complete.", ephemeral=True)
                                    except Exception as e:
                                        await interaction2.response.send_message(f"Error: {e}", ephemeral=True)
                                @discord.ui.button(label="Paper Sell", style=discord.ButtonStyle.danger)
                                async def paper_sell(self, interaction2: discord.Interaction, button: discord.ui.Button):  # type: ignore
                                    try:
                                        payload = {"agent_name":"stake_agent","command":"auto_rebalance_portfolio_dry_run","parameters":{}}
                                        def _call():
                                            r = requests.post(f"{self._backend}/api/orchestrator/agent/execute", json=payload, timeout=60)
                                            r.raise_for_status()
                                            return r.json()
                                        _ = await asyncio.to_thread(_call)
                                        await interaction2.response.send_message("Paper Sell simulation complete.", ephemeral=True)
                                    except Exception as e:
                                        await interaction2.response.send_message(f"Error: {e}", ephemeral=True)
                            view = ReturnsMoreView("Open Returns", url, full_text, self._backend_base)
                            embed, _ = self._make_card("Returns Summary", msg, 0x22c55e, fields, [])
                        else:
                            class ReturnsActionsView(discord.ui.View):
                                def __init__(self, url_btn_label: str, url_btn: str, backend_base: str):
                                    super().__init__()
                                    self.add_item(discord.ui.Button(label=url_btn_label, url=url_btn))
                                    self._backend = backend_base
                                @discord.ui.button(label="Paper Buy", style=discord.ButtonStyle.success)
                                async def paper_buy(self, interaction2: discord.Interaction, button: discord.ui.Button):  # type: ignore
                                    try:
                                        payload = {"agent_name":"stake_agent","command":"auto_rebalance_portfolio_dry_run","parameters":{}}
                                        def _call():
                                            r = requests.post(f"{self._backend}/api/orchestrator/agent/execute", json=payload, timeout=60)
                                            r.raise_for_status()
                                            return r.json()
                                        _ = await asyncio.to_thread(_call)
                                        await interaction2.response.send_message("Paper Buy simulation complete.", ephemeral=True)
                                    except Exception as e:
                                        await interaction2.response.send_message(f"Error: {e}", ephemeral=True)
                                @discord.ui.button(label="Paper Sell", style=discord.ButtonStyle.danger)
                                async def paper_sell(self, interaction2: discord.Interaction, button: discord.ui.Button):  # type: ignore
                                    try:
                                        payload = {"agent_name":"stake_agent","command":"auto_rebalance_portfolio_dry_run","parameters":{}}
                                        def _call():
                                            r = requests.post(f"{self._backend}/api/orchestrator/agent/execute", json=payload, timeout=60)
                                            r.raise_for_status()
                                            return r.json()
                                        _ = await asyncio.to_thread(_call)
                                        await interaction2.response.send_message("Paper Sell simulation complete.", ephemeral=True)
                                    except Exception as e:
                                        await interaction2.response.send_message(f"Error: {e}", ephemeral=True)
                            view = ReturnsActionsView("Open Returns", url, self._backend_base)
                            embed, _ = self._make_card("Returns Summary", msg, 0x22c55e, fields, [])
                    except Exception:
                        embed, view = self._make_card("Returns Summary", msg, 0x22c55e, fields, [])
                    await interaction.followup.send(embed=embed, view=view)
                    await self._post_log("/returns", f"ok=True scope={scope_q} res={res_q} top_n={top_n} mode={mode_q}", ok=True)
                else:
                    err = result.get('error','') if isinstance(result, dict) else ''
                    embed, view = self._make_card("Returns Error", f"Failed to compute returns. {err}", 0xef4444, [], [])
                    await interaction.followup.send(embed=embed, view=view)
                    await self._post_log("/returns_error", str(result.get('error')), ok=False)
            except Exception as e:
                logger.exception("/returns failed: %s", e)
                embed, view = self._make_card("Returns Error", f"Error: {e}", 0xef4444, [], [])
                try:
                    await interaction.followup.send(embed=embed, view=view)
                except Exception:
                    pass

        # ----- Returns CSV (send as file) -----
        @bot.tree.command(name="returns_csv", description="Export quick returns to CSV and send it")
        @app_commands.choices(
            scope=[app_commands.Choice(name="staked", value="staked"), app_commands.Choice(name="all", value="all")],
            mode=[
                app_commands.Choice(name="gainers", value="gainers"),
                app_commands.Choice(name="decliners", value="decliners"),
                app_commands.Choice(name="volatility", value="volatility"),
                app_commands.Choice(name="all", value="all"),
            ],
            res_hint=[
                app_commands.Choice(name="1m", value="1m"),
                app_commands.Choice(name="5m", value="5m"),
                app_commands.Choice(name="15m", value="15m"),
                app_commands.Choice(name="1h", value="1h"),
                app_commands.Choice(name="4h", value="4h"),
                app_commands.Choice(name="1d", value="1d"),
            ],
        )
        async def returns_csv_slash(
            interaction: discord.Interaction,
            scope: app_commands.Choice[str],  # staked|all
            res_hint: app_commands.Choice[str],
            top_n: int = 50,
            mode: app_commands.Choice[str] = None,
        ):
            await interaction.response.defer(ephemeral=True)
            try:
                if not self._interaction_allowed(interaction):
                    await interaction.followup.send("Not authorized for this command.", ephemeral=True)
                    return
                # Resolve netuids for staked
                netuids: List[int] = []
                scope_val = (scope.value if isinstance(scope, app_commands.Choice) else str(scope)).lower()
                if scope_val == "staked":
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

                def _returns():
                    from tools.tools_returns_quick import quick_returns_summary
                    mode_val = (mode.value if isinstance(mode, app_commands.Choice) and mode else str(mode or 'gainers'))
                    payload = {"timeframe": "1h", "res_hint": (res_hint.value if isinstance(res_hint, app_commands.Choice) else str(res_hint)), "top_n": int(top_n), "mode": mode_val}
                    if netuids:
                        payload["netuids"] = netuids
                    return quick_returns_summary.invoke(payload) if hasattr(quick_returns_summary, 'invoke') else quick_returns_summary(**payload)

                result = await asyncio.to_thread(_returns)
                if not (isinstance(result, dict) and result.get("success")):
                    err = result.get('error','') if isinstance(result, dict) else ''
                    embed, view = self._make_card("Returns Error", f"Failed to compute returns. {err}", 0xef4444, [], [])
                    await interaction.followup.send(embed=embed, view=view, ephemeral=True)
                    return
                rows = (result.get("rows") if isinstance(result, dict) else None) or (result.get("summary",{}).get("rows") if isinstance(result, dict) else [])
                if not rows:
                    embed, view = self._make_card("Returns CSV", "No rows to export.", 0xf59e0b, [], [])
                    await interaction.followup.send(embed=embed, view=view, ephemeral=True)
                    return
                # Write CSV under data/exports/
                from datetime import datetime as _dt
                ts = _dt.now().strftime('%Y%m%d_%H%M%S')
                outp = f"data/exports/returns_{scope_val}_{ts}.csv"
                os.makedirs(os.path.dirname(outp), exist_ok=True)
                # Determine columns
                cols = ["netuid", "return_pct", "stdev_pct", "range_pct", "rows_used", "file_count"]
                try:
                    import csv
                    with open(outp, 'w', newline='') as f:
                        w = csv.writer(f)
                        w.writerow(cols)
                        for r in rows[:int(top_n)]:
                            w.writerow([
                                r.get("netuid"),
                                r.get("return_pct"),
                                r.get("stdev_pct"),
                                r.get("range_pct"),
                                r.get("rows_used"),
                                r.get("file_count"),
                            ])
                except Exception as e:
                    embed, view = self._make_card("Returns CSV", f"Export failed: {e}", 0xef4444, [], [])
                    await interaction.followup.send(embed=embed, view=view, ephemeral=True)
                    return
                # Size cap ~8 MiB
                try:
                    size = os.path.getsize(outp)
                    if size > 8 * 1024 * 1024:
                        embed, view = self._make_card("Returns CSV", f"CSV too large to send ({size} bytes). Try smaller top_n.", 0xef4444, [], [])
                        await interaction.followup.send(embed=embed, view=view, ephemeral=True)
                        return
                except Exception:
                    pass
                try:
                    await interaction.followup.send(file=discord.File(outp, filename=os.path.basename(outp)), ephemeral=True)
                except Exception as e:
                    embed, view = self._make_card("Returns CSV", f"Export ok but failed to send file: {e}", 0xef4444, [], [])
                    await interaction.followup.send(embed=embed, view=view, ephemeral=True)
                self._metrics["commands"] += 1
                await self._post_log("/returns_csv", f"scope={scope_val} top_n={top_n}", ok=True)
            except Exception as e:
                logger.exception("/returns_csv failed: %s", e)
                embed, view = self._make_card("Returns CSV", f"Error: {e}", 0xef4444, [], [])
                await interaction.followup.send(embed=embed, view=view, ephemeral=True)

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
                # Permission gate for stake write/balance operations
                if not self._agent_command_allowed(interaction.user.id, agent_name, command):
                    await interaction.followup.send("Not authorized to run this agent command.")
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
                fields = []
                for name, cfg in presets.items():
                    fields.append({"name": name, "value": f"{cfg.get('description','')}\nHours: {cfg.get('hours_from_end')} | Res: {cfg.get('res')}", "inline": False})
                embed, view = self._make_card("OHLC Presets", "", 0x2b7, fields, [])
                await interaction.followup.send(embed=embed, view=view)
                self._metrics["commands"] += 1
            except Exception as e:
                logger.exception("/presets failed: %s", e)
                embed, view = self._make_card("Presets Error", str(e), 0xef4444, [], [])
                await interaction.followup.send(embed=embed, view=view)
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
                params = result.get('parameters', {}) if isinstance(result, dict) else {}
                stats = (result.get('collection_summary') or {}).get('results', {}) if isinstance(result, dict) else {}
                fields = [
                    {"name": "Preset", "value": str(params.get('preset','')), "inline": True},
                    {"name": "Res", "value": str(params.get('res','')), "inline": True},
                    {"name": "Hours", "value": str(params.get('hours_from_end','')), "inline": True},
                    {"name": "Successful", "value": str(stats.get('successful_subnets','-')), "inline": True},
                    {"name": "Rows", "value": str(stats.get('total_rows_collected','-')), "inline": True},
                ]
                embed, _ = self._make_card("Preset Backfill", result.get('message',''), 0x2b7, fields, [])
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
                    stats = (result.get('collection_summary') or {}).get('results', {}) if isinstance(result, dict) else {}
                    fields = [
                        {"name": "Res", "value": str(payload.get('res','')), "inline": True},
                        {"name": "Hours", "value": str(payload.get('hours_from_end','')), "inline": True},
                        {"name": "Successful", "value": str(stats.get('successful_subnets','-')), "inline": True},
                        {"name": "Rows", "value": str(stats.get('total_rows_collected','-')), "inline": True},
                    ]
                    embed, _ = self._outer._make_card("Backfill", result.get('message',''), 0x2b7, fields, [])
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
                fields = []
                fields.append({"name": "Server", "value": f"Uptime: {int(status.get('server_uptime',0))}s\nAgents: {status.get('active_agents',0)}", "inline": True})
                svc = status.get('services',{}).get('ohlc_minute',{})
                fields.append({"name": "OHLC Service", "value": f"Running: {svc.get('running')}\nInterval: {svc.get('interval_seconds')}\nLast: {svc.get('last_cycle','-')}", "inline": True})
                bsvc = botstat.get('service',{}) if botstat.get('success') else {}
                fields.append({"name": "Discord Bot", "value": f"Running: {bsvc.get('running')}\nDefault Channel: {bsvc.get('default_channel_id','-')}", "inline": True})
                embed, view = self._make_card("Services Status", "", 0x4fc3f7, fields, [])
                await interaction.followup.send(embed=embed, view=view, ephemeral=True)
                self._metrics["commands"] += 1
                await self._post_log("/services", "ok", ok=True)
            except Exception as e:
                logger.exception("/services failed: %s", e)
                embed, view = self._make_card("Services Error", str(e), 0xef4444, [], [])
                await interaction.followup.send(embed=embed, view=view, ephemeral=True)
                self._metrics["errors"] += 1
                await self._post_log("/services_error", str(e), ok=False)

        # ----- Alerts: status + manual run -----
        @bot.tree.command(name="alerts", description="Show alert services status; optionally run manual summary")
        @app_commands.describe(run="Optional: portfolio|all|both")
        async def alerts_slash(interaction: discord.Interaction, run: str = ""):
            await interaction.response.defer(ephemeral=True)
            try:
                def _get(url):
                    r = requests.get(url, timeout=10)
                    r.raise_for_status()
                    return r.json()
                def _post(url):
                    r = requests.post(url, timeout=30)
                    r.raise_for_status()
                    return r.json()

                base = self._backend_base.rstrip('/')
                status = _get(f"{base}/api/status")
                pa = _get(f"{base}/api/services/price-alert/status")
                aa = _get(f"{base}/api/services/all-subnet-alert/status")

                # Optional manual run
                run_res = []
                rs = (run or "").strip().lower()
                if rs in ("portfolio", "both"):
                    try:
                        run_res.append(("portfolio", _post(f"{base}/api/services/price-alert/run-now")))
                    except Exception as e:
                        run_res.append(("portfolio", {"success": False, "error": str(e)}))
                if rs in ("all", "both"):
                    try:
                        run_res.append(("all", _post(f"{base}/api/services/all-subnet-alert/run-now")))
                    except Exception as e:
                        run_res.append(("all", {"success": False, "error": str(e)}))

                pas = pa.get('service',{}) if pa.get('success') else {}
                aas = aa.get('service',{}) if aa.get('success') else {}
                fields = [
                    {"name": "Portfolio Alerts", "value": f"Running: {pas.get('running')}\nInterval: {pas.get('interval_seconds')}s\nMin Δ%: {pas.get('min_change_pct')}\nChannel: {pas.get('alert_channel_id','-')}", "inline": True},
                    {"name": "All-Subnets Alerts", "value": f"Running: {aas.get('running')}\nInterval: {aas.get('interval_seconds')}s\nTop N: {aas.get('top_n')}\nChannel: {aas.get('alert_channel_id','-')}", "inline": True},
                    {"name": "Server", "value": f"Uptime: {int(status.get('server_uptime',0))}s\nAgents: {status.get('active_agents',0)}", "inline": False}
                ]
                if run_res:
                    lines = []
                    for tag, res in run_res:
                        ok = bool(res.get('success', False)) if isinstance(res, dict) else False
                        lines.append(f"{tag}: {'ok' if ok else 'failed'}")
                    fields.append({"name": "Manual Run", "value": "\n".join(lines), "inline": False})
                embed, view = self._make_card("Alert Services", "", 0x60a5fa, fields, [])
                await interaction.followup.send(embed=embed, view=view, ephemeral=True)
                await self._post_log("/alerts", f"run={rs or 'status'}", ok=True)
            except Exception as e:
                logger.exception("/alerts failed: %s", e)
                embed, view = self._make_card("Alerts Error", str(e), 0xef4444, [], [])
                await interaction.followup.send(embed=embed, view=view, ephemeral=True)
                await self._post_log("/alerts_error", str(e), ok=False)

        # ----- Subnets live -----
        @bot.tree.command(name="subnets_live", description="Show live subnet snapshot (top by price)")
        async def subnets_live_slash(interaction: discord.Interaction, top_n: int = 10, min_alpha_reserve: float = 0.0):
            await interaction.response.defer()
            try:
                if not self._interaction_allowed(interaction):
                    await interaction.followup.send("Not authorized for this command.")
                    return
                def _call():
                    from tools.tools_subnet import fetch_subnets_live
                    return fetch_subnets_live.invoke({}) if hasattr(fetch_subnets_live,'invoke') else fetch_subnets_live()
                rows = await asyncio.to_thread(_call)
                if not isinstance(rows, list):
                    rows = []
                # Filter and sort
                filt = [r for r in rows if (float(r.get('alpha_reserve') or 0.0) >= float(min_alpha_reserve))]
                top = sorted(filt, key=lambda r: (r.get('price_tao_per_alpha') or 0.0), reverse=True)[:max(1,int(top_n))]
                def fmt(lst):
                    return "\n".join([f"{int(r.get('netuid')):>3} — {float(r.get('price_tao_per_alpha') or 0):.6f} TAO/α | α={float(r.get('alpha_reserve') or 0):.4f} | T={float(r.get('tao_reserve') or 0):.4f}" for r in lst]) or "(none)"
                fields = [{"name": "Top by price", "value": fmt(top)[:1000], "inline": False}]
                embed, view = self._make_card("Live Subnets", f"Top {len(top)} by TAO/α price", 0x38bdf8, fields, [])
                await interaction.followup.send(embed=embed, view=view)
                self._metrics["commands"] += 1
                await self._post_log("/subnets_live", f"top_n={top_n} min_alpha={min_alpha_reserve}", ok=True)
            except Exception as e:
                logger.exception("/subnets_live failed: %s", e)
                await interaction.followup.send(f"Error: {e}")
                self._metrics["errors"] += 1
                await self._post_log("/subnets_live_error", str(e), ok=False)

        # ----- Stake/Unstake Quotes -----
        def _find_reserves(nid: int) -> Optional[Dict[str, float]]:
            try:
                from tools.tools_subnet import fetch_subnets_live
                rows = fetch_subnets_live.invoke({}) if hasattr(fetch_subnets_live,'invoke') else fetch_subnets_live()
                for r in rows:
                    if int(r.get('netuid')) == int(nid):
                        return {
                            'tao_reserve': float(r.get('tao_reserve') or 0.0),
                            'alpha_reserve': float(r.get('alpha_reserve') or 0.0)
                        }
            except Exception:
                return None
            return None

        @bot.tree.command(name="stake_quote", description="Quote α output for staking TAO on a subnet")
        @app_commands.describe(netuid="Subnet ID", tao_amount="TAO amount", fee="Fee fraction (0..1)")
        async def stake_quote_slash(interaction: discord.Interaction, netuid: str, tao_amount: str, fee: float = 0.0):
            await interaction.response.defer()
            try:
                if not self._interaction_allowed(interaction):
                    await interaction.followup.send("Not authorized for this command.")
                    return
                nid = int(str(netuid).strip())
                amt = float(str(tao_amount).strip())
                reserves = await asyncio.to_thread(_find_reserves, nid)
                if not reserves or reserves['tao_reserve'] <= 0 or reserves['alpha_reserve'] <= 0:
                    await interaction.followup.send("No reserves found for subnet; try again later.")
                    return
                def _quote():
                    from tools.tools_subnet import calculate_stake_quote
                    p = {"tao_amount": amt, "tao_reserve": reserves['tao_reserve'], "alpha_reserve": reserves['alpha_reserve'], "fee": float(fee)}
                    return calculate_stake_quote.invoke(p) if hasattr(calculate_stake_quote,'invoke') else calculate_stake_quote(**p)
                q = await asyncio.to_thread(_quote)
                ok = bool(q.get("success"))
                color = 0x22c55e if ok else 0xef4444
                flds = []
                if ok:
                    flds = [
                        {"name": "TAO in", "value": f"{amt:.6f}", "inline": True},
                        {"name": "α out", "value": f"{float(q.get('alpha_output') or 0):.6f}", "inline": True},
                        {"name": "Slippage %", "value": f"{float(q.get('slippage_percent') or 0):.2f}", "inline": True},
                    ]
                embed, view = self._make_card(f"Stake Quote (netuid {nid})", q.get("message",""), color, flds, [])
                await interaction.followup.send(embed=embed, view=view)
                self._metrics["commands"] += 1
                await self._post_log("/stake_quote", f"netuid={nid} tao={amt}", ok=ok)
            except Exception as e:
                logger.exception("/stake_quote failed: %s", e)
                await interaction.followup.send(f"Error: {e}")
                self._metrics["errors"] += 1
                await self._post_log("/stake_quote_error", str(e), ok=False)

        @stake_quote_slash.autocomplete("netuid")
        async def stake_quote_netuid_autocomplete(interaction: discord.Interaction, current: str) -> List[app_commands.Choice[str]]:
            try:
                options = await asyncio.to_thread(_fetch_subnets_live_names)
                cur = (current or "").lower()
                filtered = [o for o in options if cur in o.lower()]
                return [app_commands.Choice(name=o, value=o.split("|")[0].strip()) for o in filtered[:20]]
            except Exception:
                return []

        @bot.tree.command(name="unstake_quote", description="Quote TAO output for unstaking α from a subnet")
        @app_commands.describe(netuid="Subnet ID", alpha_amount="α amount", fee="Fee fraction (0..1)")
        async def unstake_quote_slash(interaction: discord.Interaction, netuid: str, alpha_amount: str, fee: float = 0.0):
            await interaction.response.defer()
            try:
                if not self._interaction_allowed(interaction):
                    await interaction.followup.send("Not authorized for this command.")
                    return
                nid = int(str(netuid).strip())
                amt = float(str(alpha_amount).strip())
                reserves = await asyncio.to_thread(_find_reserves, nid)
                if not reserves or reserves['tao_reserve'] <= 0 or reserves['alpha_reserve'] <= 0:
                    await interaction.followup.send("No reserves found for subnet; try again later.")
                    return
                def _quote():
                    from tools.tools_subnet import calculate_unstake_quote
                    p = {"alpha_amount": amt, "tao_reserve": reserves['tao_reserve'], "alpha_reserve": reserves['alpha_reserve'], "fee": float(fee)}
                    return calculate_unstake_quote.invoke(p) if hasattr(calculate_unstake_quote,'invoke') else calculate_unstake_quote(**p)
                q = await asyncio.to_thread(_quote)
                ok = bool(q.get("success"))
                color = 0x22c55e if ok else 0xef4444
                flds = []
                if ok:
                    flds = [
                        {"name": "α in", "value": f"{amt:.6f}", "inline": True},
                        {"name": "TAO out", "value": f"{float(q.get('tao_output') or 0):.6f}", "inline": True},
                        {"name": "Slippage %", "value": f"{float(q.get('slippage_percent') or 0):.2f}", "inline": True},
                    ]
                embed, view = self._make_card(f"Unstake Quote (netuid {nid})", q.get("message",""), color, flds, [])
                await interaction.followup.send(embed=embed, view=view)
                self._metrics["commands"] += 1
                await self._post_log("/unstake_quote", f"netuid={nid} alpha={amt}", ok=ok)
            except Exception as e:
                logger.exception("/unstake_quote failed: %s", e)
                await interaction.followup.send(f"Error: {e}")
                self._metrics["errors"] += 1
                await self._post_log("/unstake_quote_error", str(e), ok=False)

        @unstake_quote_slash.autocomplete("netuid")
        async def unstake_quote_netuid_autocomplete(interaction: discord.Interaction, current: str) -> List[app_commands.Choice[str]]:
            try:
                options = await asyncio.to_thread(_fetch_subnets_live_names)
                cur = (current or "").lower()
                filtered = [o for o in options if cur in o.lower()]
                return [app_commands.Choice(name=o, value=o.split("|")[0].strip()) for o in filtered[:20]]
            except Exception:
                return []

        # ----- DB schema & stats -----
        @bot.tree.command(name="db_schema", description="Show database schema (or a specific table)")
        async def db_schema_slash(interaction: discord.Interaction, db_path: str = "data/market_data.db", table_name: str = ""):
            await interaction.response.defer(ephemeral=True)
            try:
                if not self._interaction_allowed(interaction):
                    await interaction.followup.send("Not authorized for this command.")
                    return
                def _call():
                    from tools.tools_database import describe_database_schema
                    p = {"db_path": db_path}
                    if table_name.strip():
                        p["table_name"] = table_name.strip()
                    return describe_database_schema.invoke(p) if hasattr(describe_database_schema,'invoke') else describe_database_schema(**p)
                res = await asyncio.to_thread(_call)
                ok = bool(res.get("success"))
                fields = [{"name": "Database", "value": db_path, "inline": False}]
                if table_name.strip():
                    schema = (res.get("schema") or {}) if isinstance(res, dict) else {}
                    cols = schema.get("columns", [])
                    lines = [f"{c.get('name')} ({c.get('type')}){' PK' if c.get('primary_key') else ''}" for c in cols]
                    fields.append({"name": f"Table {table_name}", "value": "\n".join(lines)[:1000] or "(none)", "inline": False})
                else:
                    schema = (res.get("schema") or {})
                    tables = schema.get("tables", [])
                    fields.append({"name": "Tables", "value": "\n".join([f"{t.get('name')} ({t.get('row_count')} rows)" for t in tables])[:1000] or "(none)", "inline": False})
                embed, view = self._make_card("DB Schema", "", 0x94a3b8, fields, [])
                await interaction.followup.send(embed=embed, view=view, ephemeral=True)
                self._metrics["commands"] += 1
                await self._post_log("/db_schema", f"db={db_path} table={table_name or '-'}", ok=ok)
            except Exception as e:
                logger.exception("/db_schema failed: %s", e)
                await interaction.followup.send(f"Error: {e}", ephemeral=True)
                self._metrics["errors"] += 1
                await self._post_log("/db_schema_error", str(e), ok=False)

        # Autocomplete helpers for DB
        def _suggest_db_paths() -> List[str]:
            try:
                roots = ["data", "data/alerts", "data/servicesnapshots"]
                seen = set()
                out: List[str] = []
                for r in roots:
                    p = Path(r)
                    if not p.exists():
                        continue
                    for f in p.rglob("*.db"):
                        s = str(f)
                        if s not in seen:
                            seen.add(s)
                            out.append(s)
                            if len(out) >= 30:
                                return out
                if not out:
                    out = ["data/market_data.db", "data/alerts/alerts.db", "data/api_rate_manager.db"]
                return out
            except Exception:
                return ["data/market_data.db"]

        def _suggest_tables(db_path: str) -> List[str]:
            try:
                from tools.tools_database import describe_database_schema
                res = describe_database_schema.invoke({"db_path": db_path}) if hasattr(describe_database_schema,'invoke') else describe_database_schema(db_path=db_path)
                tables = (res.get("schema") or {}).get("tables", []) if isinstance(res, dict) else []
                return [t.get("name") for t in tables if t.get("name")]
            except Exception:
                return []

        @db_schema_slash.autocomplete("db_path")
        async def db_schema_dbpath_ac(interaction: discord.Interaction, current: str) -> List[app_commands.Choice[str]]:
            paths = await asyncio.to_thread(_suggest_db_paths)
            cur = (current or "").lower()
            filtered = [p for p in paths if cur in p.lower()]
            return [app_commands.Choice(name=p, value=p) for p in filtered[:20]]

        @db_schema_slash.autocomplete("table_name")
        async def db_schema_table_ac(interaction: discord.Interaction, current: str) -> List[app_commands.Choice[str]]:
            try:
                dbp = getattr(interaction.namespace, 'db_path', 'data/market_data.db') or 'data/market_data.db'
            except Exception:
                dbp = 'data/market_data.db'
            names = await asyncio.to_thread(_suggest_tables, dbp)
            cur = (current or "").lower()
            filtered = [n for n in names if cur in n.lower()]
            return [app_commands.Choice(name=n, value=n) for n in filtered[:20]]

        @bot.tree.command(name="db_stats", description="Table statistics")
        async def db_stats_slash(interaction: discord.Interaction, db_path: str = "data/market_data.db", table_name: str = "subnet_ohlc_minute", include_distributions: bool = False):
            await interaction.response.defer(ephemeral=True)
            try:
                if not self._interaction_allowed(interaction):
                    await interaction.followup.send("Not authorized for this command.")
                    return
                def _call():
                    from tools.tools_database import get_table_statistics
                    p = {"db_path": db_path, "table_name": table_name, "include_distributions": bool(include_distributions)}
                    return get_table_statistics.invoke(p) if hasattr(get_table_statistics,'invoke') else get_table_statistics(**p)
                res = await asyncio.to_thread(_call)
                ok = bool(res.get("success"))
                stats = (res.get("statistics") or {}) if isinstance(res, dict) else {}
                fields = [
                    {"name": "Table", "value": f"{table_name}", "inline": True},
                    {"name": "Rows", "value": str(stats.get("total_rows","-")), "inline": True},
                    {"name": "Columns", "value": str(stats.get("total_columns","-")), "inline": True},
                ]
                embed, view = self._make_card("DB Table Stats", "", 0x93c5fd, fields, [])
                await interaction.followup.send(embed=embed, view=view, ephemeral=True)
                self._metrics["commands"] += 1
                await self._post_log("/db_stats", f"db={db_path} table={table_name}", ok=ok)
            except Exception as e:
                logger.exception("/db_stats failed: %s", e)
                await interaction.followup.send(f"Error: {e}", ephemeral=True)
                self._metrics["errors"] += 1
                await self._post_log("/db_stats_error", str(e), ok=False)

        @db_stats_slash.autocomplete("db_path")
        async def db_stats_dbpath_ac(interaction: discord.Interaction, current: str) -> List[app_commands.Choice[str]]:
            paths = await asyncio.to_thread(_suggest_db_paths)
            cur = (current or "").lower()
            filtered = [p for p in paths if cur in p.lower()]
            return [app_commands.Choice(name=p, value=p) for p in filtered[:20]]

        @db_stats_slash.autocomplete("table_name")
        async def db_stats_table_ac(interaction: discord.Interaction, current: str) -> List[app_commands.Choice[str]]:
            try:
                dbp = getattr(interaction.namespace, 'db_path', 'data/market_data.db') or 'data/market_data.db'
            except Exception:
                dbp = 'data/market_data.db'
            names = await asyncio.to_thread(_suggest_tables, dbp)
            cur = (current or "").lower()
            filtered = [n for n in names if cur in n.lower()]
            return [app_commands.Choice(name=n, value=n) for n in filtered[:20]]

        # ----- Retry status -----
        @bot.tree.command(name="retry_status", description="Retry queue and API usage status")
        async def retry_status_slash(interaction: discord.Interaction, hours: int = 24):
            await interaction.response.defer(ephemeral=True)
            try:
                if not self._interaction_allowed(interaction):
                    await interaction.followup.send("Not authorized for this command.")
                    return
                def _q():
                    from tools.tools_retry_manager import get_retry_queue_status, get_retry_processor_status, get_api_usage_stats
                    a = get_retry_queue_status.invoke({}) if hasattr(get_retry_queue_status,'invoke') else get_retry_queue_status()
                    b = get_retry_processor_status.invoke({}) if hasattr(get_retry_processor_status,'invoke') else get_retry_processor_status()
                    c = get_api_usage_stats.invoke({"hours": int(hours)}) if hasattr(get_api_usage_stats,'invoke') else get_api_usage_stats(hours=int(hours))
                    return a, b, c
                q, p, s = await asyncio.to_thread(_q)
                rq = (q.get('retry_queue') or {}) if isinstance(q, dict) else {}
                overall = (s.get('overall_metrics') or {}) if isinstance(s, dict) else {}
                fields = [
                    {"name": "Pending Retries", "value": str(rq.get('total_pending',0)), "inline": True},
                    {"name": "Success % (last h)", "value": str(overall.get('success_rate_percent','-')), "inline": True},
                    {"name": "Processor", "value": ("running" if (p.get('is_running') if isinstance(p, dict) else False) else "stopped"), "inline": True},
                ]
                embed, view = self._make_card("Retry & API Status", "", 0xf59e0b, fields, [])
                await interaction.followup.send(embed=embed, view=view, ephemeral=True)
                self._metrics["commands"] += 1
                await self._post_log("/retry_status", f"hours={hours}", ok=True)
            except Exception as e:
                logger.exception("/retry_status failed: %s", e)
                await interaction.followup.send(f"Error: {e}", ephemeral=True)
                self._metrics["errors"] += 1
                await self._post_log("/retry_status_error", str(e), ok=False)

        # ----- Services: OHLC run now (admin-only) -----
        @bot.tree.command(name="services_ohlc_run_now", description="Run OHLC-minute cycle now (admin)")
        async def services_ohlc_run_now_slash(interaction: discord.Interaction):
            await interaction.response.defer(ephemeral=True)
            try:
                if self._admin_user_ids and int(interaction.user.id) not in self._admin_user_ids:
                    await interaction.followup.send("Not authorized for this command.", ephemeral=True)
                    return
                def _call():
                    import requests
                    r = requests.post(f"{self._backend_base}/api/services/ohlc-minute/run-now", timeout=600)
                    r.raise_for_status()
                    return r.json()
                res = await asyncio.to_thread(_call)
                ok = bool(res.get("success", True))
                embed = discord.Embed(title="OHLC Run Now", description=str(res.get("message","")), color=0x60a5fa if ok else 0xef4444)
                await interaction.followup.send(embed=embed, ephemeral=True)
                self._metrics["commands"] += 1
                await self._post_log("/services_ohlc_run_now", "", ok=ok)
            except Exception as e:
                logger.exception("/services_ohlc_run_now failed: %s", e)
                await interaction.followup.send(f"Error: {e}", ephemeral=True)
                self._metrics["errors"] += 1
                await self._post_log("/services_ohlc_run_now_error", str(e), ok=False)

        # ----- Export CSV and send as file -----
        @bot.tree.command(name="db_export_csv", description="Export a table to CSV and send it")
        async def db_export_csv_slash(interaction: discord.Interaction, db_path: str, table_name: str, output_path: str = ""):
            await interaction.response.defer(ephemeral=True)
            try:
                # Allow non-admins, but add guardrails
                # 1) db_path must be under data/
                if not str(db_path).startswith("data/"):
                    await interaction.followup.send("db_path must be under data/", ephemeral=True)
                    return
                def _call():
                    from tools.tools_database import export_table_to_csv
                    from datetime import datetime as _dt
                    out = output_path.strip() or f"data/exports/{table_name}_{_dt.now().strftime('%Y%m%d_%H%M%S')}.csv"
                    os.makedirs(os.path.dirname(out), exist_ok=True)
                    p = {"db_path": db_path, "table_name": table_name, "output_path": out}
                    res = export_table_to_csv.invoke(p) if hasattr(export_table_to_csv,'invoke') else export_table_to_csv(**p)
                    return res
                res = await asyncio.to_thread(_call)
                ok = bool(res.get("success"))
                outp = res.get("output_path") or (output_path if output_path.strip() else None)
                if ok and outp and os.path.exists(outp):
                    # 2) file size cap ~8 MiB to avoid Discord limits
                    try:
                        size = os.path.getsize(outp)
                        if size > 8 * 1024 * 1024:
                            await interaction.followup.send(f"CSV is too large to send ({size} bytes). Try a smaller export.", ephemeral=True)
                            self._metrics["commands"] += 1
                            await self._post_log("/db_export_csv", f"db={db_path} table={table_name} too_large={size}", ok=False)
                            return
                    except Exception:
                        pass
                    try:
                        await interaction.followup.send(file=discord.File(outp, filename=os.path.basename(outp)), ephemeral=True)
                    except Exception as e:
                        await interaction.followup.send(f"Export ok but failed to send file: {e}", ephemeral=True)
                else:
                    await interaction.followup.send(f"Export failed: {res.get('error','unknown')}" , ephemeral=True)
                self._metrics["commands"] += 1
                await self._post_log("/db_export_csv", f"db={db_path} table={table_name}", ok=ok)
            except Exception as e:
                logger.exception("/db_export_csv failed: %s", e)
                await interaction.followup.send(f"Error: {e}", ephemeral=True)
                self._metrics["errors"] += 1
                await self._post_log("/db_export_csv_error", str(e), ok=False)

        @db_export_csv_slash.autocomplete("db_path")
        async def db_export_dbpath_ac(interaction: discord.Interaction, current: str) -> List[app_commands.Choice[str]]:
            paths = await asyncio.to_thread(_suggest_db_paths)
            cur = (current or "").lower()
            filtered = [p for p in paths if cur in p.lower()]
            return [app_commands.Choice(name=p, value=p) for p in filtered[:20]]

        @db_export_csv_slash.autocomplete("table_name")
        async def db_export_table_ac(interaction: discord.Interaction, current: str) -> List[app_commands.Choice[str]]:
            try:
                dbp = getattr(interaction.namespace, 'db_path', 'data/market_data.db') or 'data/market_data.db'
            except Exception:
                dbp = 'data/market_data.db'
            names = await asyncio.to_thread(_suggest_tables, dbp)
            cur = (current or "").lower()
            filtered = [n for n in names if cur in n.lower()]
            return [app_commands.Choice(name=n, value=n) for n in filtered[:20]]

        @bot.tree.command(name="subnets_live_csv", description="Generate live subnets CSV and send it")
        async def subnets_live_csv_slash(interaction: discord.Interaction, filename: str = ""):
            await interaction.response.defer(ephemeral=True)
            try:
                def _call():
                    from tools.tools_subnet import save_subnets_live_snapshot
                    from datetime import datetime as _dt
                    fn = filename.strip() or f"subnets_live_{_dt.now().strftime('%Y%m%d_%H%M%S')}.csv"
                    res = save_subnets_live_snapshot.invoke({"filename": fn}) if hasattr(save_subnets_live_snapshot,'invoke') else save_subnets_live_snapshot(filename=fn)
                    return res
                res = await asyncio.to_thread(_call)
                ok = bool(res.get("success"))
                path = res.get("file_path")
                if ok and path and os.path.exists(path):
                    await interaction.followup.send(file=discord.File(path, filename=os.path.basename(path)), ephemeral=True)
                else:
                    await interaction.followup.send(f"Snapshot failed: {res.get('error','unknown')}" , ephemeral=True)
                self._metrics["commands"] += 1
                await self._post_log("/subnets_live_csv", f"file={path}", ok=ok)
            except Exception as e:
                logger.exception("/subnets_live_csv failed: %s", e)
                await interaction.followup.send(f"Error: {e}", ephemeral=True)
                self._metrics["errors"] += 1
                await self._post_log("/subnets_live_csv_error", str(e), ok=False)

        # ----- Alerts run now (admin-only) -----
        @bot.tree.command(name="alerts_run_now", description="Run all-subnets alert cycle now (admin)")
        async def alerts_run_now_slash(interaction: discord.Interaction):
            await interaction.response.defer(ephemeral=True)
            try:
                # Admin-only
                if self._admin_user_ids and int(interaction.user.id) not in self._admin_user_ids:
                    await interaction.followup.send("Not authorized for this command.", ephemeral=True)
                    return
                def _call():
                    import requests
                    r = requests.post(f"{self._backend_base}/api/services/all-subnet-alert/run-now", timeout=60)
                    r.raise_for_status()
                    return r.json()
                res = await asyncio.to_thread(_call)
                ok = bool(res.get("success", True))
                embed = discord.Embed(title="Alerts Run Now", description=str(res.get("message","")), color=0x60a5fa if ok else 0xef4444)
                await interaction.followup.send(embed=embed, ephemeral=True)
                self._metrics["commands"] += 1
                await self._post_log("/alerts_run_now", "", ok=ok)
            except Exception as e:
                logger.exception("/alerts_run_now failed: %s", e)
                await interaction.followup.send(f"Error: {e}", ephemeral=True)
                self._metrics["errors"] += 1
                await self._post_log("/alerts_run_now_error", str(e), ok=False)

        # ----- Help -----
        @bot.tree.command(name="bot_help", description="Show bot commands and examples")
        async def help_slash(interaction: discord.Interaction):
            embed = discord.Embed(title="Bot Help", color=0x90caf9)
            embed.add_field(name="Chat", value="Mention me or DM to chat.", inline=False)
            embed.add_field(name="Presets", value="/presets, /preset_backfill preset:<pick> [netuids:CSV]", inline=False)
            embed.add_field(name="Backfill Modal", value="/backfill → enter hours/res/netuids", inline=False)
            embed.add_field(name="Stake Modal", value="/stake → enter netuid/amount [wallet/hotkey]", inline=False)
            embed.add_field(name="Agent Runner", value="/agent agent_name:<name> command:<cmd> params_json:{...}", inline=False)
            embed.add_field(name="Services", value="/services → system health", inline=False)
            embed.add_field(name="Returns", value="/returns scope:staked|all res_hint:1m top_n:10 mode:all|gainers|decliners|volatility", inline=False)
            embed.add_field(name="Examples", value="preset: last_24h_1h | backfill: hours=2,res=1m,netuids=62,83,93 | agent: data_loader_agent ohlc_backfill_preset_tool {preset:'last_24h_1h'}", inline=False)
            await interaction.response.send_message(embed=embed, ephemeral=True)

        @bot.tree.command(name="whoami", description="Show your Discord user ID")
        async def whoami_slash(interaction: discord.Interaction):
            await interaction.response.send_message(f"Your ID: {interaction.user.id}", ephemeral=True)

        # ----- Send a file from data/ as an attachment -----
        @bot.tree.command(name="send_file", description="Send a file from the data/ folder")
        @app_commands.describe(path="Path under data/ (e.g. combined/subnets_82_94.csv)")
        async def send_file_slash(interaction: discord.Interaction, path: str):
            await interaction.response.defer(ephemeral=True)
            try:
                # Allow only data/ paths; normalize input
                rel = (path or "").strip().lstrip("/\\")
                if rel.startswith("data/"):
                    rel = rel[len("data/"):]
                abs_path = os.path.abspath(os.path.join("data", rel))
                base = os.path.abspath("data")
                # Enforce base directory to prevent traversal
                if not abs_path.startswith(base + os.sep) and abs_path != base:
                    await interaction.followup.send("Invalid path. Must be under data/.", ephemeral=True)
                    return
                if not os.path.exists(abs_path) or not os.path.isfile(abs_path):
                    await interaction.followup.send("File not found.", ephemeral=True)
                    return
                # Discord attachment size safety (<= 8 MiB typical default)
                try:
                    size = os.path.getsize(abs_path)
                    if size > 8 * 1024 * 1024:
                        await interaction.followup.send(f"File too large to send ({size} bytes).", ephemeral=True)
                        return
                except Exception:
                    pass
                try:
                    await interaction.followup.send(file=discord.File(abs_path, filename=os.path.basename(abs_path)), ephemeral=True)
                except Exception as e:
                    await interaction.followup.send(f"Failed to send file: {e}", ephemeral=True)
            except Exception as e:
                logger.exception("/send_file failed: %s", e)
                await interaction.followup.send(f"Error: {e}", ephemeral=True)

        @bot.tree.command(name="config", description="Show bot config flags (no secrets)")
        async def config_slash(interaction: discord.Interaction):
            fields = [
                {"name": "Threads", "value": str(self._create_threads), "inline": True},
                {"name": "Rate Limit (s)", "value": str(self._rate_limit_sec), "inline": True},
                {"name": "Verbose", "value": str(self._verbose), "inline": True},
                {"name": "Admin Users", "value": ",".join([str(x) for x in getattr(self, '_admin_user_ids', [])]) or '-', "inline": False},
                {"name": "Sensitive DM Only", "value": str(getattr(self, '_sensitive_dm_only', True)), "inline": True},
                {"name": "Log Channel", "value": str(self._log_channel_id or '-'), "inline": True},
                {"name": "Alert DM User", "value": str(self._alert_dm_user_id or '-'), "inline": True},
            ]
            embed, view = self._make_card("Bot Config", "", 0x81c784, fields, [])
            await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

        # ----- Autocomplete for /agent -----
        def _fetch_agents() -> List[str]:
            try:
                data = requests.get(f"{self._backend_base}/api/orchestrator/agents", timeout=10).json()
                agents = list((data.get("agents") or {}).keys())
                return agents
            except Exception:
                return ["strategy_agent","data_loader_agent","subnet_data_agent","stake_agent","analysis_agent","decision_agent","database_agent"]

        @agent_slash.autocomplete("agent_name")
        async def agent_name_autocomplete(interaction: discord.Interaction, current: str) -> List[app_commands.Choice[str]]:
            try:
                names = await asyncio.to_thread(_fetch_agents)
                current_lower = (current or "").lower()
                filtered = [n for n in names if current_lower in n.lower()]
                return [app_commands.Choice(name=n, value=n) for n in filtered[:20]]
            except Exception as e:
                logger.warning(f"agent_name_autocomplete failed: {e}")
                defaults = ["analysis_agent","data_loader_agent","strategy_agent","subnet_data_agent","decision_agent","database_agent","stake_agent"]
                current_lower = (current or "").lower()
                filtered = [n for n in defaults if current_lower in n.lower()]
                return [app_commands.Choice(name=n, value=n) for n in filtered[:20]]

        def _fetch_agent_commands(name: str) -> List[str]:
            try:
                data = requests.get(f"{self._backend_base}/api/orchestrator/agent/{name}/info", timeout=10).json()
                cmds = data.get("available_commands") or []
                return cmds
            except Exception:
                return []

        @agent_slash.autocomplete("command")
        async def command_autocomplete(interaction: discord.Interaction, current: str) -> List[app_commands.Choice[str]]:
            try:
                try:
                    agent_name = getattr(interaction.namespace, 'agent_name', '') or ''
                except Exception:
                    agent_name = ''
                cmds = await asyncio.to_thread(_fetch_agent_commands, agent_name) if agent_name else []
                if not cmds:
                    # Fallback defaults per common agents
                    defaults_map = {
                        'analysis_agent': [
                            'quick_returns_summary', 'describe_dataset', 'analyze_performance'
                        ],
                        'data_loader_agent': [
                            'list_data_folder_contents', 'load_file_data', 'combine_subnet_histories',
                            'ohlc_backfill_preset_tool', 'ohlc_backfill_tool'
                        ],
                        'strategy_agent': [
                            'generate_strategy', 'update_strategy_params', 'save_strategy', 'load_strategy',
                            'ohlc_backfill_tool', 'execute_investment_strategy'
                        ],
                        'subnet_data_agent': [
                            'export_subnet', 'ohlc_run_now_tool'
                        ],
                        'decision_agent': [
                            'create_execution_plan'
                        ],
                        'database_agent': [
                            'list_available_databases', 'inspect_database', 'query_database',
                            'export_table_to_csv', 'import_csv_to_database'
                        ],
                        'stake_agent': [
                            'get_portfolio_status', 'get_portfolio_status_with_risk_metrics',
                            'validate_batch_risk_limits', 'auto_rebalance_portfolio_dry_run'
                        ],
                    }
                    cmds = defaults_map.get(agent_name, sum(defaults_map.values(), []))
                current_lower = (current or "").lower()
                filtered = [c for c in cmds if current_lower in c.lower()]
                return [app_commands.Choice(name=c, value=c) for c in filtered[:20]]
            except Exception as e:
                logger.warning(f"command_autocomplete failed: {e}")
                return []

        @agent_slash.autocomplete("params_json")
        async def params_json_autocomplete(interaction: discord.Interaction, current: str) -> List[app_commands.Choice[str]]:
            # Provide helpful parameter templates based on selected agent/command
            try:
                try:
                    agent_name = getattr(interaction.namespace, 'agent_name', '') or ''
                except Exception:
                    agent_name = ''
                try:
                    command = getattr(interaction.namespace, 'command', '') or ''
                except Exception:
                    command = ''
                suggestions: List[Dict[str, str]] = []
                if agent_name == 'analysis_agent' and command in ('quick_returns_summary', 'returns_summary'):
                    suggestions = [
                        {"name": "returns (1h, top all)", "value": '{"netuids":[62,83,93],"timeframe":"1h","res_hint":"1m","mode":"all","top_n":10}'},
                        {"name": "returns (24h gainers)", "value": '{"netuids":[62,83,93],"timeframe":"24h","mode":"gainers"}'},
                    ]
                elif agent_name == 'stake_agent' and command == 'get_portfolio_status':
                    suggestions = [
                        {"name": "portfolio (with performance)", "value": '{"include_performance":true}'},
                        {"name": "portfolio (basic)", "value": '{}'},
                    ]
                elif agent_name == 'data_loader_agent' and 'backfill' in command:
                    suggestions = [
                        {"name": "backfill preset (24h, 1h)", "value": '{"preset":"last_24h_1h","netuids":[62,83,93]}'},
                        {"name": "backfill custom (2h, 1m)", "value": '{"hours_from_end":2,"res":"1m","netuids":[62,83,93]}'},
                    ]
                elif agent_name == 'alert_agent' and command == 'alert_format_embed':
                    suggestions = [
                        {"name": "embed template", "value": '{"title":"Portfolio Price Update (live)","sections":{"top_gainers":[],"top_decliners":[],"most_volatile":[]},"timeframe":"1h"}'},
                    ]
                elif agent_name == 'alert_agent' and command in ('quick_returns_summary','returns_summary'):
                    suggestions = [
                        {"name": "returns (1h, all)", "value": '{"netuids":[62,83,93],"timeframe":"1h","mode":"all"}'},
                    ]
                elif agent_name == 'database_agent' and command == 'query_database':
                    suggestions = [
                        {"name": "SELECT top 10", "value": '{"database_ref":"market_data","query":"SELECT * FROM subnet_ohlc_minute LIMIT 10"}'},
                        {"name": "SELECT schema tables", "value": '{"database_ref":"market_data","query":"SELECT name FROM sqlite_master WHERE type=\"table\""}'},
                    ]
                elif agent_name == 'database_agent' and command == 'export_table_to_csv':
                    suggestions = [
                        {"name": "export ohlc table", "value": '{"database_ref":"market_data","table_name":"subnet_ohlc_minute","output_path":"data/exports/subnet_ohlc_minute.csv"}'},
                    ]
                cur = (current or '').lower()
                choices = [app_commands.Choice(name=s['name'], value=s['value']) for s in suggestions if cur in s['name'].lower() or cur in s['value'].lower()]
                return choices[:20]
            except Exception as e:
                logger.warning(f"params_json_autocomplete failed: {e}")
                return []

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
                elif item.get("type") == "embed":
                    await self._send_embed_async(item.get("embed"), item.get("channel_id"))
                elif item.get("type") == "file":
                    await self._send_file_async(item.get("path"), item.get("channel_id"))
                elif item.get("type") == "trade_alert":
                    await self._send_trade_alert_async(item.get("alert"), item.get("channel_id"))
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

    async def _send_embed_async(self, payload: Dict[str, Any], channel_id: Optional[int] = None):
        try:
            if not payload:
                return
            color = int(payload.get("color", 0x2563EB))
            embed = discord.Embed(title=payload.get("title") or "", description=payload.get("description"), color=color)
            for f in payload.get("fields", []) or []:
                if isinstance(f, dict):
                    embed.add_field(name=str(f.get("name", ""))[:256], value=str(f.get("value", ""))[:1024], inline=bool(f.get("inline", False)))
            if payload.get("url"):
                embed.url = str(payload.get("url"))
            view = None
            buttons = payload.get("buttons") or []
            if buttons:
                view = discord.ui.View()
                for b in buttons[:3]:
                    try:
                        view.add_item(discord.ui.Button(label=str(b.get("label","Open"))[:80], url=str(b.get("url"))))
                    except Exception:
                        continue
            chan = await self._resolve_channel(channel_id)
            if chan is not None:
                await chan.send(embed=embed, view=view)
        except Exception as e:
            logger.warning(f"Failed to send embed: {e}")

    async def _send_trade_alert_async(self, alert: Dict[str, Any], channel_id: Optional[int] = None):
        try:
            if not alert:
                return
            title = alert.get("title") or "Trade Alert"
            desc = alert.get("description") or ""
            netuid = alert.get("netuid")
            change = alert.get("change_pct")
            price = alert.get("price")
            tier = alert.get("tier") or "15m"
            suggested = alert.get("suggested_amount", "0.5")
            color = 0xf59e0b if (change is not None and change < 0) else 0x22c55e
            fields = [
                {"name": "Subnet", "value": str(netuid), "inline": True},
                {"name": "Δ%", "value": f"{change:+.2f}%" if isinstance(change,(int,float)) else "—", "inline": True},
                {"name": "Price", "value": f"{float(price):.6f} TAO/α" if isinstance(price,(int,float)) else "—", "inline": True},
                {"name": "Tier", "value": tier, "inline": True},
                {"name": "Suggest", "value": f"{suggested} TAO", "inline": True},
            ]

            class TradeAlertView(discord.ui.View):
                def __init__(self, outer: 'DiscordBotService', netuid: int, amount: str):
                    super().__init__(timeout=90)
                    self._outer = outer
                    self._netuid = int(netuid)
                    self._amount = str(amount)
                @discord.ui.button(label="Paper Buy", style=discord.ButtonStyle.success)
                async def paper_buy(self, interaction: discord.Interaction, button: discord.ui.Button):  # type: ignore
                    try:
                        payload = {"agent_name":"stake_agent","command":"auto_rebalance_portfolio_dry_run","parameters":{"netuid": self._netuid, "amount": self._amount, "side":"buy"}}
                        def _call():
                            r = requests.post(f"{self._outer._backend_base}/api/orchestrator/agent/execute", json=payload, timeout=90)
                            r.raise_for_status();
                            return r.json()
                        _ = await asyncio.to_thread(_call)
                        await interaction.response.send_message("Paper Buy simulation started.", ephemeral=True)
                    except Exception as e:
                        await interaction.response.send_message(f"Error: {e}", ephemeral=True)
                @discord.ui.button(label="Paper Sell", style=discord.ButtonStyle.secondary)
                async def paper_sell(self, interaction: discord.Interaction, button: discord.ui.Button):  # type: ignore
                    try:
                        payload = {"agent_name":"stake_agent","command":"auto_rebalance_portfolio_dry_run","parameters":{"netuid": self._netuid, "amount": self._amount, "side":"sell"}}
                        def _call():
                            r = requests.post(f"{self._outer._backend_base}/api/orchestrator/agent/execute", json=payload, timeout=90)
                            r.raise_for_status();
                            return r.json()
                        _ = await asyncio.to_thread(_call)
                        await interaction.response.send_message("Paper Sell simulation started.", ephemeral=True)
                    except Exception as e:
                        await interaction.response.send_message(f"Error: {e}", ephemeral=True)
                @discord.ui.button(label="Execute (admin)", style=discord.ButtonStyle.danger)
                async def exec_admin(self, interaction: discord.Interaction, button: discord.ui.Button):  # type: ignore
                    try:
                        if self._outer._admin_user_ids and int(interaction.user.id) not in self._outer._admin_user_ids:
                            await interaction.response.send_message("Not authorized.", ephemeral=True)
                            return
                        payload = {"agent_name":"stake_agent","command":"execute_investment_strategy","parameters":{"netuid": self._netuid, "amount": self._amount, "side":"buy"}}
                        def _call():
                            r = requests.post(f"{self._outer._backend_base}/api/orchestrator/agent/execute", json=payload, timeout=180)
                            r.raise_for_status();
                            return r.json()
                        _ = await asyncio.to_thread(_call)
                        await interaction.response.send_message("Execution submitted.", ephemeral=True)
                    except Exception as e:
                        await interaction.response.send_message(f"Error: {e}", ephemeral=True)
                @discord.ui.button(label="Snooze 15m", style=discord.ButtonStyle.primary)
                async def snooze(self, interaction: discord.Interaction, button: discord.ui.Button):  # type: ignore
                    try:
                        def _call():
                            # For now, mark snooze in server via workflow session if implemented; stub via /api/sessions
                            r = requests.post(f"{self._outer._backend_base}/api/sessions/{interaction.user.id}", json={"updates": {f"snooze_{self._netuid}": True}, "mode": "merge"}, timeout=20)
                            r.raise_for_status();
                            return r.json()
                        _ = await asyncio.to_thread(_call)
                        await interaction.response.send_message("Snoozed.", ephemeral=True)
                    except Exception as e:
                        await interaction.response.send_message(f"Error: {e}", ephemeral=True)
                @discord.ui.button(label="Promote 5m", style=discord.ButtonStyle.primary)
                async def promote5(self, interaction: discord.Interaction, button: discord.ui.Button):  # type: ignore
                    try:
                        def _call():
                            r = requests.post(f"{self._outer._backend_base}/api/services/alerts/tiers/promote", json={"netuid": self._netuid, "tier": "5m"}, timeout=20)
                            r.raise_for_status();
                            return r.json()
                        _ = await asyncio.to_thread(_call)
                        await interaction.response.send_message("Promoted to 5m.", ephemeral=True)
                    except Exception as e:
                        await interaction.response.send_message(f"Error: {e}", ephemeral=True)
                @discord.ui.button(label="Remove Watch", style=discord.ButtonStyle.secondary)
                async def remwatch(self, interaction: discord.Interaction, button: discord.ui.Button):  # type: ignore
                    try:
                        def _call():
                            r = requests.post(f"{self._outer._backend_base}/api/services/alerts/tiers/remove", json={"netuid": self._netuid}, timeout=20)
                            r.raise_for_status();
                            return r.json()
                        _ = await asyncio.to_thread(_call)
                        await interaction.response.send_message("Removed from watchlist.", ephemeral=True)
                    except Exception as e:
                        await interaction.response.send_message(f"Error: {e}", ephemeral=True)

            embed, _ = self._make_card(title, desc, color, fields, [])
            chan = await self._resolve_channel(channel_id)
            if chan is not None:
                await chan.send(embed=embed, view=TradeAlertView(self, int(netuid), str(suggested)))
        except Exception as e:
            logger.warning(f"Failed to send trade alert: {e}")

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

    async def _send_file_async(self, path: str, channel_id: Optional[int] = None):
        try:
            if not path:
                return
            # Only allow files under data/
            base = os.path.abspath("data")
            abs_path = os.path.abspath(path if path.startswith(base) else os.path.join(base, path.lstrip("/\\")))
            if not abs_path.startswith(base + os.sep) and abs_path != base:
                logger.warning(f"Blocked file send outside data/: {abs_path}")
                return
            if not os.path.exists(abs_path) or not os.path.isfile(abs_path):
                logger.warning(f"File not found for Discord send: {abs_path}")
                return
            # Size cap (default 8 MiB unless overridden)
            try:
                max_bytes = int(os.getenv("DISCORD_MAX_ATTACHMENT_BYTES", str(8 * 1024 * 1024)))
                if os.path.getsize(abs_path) > max_bytes:
                    logger.warning(f"File too large to send ({abs_path})")
                    return
            except Exception:
                pass
            chan = await self._resolve_channel(channel_id)
            if chan is not None:
                import discord
                await chan.send(file=discord.File(abs_path, filename=os.path.basename(abs_path)))
        except Exception as e:
            logger.warning(f"Failed to send file attachment: {e}")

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

    def notify_embed(self, embed: Dict[str, Any], channel_id: Optional[int] = None):
        self._outbound.put({"type": "embed", "embed": embed, "channel_id": channel_id})

    def notify_file(self, path: str, channel_id: Optional[int] = None):
        """Queue a file (under data/) to be sent as an attachment to a channel."""
        self._outbound.put({"type": "file", "path": path, "channel_id": channel_id})

    def notify_trade_alert(self, alert: Dict[str, Any], channel_id: Optional[int] = None):
        """Queue a trade alert with interactive actions (paper/execute/snooze)."""
        self._outbound.put({"type": "trade_alert", "alert": alert, "channel_id": channel_id})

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
