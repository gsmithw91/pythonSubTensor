#!/usr/bin/env python3
"""
Enhanced Discord Bot Service

Refactored modular Discord bot with improved thread handling and organized code structure.
"""

from __future__ import annotations

import asyncio
import threading
from typing import Optional, Dict, Any, List
from urllib.parse import urlparse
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

from config.logging_config import get_logger
discord_bot_logger = get_logger("discord_bot_service", extra={"service":"discord"})
from .discord_bot_config import DiscordBotConfig
from .discord_trading_commands import TradingCommands
from .discord_auto_trader_commands import AutoTraderCommands
from .discord_auto_trader_manager_commands import AutoTraderManagerCommands
from .discord_thread_manager import ThreadSessionManager, ThreadManager
from .discord_chat_handler import ChatHandler, MessageValidator
from .discord_slash_handlers import (
    GeneralHandler, PortfolioHandler, AlertsHandler, StakeHandler, 
    FileHandler, ServiceHandler, BackfillHandler, ReturnsHandler,
    DatabaseHandler, MonitoringHandler, LogsHandler
)
from .discord_security_manager import DiscordSecurityManager
from .discord_portfolio_commands import PortfolioRebalanceCommands
from logs.logger import log_discord_conversation

logger = get_logger("discord_bot_enhanced", extra={"service":"discord"})


class EnhancedDiscordBotService:
    """Enhanced Discord bot service with modular architecture."""
    # Standardized metadata
    name: str = "discord_bot"
    version: str = "0.1.0"

    def __init__(self, token: str = None, orchestrator=None) -> None:
        # Load configuration
        # Always load full environment config, then override token if provided directly.
        # This ensures admin IDs and other flags are respected even when a token is passed in.
        import os as _os
        if token:
            # Ensure env-based settings (admin IDs, flags) are loaded even when token is passed directly.
            # Inject token into env for the loader, without overriding an existing explicit env token.
            _os.environ.setdefault("DISCORD_BOT_TOKEN", token)
        self.config = DiscordBotConfig.from_environment()
        
        self.orchestrator = orchestrator
        
        # Threading and bot state
        self._thread: Optional[threading.Thread] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._bot = None
        self._running = False
        
        # Outbound message queue for non-async threads
        self._outbound: "Queue[Dict[str, Any]]" = Queue()
        
        # Metrics tracking
        self._metrics: Dict[str, int] = {"commands": 0, "errors": 0, "backfills": 0}
        
        # Initialize security manager
        self.security_manager = DiscordSecurityManager()
        
        # Initialize modular components
        self.session_manager = ThreadSessionManager(self.config.session_file_path)
        self.thread_manager = ThreadManager(self.config, self.session_manager)
        self.message_validator = MessageValidator(self.config)
        self.chat_handler = ChatHandler(self.config, self.thread_manager, self._metrics)
        
        # Initialize slash command handlers
        self.general_handler = GeneralHandler(self.config, self._metrics, self._make_card)
        self.portfolio_handler = PortfolioHandler(self.config, self._metrics, self._make_card)
        self.alerts_handler = AlertsHandler(self.config, self._metrics, self._make_card)
        self.stake_handler = StakeHandler(self.config, self._metrics, self._make_card)
        self.file_handler = FileHandler(self.config, self._metrics, self._make_card)
        self.service_handler = ServiceHandler(self.config, self._metrics, self._make_card)
        self.backfill_handler = BackfillHandler(self.config, self._metrics, self._make_card)
        self.returns_handler = ReturnsHandler(self.config, self._metrics, self._make_card)
        self.database_handler = DatabaseHandler(self.config, self._metrics, self._make_card)
        self.monitoring_handler = MonitoringHandler(self.config, self._metrics, self._make_card)
        self.logs_handler = LogsHandler(self.config, self._metrics, self._make_card)
        from .discord_slash_handlers import RebalanceHandler as _RebalanceHandler
        self.rebalance_handler = _RebalanceHandler(self.config, self._metrics, self._make_card)
        
        # Initialize secure trading and portfolio commands
        self.trading_handler = TradingCommands(self.bot)
        self.auto_trader_handler = AutoTraderCommands(self.bot)
        self.auto_trader_manager_handler = AutoTraderManagerCommands(self.bot)
        self.portfolio_rebalance_handler = None  # Will be initialized after bot creation

    # Expose bot for consumers expecting 'bot' attribute
    @property
    def bot(self):
        return self._bot
    
    def _make_card(self, title: str, description: str = "", color: int = 0x2563EB, 
                   fields: Optional[List[Dict[str, Any]]] = None, 
                   buttons: Optional[List[Dict[str, str]]] = None):
        """Create Discord embed card with optional buttons."""
        try:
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
            if buttons and len(buttons) > 0:
                view = discord.ui.View()
                for b in buttons[:3]:
                    try:
                        raw_url = (b or {}).get("url")
                        if not raw_url:
                            continue
                        url = str(raw_url).strip()
                        # Basic URL validation to avoid Discord 400s
                        if len(url) > 512:
                            logger.warning("Skipping button: URL too long (%d)", len(url))
                            continue
                        parsed = urlparse(url)
                        if parsed.scheme not in ("http", "https") or not parsed.netloc:
                            logger.warning("Skipping button: not a well-formed URL: %s", url)
                            continue
                        view.add_item(discord.ui.Button(
                            label=str(b.get("label","Open"))[:80], 
                            url=url
                        ))
                    except Exception:
                        continue
                if len(view.children) == 0:
                    view = None
            return embed, view
        except Exception:
            return None, None

    async def _safe_send_message(self, interaction_or_channel, embed, view=None, ephemeral=False, **kwargs):
        """Safely send a Discord message, handling None views properly."""
        try:
            send_kwargs = {"embed": embed, **kwargs}
            if ephemeral:
                send_kwargs["ephemeral"] = True
            if view is not None:
                send_kwargs["view"] = view
            
            if hasattr(interaction_or_channel, 'followup'):
                return await interaction_or_channel.followup.send(**send_kwargs)
            elif hasattr(interaction_or_channel, 'response'):
                return await interaction_or_channel.response.send_message(**send_kwargs)
            else:
                return await interaction_or_channel.send(**send_kwargs)
        except Exception as e:
            logger.error(f"Failed to send Discord message: {e}")
            raise

    async def _post_log(self, operation: str, details: str, ok: bool = True) -> None:
        """Post operation log to configured log channel."""
        if not self.config.log_channel_id:
            return
        
        try:
            if self._bot:
                channel = self._bot.get_channel(self.config.log_channel_id)
                if channel:
                    color = 0x22c55e if ok else 0xef4444
                    embed = discord.Embed(
                        title=f"Bot Operation: {operation}",
                        description=details,
                        color=color
                    )
                    await channel.send(embed=embed)
        except Exception as e:
            logger.debug(f"Failed to post log: {e}")

    def _build_bot(self):
        """Build the Discord bot with all handlers."""
        if discord is None:
            raise RuntimeError("discord.py is not installed. Add 'discord.py' to dependencies.")

        intents = discord.Intents.default()
        intents.message_content = True
        bot = commands.Bot(command_prefix="!", intents=intents)

        # Bot event handlers
        @bot.event
        async def on_ready():
            logger.info(f"Enhanced Discord bot connected as {bot.user}")
            try:
                # Ensure the AutoTrader manager commands cog is loaded asynchronously
                try:
                    from services.discord.discord_auto_trader_manager_commands import setup as _setup_mgr
                    await _setup_mgr(bot)
                except Exception:
                    # Non-fatal if manager commands are unavailable
                    pass
                await bot.tree.sync()
                logger.info(f"Synced {len(bot.tree.get_commands())} slash command(s)")
            except Exception as e:
                logger.warning(f"Slash command sync failed: {e}")
            # Start background task for outbound queue
            bot.loop.create_task(self._drain_outbound())

        @bot.event
        async def on_message(message: discord.Message):
            """Handle incoming messages with improved thread support."""
            # Validate message with friendly feedback
            allowed, reason = self.message_validator.evaluate_message(message)
            if not allowed:
                # Structured blocked log
                if getattr(self.config, 'conversation_logging_enabled', True):
                    try:
                        log_discord_conversation(
                            event="blocked",
                            user_id=int(message.author.id) if getattr(message, 'author', None) else None,
                            username=getattr(message.author, 'name', None),
                            guild_id=int(message.guild.id) if message.guild is not None else None,
                            channel_id=int(getattr(message.channel, 'id', 0)) or None,
                            channel_type=("dm" if message.guild is None else "channel"),
                            message_id=int(getattr(message, 'id', 0)) or None,
                            is_dm=(message.guild is None),
                            content=message.content if hasattr(message, 'content') else None,
                            success=False,
                            reason=reason,
                        )
                    except Exception:
                        pass
                try:
                    if reason == 'admin':
                        await message.channel.send("Sorry, I’m restricted to approved admins here. Ask an admin to add your ID to DISCORD_ADMIN_USER_IDS.")
                    elif reason == 'rate_limit':
                        await message.channel.send("You’re sending requests a bit fast. Please wait a few seconds and try again.")
                except Exception:
                    pass
                return
            
            # Handle chat message
            await self.chat_handler.handle_chat_message(message, bot.user)

        # Register slash commands
        self._register_slash_commands(bot)
        
        # Register traditional commands
        self._register_traditional_commands(bot)
        
        # Initialize secure portfolio rebalancing commands with orchestrator
        self.portfolio_rebalance_handler = PortfolioRebalanceCommands(
            bot, 
            self.orchestrator, 
            getattr(self, 'orchestrator_config', {})
        )
        
        self._bot = bot

    # BaseService-compatible helpers
    def status(self) -> Dict[str, Any]:
        try:
            guilds = 0
            ready = False
            if self._bot is not None:
                try:
                    guilds = len(getattr(self._bot, 'guilds', []) or [])
                    ready = True
                except Exception:
                    ready = self._running
            return {
                "running": self._running,
                "ready": ready,
                "guild_count": guilds,
                "queue_size": (self._outbound.qsize() if hasattr(self._outbound, 'qsize') else 0),
                "metrics": dict(self._metrics),
            }
        except Exception:
            return {"running": False}

    def health_check(self) -> Dict[str, Any]:
        try:
            st = self.status()
            # Degraded if configured token appears missing
            import os as _os
            token_present = bool(_os.getenv("DISCORD_BOT_TOKEN") or getattr(self.config, 'token', None))
            status = "ok" if st.get("running") and st.get("ready") else ("degraded" if token_present else "error")
            details = dict(st)
            details["token_present"] = token_present
            return {"status": status, "details": details}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_metrics(self) -> Dict[str, Any]:
        try:
            m = dict(self._metrics)
            m.update({
                "queue_size": (self._outbound.qsize() if hasattr(self._outbound, 'qsize') else 0),
            })
            return m
        except Exception:
            return {}

    def _register_slash_commands(self, bot):
        """Register all slash commands with their handlers."""

        # Local permission helpers (mirror BaseSlashHandler)
        def _interaction_allowed(interaction: discord.Interaction) -> bool:
            try:
                if self.config.admin_user_ids and int(interaction.user.id) not in self.config.admin_user_ids:
                    return False
                return True
            except Exception:
                return False

        def _sensitive_allowed(interaction: discord.Interaction) -> bool:
            try:
                if self.config.sensitive_dm_only and interaction.guild is not None:
                    return False
                return True
            except Exception:
                return False
        
        # General commands
        @bot.tree.command(name="bot_help", description="Show Discord bot command reference")
        async def bot_help_slash(interaction: discord.Interaction):
            await self.general_handler.bot_help_command(interaction)

        @bot.tree.command(name="status", description="Show bot status and health information")
        async def status_slash(interaction: discord.Interaction):
            await self.general_handler.status_command(interaction)

        @bot.tree.command(name="whoami", description="Display your Discord user ID and permissions")
        async def whoami_slash(interaction: discord.Interaction):
            await self.general_handler.whoami_command(interaction)

        @bot.tree.command(name="config", description="Show bot configuration (non-sensitive)")
        async def config_slash(interaction: discord.Interaction):
            await self.general_handler.config_command(interaction)

        @bot.tree.command(name="agent", description="Execute agent command with parameters")
        @app_commands.describe(
            agent_name="Name of the agent to execute",
            command="Command to run on the agent",
            params_json="JSON parameters for the command (optional)"
        )
        async def agent_slash(interaction: discord.Interaction, agent_name: str, command: str, params_json: str = "{}"):
            await self.general_handler.agent_command(interaction, agent_name, command, params_json)

        # Portfolio commands
        @bot.tree.command(name="portfolio", description="Get portfolio status via stake_agent")
        async def portfolio_slash(interaction: discord.Interaction):
            await self.portfolio_handler.portfolio_command(interaction)

        # Enhanced alert commands
        @bot.tree.command(name="alerts", description="Show alert services status or trigger manual runs")
        @app_commands.describe(run="Optional: portfolio|all|both to trigger manual run (admin only)")
        async def alerts_slash(interaction: discord.Interaction, run: str = ""):
            await self.alerts_handler.alerts_command(interaction, run)

        @bot.tree.command(name="alerts_run_now", description="Run all-subnets alert analysis (admin only)")
        async def alerts_run_now_slash(interaction: discord.Interaction):
            await self.alerts_handler.alerts_run_now_command(interaction)

        @bot.tree.command(name="alerts_watchlist", description="Show or modify alert watchlist tiers")
        async def alerts_watchlist_slash(
            interaction: discord.Interaction,
            action: str = "show",
            netuid: int = 0,
            tier: str = "15m",
            netuids: str = "",
        ):
            await self.alerts_handler.alerts_watchlist_command(interaction, action, netuid, tier, netuids)

        @bot.tree.command(name="alerts_config", description="Show or update alert thresholds and caps")
        async def alerts_config_slash(
            interaction: discord.Interaction,
            key: str = "",
            value: str = "",
        ):
            await self.alerts_handler.alerts_config_command(interaction, key, value)

        @bot.tree.command(name="alerts_targets", description="Set profit targets for a subnet (admin)")
        @app_commands.describe(
            netuid="Subnet ID",
            take_profit_pct="Target profit percent (e.g., 12.5)",
            reentry_pullback_pct="Re-entry pullback percent (e.g., 5)",
            snapshot_id="Optional snapshot identifier for scoping"
        )
        async def alerts_targets_slash(
            interaction: discord.Interaction,
            netuid: int,
            take_profit_pct: float,
            reentry_pullback_pct: float,
            snapshot_id: str = "",
        ):
            await self.alerts_handler.alerts_targets_command(
                interaction, netuid, take_profit_pct, reentry_pullback_pct, snapshot_id
            )

        @bot.tree.command(name="alerts_targets_overview", description="Show and update profit targets (admin)")
        @app_commands.describe(
            snapshot_id="Optional snapshot scope",
            netuid="Optional subnet to update",
            take_profit_pct="New TP% (optional)",
            reentry_pullback_pct="New re-entry % (optional)"
        )
        async def alerts_targets_overview_slash(
            interaction: discord.Interaction,
            snapshot_id: str = "",
            netuid: int = 0,
            take_profit_pct: float = 0.0,
            reentry_pullback_pct: float = 0.0,
        ):
            await self.alerts_handler.alerts_targets_overview_command(
                interaction, snapshot_id, netuid, take_profit_pct, reentry_pullback_pct
            )

        @bot.tree.command(name="alerts_targets_snapshot", description="Set active snapshot for alert targets (admin)")
        @app_commands.describe(snapshot_id="Snapshot identifier", note="Optional note")
        async def alerts_targets_snapshot_slash(
            interaction: discord.Interaction,
            snapshot_id: str,
            note: str = "",
        ):
            await self.alerts_handler.alerts_targets_snapshot_command(interaction, snapshot_id, note)

        # Stake commands
        @bot.tree.command(name="stake_quote", description="Quote α output for staking TAO on a subnet")
        @app_commands.describe(netuid="Subnet ID", tao_amount="TAO amount", fee="Fee fraction (0..1)")
        async def stake_quote_slash(interaction: discord.Interaction, netuid: str, tao_amount: str, fee: float = 0.0):
            await self.stake_handler.stake_quote_command(interaction, netuid, tao_amount, fee)

        @bot.tree.command(name="unstake_quote", description="Quote TAO output for unstaking α from a subnet")
        @app_commands.describe(netuid="Subnet ID", alpha_amount="Alpha amount to unstake", fee="Fee fraction (0..1)")
        async def unstake_quote_slash(interaction: discord.Interaction, netuid: str, alpha_amount: str, fee: float = 0.0):
            await self.stake_handler.unstake_quote_command(interaction, netuid, alpha_amount, fee)

        # File commands
        @bot.tree.command(name="files_search", description="Find files by pattern under data/")
        async def files_search_slash(
            interaction: discord.Interaction,
            pattern: str,
            file_extension: str = "",
            search_path: str = "data",
            max_results: int = 10,
        ):
            await self.file_handler.files_search_command(interaction, pattern, file_extension, search_path, max_results)

        @bot.tree.command(name="files_send", description="Send a file from data/ as an attachment")
        async def files_send_slash(interaction: discord.Interaction, path: str):
            await self.file_handler.files_send_command(interaction, path)

        # Service commands
        @bot.tree.command(name="services", description="Show backend services status")
        async def services_slash(interaction: discord.Interaction):
            await self.service_handler.services_command(interaction)

        @bot.tree.command(name="services_ohlc_run_now", description="Trigger OHLC-minute service run (admin only)")
        async def services_ohlc_run_now_slash(interaction: discord.Interaction):
            await self.service_handler.services_ohlc_run_now_command(interaction)

        # Backfill commands
        @bot.tree.command(name="presets", description="List available OHLC backfill presets")
        async def presets_slash(interaction: discord.Interaction):
            await self.backfill_handler.presets_command(interaction)

        # Returns and live data commands
        @bot.tree.command(name="returns", description="Quick returns summary and analysis")
        @app_commands.describe(
            scope="Scope of analysis (all, top, recent)",
            res_hint="Resolution hint (auto, 1min, 5min, 15min, 1h)",
            top_n="Number of top performers to show",
            mode="Display mode (summary, detailed)"
        )
        async def returns_slash(interaction: discord.Interaction, scope: str = "all", res_hint: str = "auto", top_n: int = 10, mode: str = "summary"):
            await self.returns_handler.returns_command(interaction, scope, res_hint, top_n, mode)

        # ----------------------
        # Paper trading commands (channel-gated)
        # ----------------------
        import os as _os
        try:
            PAPER_CH_ID = int((_os.getenv("DISCORD_PAPER_TRADING_CHANNEL_ID") or "").strip() or 0)
        except Exception:
            PAPER_CH_ID = 0
        # Broadcast flag (admin-toggleable)
        paper_flags = {
            "broadcast": str((_os.getenv("DISCORD_PAPER_TRADE_BROADCAST") or "1")).strip().lower() in ("1","true","yes","on"),
        }

        def _paper_channel_ok(interaction: discord.Interaction) -> bool:
            try:
                if PAPER_CH_ID and interaction.channel is not None:
                    return int(interaction.channel.id) == PAPER_CH_ID
                return True  # if not configured, allow everywhere
            except Exception:
                return True

        async def _post_json(path: str, payload: Dict[str, Any], timeout: int = 30) -> Dict[str, Any]:
            base = (self.config.backend_base_url or "http://127.0.0.1:5001").rstrip('/')
            def _do():
                r = requests.post(f"{base}{path}", json=payload, timeout=timeout)
                r.raise_for_status()
                return r.json()
            return await asyncio.to_thread(_do)

        async def _get_json(path: str, timeout: int = 30) -> Dict[str, Any]:
            base = (self.config.backend_base_url or "http://127.0.0.1:5001").rstrip('/')
            def _do():
                r = requests.get(f"{base}{path}", timeout=timeout)
                r.raise_for_status()
                return r.json()
            return await asyncio.to_thread(_do)

        async def _post_bytes(path: str, payload: Dict[str, Any], timeout: int = 60) -> bytes:
            base = (self.config.backend_base_url or "http://127.0.0.1:5001").rstrip('/')
            def _do():
                r = requests.post(f"{base}{path}", json=payload, timeout=timeout)
                r.raise_for_status()
                return r.content
            return await asyncio.to_thread(_do)

        def _find_subnet_icon_path(netuid: int) -> Optional[str]:
            import os as __os
            names = [f"{netuid}.png", f"subnet_{netuid}.png"]
            dirs = [
                __os.getenv("SUBNET_ICONS_DIR") or "assets/subnets",
                "assets/coins",
                "assets",
            ]
            for d in dirs:
                for n in names:
                    p = __os.path.join(d, n)
                    try:
                        if __os.path.exists(p):
                            return p
                    except Exception:
                        continue
            return None

        @bot.tree.command(name="paper_create_wallet", description="Create a paper wallet for this Discord user")
        @app_commands.describe(name="Optional wallet name", initial_usd="Initial USD balance", initial_tao="Initial TAO balance")
        async def paper_create_wallet_slash(interaction: discord.Interaction, name: str = "", initial_usd: float = 0.0, initial_tao: float = 0.0):
            await interaction.response.defer()
            if not _paper_channel_ok(interaction):
                await interaction.followup.send("Please use this command in the designated paper-trading channel.", ephemeral=True)
                return
            try:
                payload = {
                    "user_id": str(interaction.user.id),
                    "name": name.strip() or None,
                    "initial_usd": float(initial_usd or 0.0),
                    "initial_tao": float(initial_tao or 0.0),
                }
                res = await _post_json("/api/paper/wallets", payload)
                if not res.get("success"):
                    await interaction.followup.send(f"❌ Wallet creation failed: {res.get('error')}")
                    return
                wid = res.get("wallet_id")
                embed, view = self._make_card(
                    title="Paper Wallet Created",
                    description=f"Wallet ID: {wid}\nOwner: <@{interaction.user.id}>",
                    color=0x22c55e,
                )
                await self._safe_send_message(interaction, embed, view=view)
            except Exception as e:
                await interaction.followup.send(f"❌ Error: {e}")

        @bot.tree.command(name="paper_portfolio", description="Show your paper wallet portfolio")
        @app_commands.describe(wallet_id="Optional wallet id (defaults to your latest)")
        async def paper_portfolio_slash(interaction: discord.Interaction, wallet_id: int = 0):
            await interaction.response.defer()
            if not _paper_channel_ok(interaction):
                await interaction.followup.send("Please use this command in the designated paper-trading channel.", ephemeral=True)
                return
            try:
                wid = int(wallet_id or 0)
                if not wid:
                    look = await _get_json(f"/api/paper/wallets/by-user/{interaction.user.id}")
                if not look.get("success"):
                    await interaction.followup.send("No wallet found. Use /paper_create_wallet first.")
                    return
                wid = int((look.get("wallet") or {}).get("id") or 0)
                res = await _get_json(f"/api/paper/wallets/{wid}")
                if not res.get("success"):
                    await interaction.followup.send(f"❌ Error: {res.get('error')}")
                    return
                w = res.get("wallet") or {}
                fields = [
                    {"name": "USD", "value": f"{float(w.get('usd_balance',0.0)):.2f}", "inline": True},
                    {"name": "TAO", "value": f"{float(w.get('tao_balance',0.0)):.6f}", "inline": True},
                ]
                embed, view = self._make_card(
                    title="Paper Portfolio",
                    description=f"Wallet ID: {wid} — Owner: <@{interaction.user.id}>",
                    color=0x2563EB,
                    fields=fields,
                )
                await self._safe_send_message(interaction, embed, view=view)
            except Exception as e:
                await interaction.followup.send(f"❌ Error: {e}")

        @bot.tree.command(name="paper_trade", description="Execute a paper trade: TAO or SUBNET alpha")
        @app_commands.describe(
            asset_type="TAO or SUBNET",
            side="buy or sell",
            asset_id="Required for SUBNET (netuid)",
            qty="Quantity: TAO qty for TAO, alpha qty for SUBNET",
            usd_amount="Alternative to qty for TAO: spend USD amount",
            tao_amount="Alternative to qty for SUBNET: spend TAO amount",
            wallet_id="Your wallet id (defaults to latest)"
        )
        async def paper_trade_slash(
            interaction: discord.Interaction,
            asset_type: str,
            side: str,
            asset_id: int = 0,
            qty: float = 0.0,
            usd_amount: float = 0.0,
            tao_amount: float = 0.0,
            wallet_id: int = 0,
        ):
            await interaction.response.defer()
            if not _paper_channel_ok(interaction):
                await interaction.followup.send("Please use this command in the designated paper-trading channel.", ephemeral=True)
                return
            try:
                wid = int(wallet_id or 0)
                if not wid:
                    look = await _get_json(f"/api/paper/wallets/by-user/{interaction.user.id}")
                    if not look.get("success"):
                        await interaction.followup.send("No wallet found. Use /paper_create_wallet first.")
                        return
                    wid = int((look.get("wallet") or {}).get("id") or 0)
                payload: Dict[str, Any] = {
                    "wallet_id": wid,
                    "asset_type": asset_type,
                    "side": side,
                }
                if asset_id:
                    payload["asset_id"] = int(asset_id)
                if qty:
                    payload["qty"] = float(qty)
                if usd_amount:
                    payload["usd_amount"] = float(usd_amount)
                if tao_amount:
                    payload["tao_amount"] = float(tao_amount)
                # Snapshot before trade for PnL delta
                prev = await _get_json(f"/api/paper/wallets/{wid}")
                prev_total_usd = float(prev.get("total_value_usd") or 0.0) if prev.get("success") else 0.0
                res = await _post_json("/api/paper/trade", payload, timeout=45)
                if not res.get("success"):
                    await interaction.followup.send(f"❌ Trade failed: {res.get('error')}")
                    return
                # Compose small summary
                trade = res.get("trade") or {}
                port = (res.get("portfolio") or {})
                after_total_usd = float(port.get("total_value_usd") or 0.0)
                delta_usd = after_total_usd - prev_total_usd
                desc = f"{trade.get('side')} {trade.get('asset_type')}" + (f" netuid {trade.get('asset_id')}" if trade.get('asset_type')=='SUBNET' else "")
                fields = [
                    {"name": "Qty", "value": str(trade.get("qty")), "inline": True},
                    {"name": "Price (TAO)", "value": str(trade.get("price_tao")), "inline": True},
                    {"name": "Price (USD)", "value": f"{float(trade.get('price_usd',0.0)):.4f}", "inline": True},
                    {"name": "Notional (USD)", "value": f"{float(trade.get('notional_usd',0.0)):.2f}", "inline": True},
                    {"name": "Portfolio Δ (USD)", "value": f"{delta_usd:+.2f}", "inline": True},
                ]
                embed, view = self._make_card(
                    title="Paper Trade Executed",
                    description=desc,
                    color=0x22c55e,
                    fields=fields,
                )
                files = None
                # Try attaching subnet icon
                try:
                    if str(trade.get('asset_type')) == 'SUBNET' and trade.get('asset_id') is not None and discord is not None:
                        icon_path = _find_subnet_icon_path(int(trade.get('asset_id')))
                        if icon_path:
                            fname = f"subnet_{int(trade.get('asset_id'))}.png"
                            embed.set_thumbnail(url=f"attachment://{fname}")
                            files = [discord.File(icon_path, filename=fname)]
                except Exception:
                    pass
                await self._safe_send_message(interaction, embed, view=view, files=files)
                # Optional public summary broadcast to channel
                try:
                    if paper_flags.get("broadcast"):
                        ch = bot.get_channel(PAPER_CH_ID) if PAPER_CH_ID else None
                        if ch is None:
                            ch = interaction.channel
                        if ch is not None:
                            user_mention = f"<@{interaction.user.id}>"
                            base = f"{trade.get('side')} {trade.get('asset_type')}"
                            if trade.get('asset_type') == 'SUBNET' and trade.get('asset_id') is not None:
                                base += f" netuid {trade.get('asset_id')}"
                            summary = (
                                f"Paper trade: {user_mention} {base} qty {trade.get('qty')} @ TAO {trade.get('price_tao')} (Δ ${delta_usd:+.2f})"
                            )
                            await ch.send(summary)
                except Exception:
                    pass
            except Exception as e:
                await interaction.followup.send(f"❌ Error: {e}")

        @bot.tree.command(name="paper_chat", description="Chat with the paper trading agent (per-user wallet)")
        @app_commands.describe(message="Your request (e.g., 'buy 5 alpha on subnet 83')")
        async def paper_chat_slash(interaction: discord.Interaction, message: str):
            await interaction.response.defer()
            if not _paper_channel_ok(interaction):
                await interaction.followup.send("Please use this command in the designated paper-trading channel.")
                return
            try:
                # Ensure the user has a wallet
                uid = str(interaction.user.id)
                try:
                    _ = await _get_json(f"/api/paper/wallets/by-user/{uid}")
                except Exception:
                    _ = await _post_json("/api/paper/wallets", {"user_id": uid, "name": f"Wallet-{uid}"})

                # Invoke the paper trading agent directly (local import)
                async def _run_agent() -> str:
                    def _invoke_sync() -> str:
                        from agents.paper_trading_agent import build_paper_trading_agent
                        agent, cfg = build_paper_trading_agent()
                        state = {"messages": [{"role": "user", "content": message}], "user_id": uid}
                        result = agent.invoke(state, cfg)
                        try:
                            return result["messages"][-1].content
                        except Exception:
                            return "ok"
                    return await asyncio.to_thread(_invoke_sync)

                text = await _run_agent()
                # Respond
                embed, view = self._make_card(
                    title="Paper Trading Agent",
                    description=text[:1900],
                    color=0x6b7280,
                )
                await self._safe_send_message(interaction, embed, view=view)
            except Exception as e:
                await interaction.followup.send(f"❌ Error: {e}")

        @bot.tree.command(name="paper_fund", description="Add funds to your paper wallet (USD and/or TAO)")
        @app_commands.describe(
            usd_amount="USD to add (optional)",
            tao_amount="TAO to add (optional)",
            wallet_id="Your wallet id (defaults to latest)",
            note="Optional note for the funding ledger"
        )
        async def paper_fund_slash(
            interaction: discord.Interaction,
            usd_amount: float = 0.0,
            tao_amount: float = 0.0,
            wallet_id: int = 0,
            note: str = "",
        ):
            await interaction.response.defer()
            if not _paper_channel_ok(interaction):
                await interaction.followup.send("Please use this command in the designated paper-trading channel.")
                return
            try:
                wid = int(wallet_id or 0)
                if not wid:
                    look = await _get_json(f"/api/paper/wallets/by-user/{interaction.user.id}")
                    if not look.get("success"):
                        await interaction.followup.send("No wallet found. Use /paper_create_wallet first.")
                        return
                    wid = int((look.get("wallet") or {}).get("id") or 0)
                payload: Dict[str, Any] = {
                    "wallet_id": wid,
                    "usd_amount": float(usd_amount or 0.0),
                    "tao_amount": float(tao_amount or 0.0),
                    "note": note.strip() or None,
                }
                res = await _post_json("/api/paper/wallets/fund", payload)
                if not res.get("success"):
                    await interaction.followup.send(f"❌ Funding failed: {res.get('error')}")
                    return
                w = res.get("wallet") or {}
                fields = [
                    {"name": "USD", "value": f"{float(w.get('usd_balance',0.0)):.2f}", "inline": True},
                    {"name": "TAO", "value": f"{float(w.get('tao_balance',0.0)):.6f}", "inline": True},
                ]
                desc = f"Wallet ID: {wid} — Added ${float(usd_amount or 0.0):.2f} and {float(tao_amount or 0.0):.6f} TAO"
                embed, view = self._make_card(
                    title="Paper Wallet Funded",
                    description=desc,
                    color=0x10b981,
                    fields=fields,
                )
                await self._safe_send_message(interaction, embed, view=view)
            except Exception as e:
                await interaction.followup.send(f"❌ Error: {e}")

        @bot.tree.command(name="paper_broadcast", description="Toggle public trade summaries (admin only)")
        @app_commands.describe(enabled="on/off toggle")
        async def paper_broadcast_slash(interaction: discord.Interaction, enabled: bool):
            await interaction.response.defer(ephemeral=True)
            try:
                if not self.config.is_admin_user(int(interaction.user.id)):
                    await interaction.followup.send("Not authorized. Admin only.", ephemeral=True)
                    return
                paper_flags["broadcast"] = bool(enabled)
                await interaction.followup.send(f"Paper trade broadcast set to: {'ON' if paper_flags['broadcast'] else 'OFF'}", ephemeral=True)
            except Exception as e:
                await interaction.followup.send(f"❌ Error: {e}", ephemeral=True)

        @bot.tree.command(name="paper_simulate", description="Simulate buy-hold with optional fees/slippage")
        @app_commands.describe(
            netuids_csv="Comma-separated netuids (e.g., 83,94)",
            start_unix="Start timestamp (unix)",
            end_unix="End timestamp (unix)",
            weights_csv="Optional comma-separated weights (same length)",
            fee_pct="Fee percent (single or comma-separated per netuid)",
            slippage_pct="Slippage percent (single or comma-separated per netuid)",
            checkpoints_csv="Optional comma-separated timeline checkpoints"
        )
        async def paper_simulate_slash(
            interaction: discord.Interaction,
            netuids_csv: str,
            start_unix: int,
            end_unix: int,
            weights_csv: str = "",
            fee_pct: str = "0",
            slippage_pct: str = "0",
            checkpoints_csv: str = "",
            wallet_id: int = 0,
            attach_png: bool = True,
            attach_csv: bool = False,
        ):
            await interaction.response.defer()
            if not _paper_channel_ok(interaction):
                await interaction.followup.send("Please use this command in the designated paper-trading channel.")
                return
            try:
                import io as _io
                def _parse_csv_ints(s: str):
                    return [int(x.strip()) for x in (s or "").split(',') if x.strip()]
                def _parse_csv_floats(s: str):
                    return [float(x.strip()) for x in (s or "").split(',') if x.strip()]
                netuids = _parse_csv_ints(netuids_csv)
                weights = _parse_csv_floats(weights_csv) if weights_csv else None
                # Support single value or list for fee/slippage
                def _maybe_list(s: str):
                    arr = _parse_csv_floats(s)
                    return arr if len(arr) > 1 else (arr[0] if arr else 0.0)
                fee_val = _maybe_list(fee_pct)
                slip_val = _maybe_list(slippage_pct)
                checkpoints = _parse_csv_ints(checkpoints_csv) if checkpoints_csv else None
                # Default to latest wallet
                wid = int(wallet_id or 0)
                if not wid:
                    look = await _get_json(f"/api/paper/wallets/by-user/{interaction.user.id}")
                    if not look.get("success"):
                        await interaction.followup.send("No wallet found. Use /paper_create_wallet first.")
                        return
                    wid = int((look.get("wallet") or {}).get("id") or 0)
                payload: Dict[str, Any] = {
                    "wallet_id": wid,
                    "netuids": netuids,
                    "start_unix": int(start_unix),
                    "end_unix": int(end_unix),
                }
                if weights:
                    payload["weights"] = weights
                payload["fee_pct"] = fee_val
                payload["slippage_pct"] = slip_val
                if checkpoints:
                    payload["checkpoints"] = checkpoints
                res = await _post_json("/api/paper/simulate", payload, timeout=60)
                if not res.get("success"):
                    await interaction.followup.send(f"❌ Error: {res.get('error')}")
                    return
                end_usd = float(res.get("end_usd") or 0.0)
                start_usd = float(res.get("start_usd") or 0.0)
                ret = ((end_usd / start_usd) - 1.0) * 100.0 if start_usd > 0 else 0.0
                # Build per-netuid returns (top 5)
                rows = list(res.get("rows") or [])
                rows.sort(key=lambda r: float(r.get("return_pct") or 0.0), reverse=True)
                top_rows = rows[:5]
                net_lines = [f"#{int(r.get('netuid'))}: {float(r.get('return_pct') or 0.0):+.2f}%" for r in top_rows]
                # Timeline sample (first/mid/last up to 5 points)
                tl = list(res.get("timeline") or [])
                tl_sorted = sorted(tl, key=lambda x: int(x.get("ts", 0)))
                sample_idx = []
                if tl_sorted:
                    n = len(tl_sorted)
                    sample_idx = sorted(set([0, n//4, n//2, (3*n)//4, n-1]))
                tl_lines = []
                for i in sample_idx:
                    r = tl_sorted[i]
                    tl_lines.append(f"{int(r.get('ts'))}: MTM ${float(r.get('mtm_usd') or 0.0):,.0f} | Liq ${float(r.get('liquidation_usd') or 0.0):,.0f}")
                desc = f"Start ${start_usd:,.2f} → End ${end_usd:,.2f} ({ret:+.2f}%)"
                embed, view = self._make_card(
                    title="Paper Simulation",
                    description=desc + ("\n\nTop Netuids:\n" + "\n".join(net_lines) if net_lines else "") + ("\n\nTimeline:\n" + "\n".join(tl_lines) if tl_lines else ""),
                    color=0x7c3aed,
                )
                files = []
                # Optionally fetch and attach PNG plot
                try:
                    if attach_png and discord is not None:
                        png_bytes = await _post_bytes("/api/paper/simulate?format=png", payload, timeout=90)
                        files.append(discord.File(_io.BytesIO(png_bytes), filename="simulate.png"))
                        embed.set_image(url="attachment://simulate.png")
                except Exception:
                    pass
                # Optionally attach CSV export
                try:
                    if attach_csv and discord is not None:
                        csv_bytes = await _post_bytes("/api/paper/simulate?format=csv", payload, timeout=60)
                        files.append(discord.File(_io.BytesIO(csv_bytes), filename="simulate.csv"))
                except Exception:
                    pass
                await self._safe_send_message(interaction, embed, view=view, files=(files if files else None))

                # Optional per-netuid PnL pager with next/prev buttons
                try:
                    if rows and discord is not None:
                        per_page = 5
                        sorted_rows = sorted(rows, key=lambda r: float(r.get("return_pct") or 0.0), reverse=True)

                        def _page_embed(idx: int):
                            start = idx * per_page
                            slice_rows = sorted_rows[start:start + per_page]
                            lines = []
                            for r in slice_rows:
                                nu = int(r.get("netuid"))
                                ret = float(r.get("return_pct") or 0.0)
                                rp = float(r.get("realized_pnl_usd") or 0.0)
                                up = float(r.get("unrealized_pnl_usd") or 0.0)
                                lines.append(f"#{nu}: {ret:+.2f}%  |  Realized ${rp:+.2f}  |  Unrealized ${up:+.2f}")
                            title = "Per-Netuid PnL"
                            desc2 = "\n".join(lines) if lines else "No rows"
                            emb, vw = self._make_card(title=title, description=desc2, color=0x0ea5e9)
                            return emb

                        class _PNLPager(discord.ui.View):
                            def __init__(self):
                                super().__init__(timeout=180)
                                self.page = 0
                                self.count = (len(sorted_rows) + per_page - 1) // per_page
                                # Disable prev on first page
                                for child in self.children:
                                    pass

                            @discord.ui.button(label="Prev", style=discord.ButtonStyle.secondary)
                            async def prev(self, interaction_btn: discord.Interaction, button: discord.ui.Button):
                                self.page = max(0, self.page - 1)
                                await interaction_btn.response.edit_message(embed=_page_embed(self.page), view=self)

                            @discord.ui.button(label="Next", style=discord.ButtonStyle.primary)
                            async def next(self, interaction_btn: discord.Interaction, button: discord.ui.Button):
                                self.page = min(self.page + 1, max(0, ((len(sorted_rows) - 1) // per_page)))
                                await interaction_btn.response.edit_message(embed=_page_embed(self.page), view=self)

                            @discord.ui.button(label="Close", style=discord.ButtonStyle.danger)
                            async def close(self, interaction_btn: discord.Interaction, button: discord.ui.Button):
                                for item in self.children:
                                    item.disabled = True
                                await interaction_btn.response.edit_message(view=self)

                        pager = _PNLPager()
                        emb0 = _page_embed(0)
                        await self._safe_send_message(interaction, emb0, view=pager)
                except Exception:
                    pass
            except Exception as e:
                await interaction.followup.send(f"❌ Error: {e}")

        @bot.tree.command(name="paper_leaderboard", description="Show top paper wallets by PnL")
        @app_commands.describe(limit="Max rows to display (default 5)")
        async def paper_leaderboard_slash(interaction: discord.Interaction, limit: int = 5):
            await interaction.response.defer()
            if not _paper_channel_ok(interaction):
                await interaction.followup.send("Please use this command in the designated paper-trading channel.")
                return
            try:
                res = await _get_json("/api/paper/leaderboard")
                if not res.get("success"):
                    await interaction.followup.send(f"❌ Error: {res.get('error')}")
                    return
                rows = list(res.get("leaderboard") or [])[: max(1, min(int(limit or 5), 20))]
                lines = []
                for i, r in enumerate(rows, start=1):
                    wid = r.get("wallet_id")
                    name = r.get("name") or f"Wallet {wid}"
                    pnl = float(r.get("pnl_usd") or 0.0)
                    tot = float(r.get("total_value_usd") or 0.0)
                    lines.append(f"{i}. {name} (#{wid}) — PnL ${pnl:,.2f} / Total ${tot:,.2f}")
                desc = "\n".join(lines) if lines else "No wallets yet."
                embed, view = self._make_card(
                    title="Paper Leaderboard",
                    description=desc[:1900],
                    color=0xf59e0b,
                )
                await self._safe_send_message(interaction, embed, view=view)
            except Exception as e:
                await interaction.followup.send(f"❌ Error: {e}")

        # ----------------------
        # Admin-only DM commands
        # ----------------------
        def _is_admin_dm(interaction: discord.Interaction) -> bool:
            try:
                # Must be a DM and user must be admin
                if interaction.guild is not None:
                    return False
                return self.config.is_admin_user(int(interaction.user.id))
            except Exception:
                return False

        async def _post_orchestrator(path: str, payload: Dict[str, Any], timeout: int = 180) -> Dict[str, Any]:
            backend = self.config.backend_base_url or "http://127.0.0.1:5001"
            def _do():
                r = requests.post(f"{backend}{path}", json=payload, timeout=timeout)
                r.raise_for_status()
                return r.json()
            return await asyncio.to_thread(_do)

        def _unwrap(resp: Dict[str, Any]) -> Dict[str, Any]:
            try:
                if isinstance(resp, dict):
                    data = resp.get("data")
                    if isinstance(data, dict):
                        raw = data.get("raw_result")
                        if isinstance(raw, dict):
                            return raw
            except Exception:
                pass
            return resp or {}

        @bot.tree.command(name="admin_balance", description="[ADMIN DM] Show current portfolio balances via orchestrator")
        async def admin_balance_slash(interaction: discord.Interaction):
            await interaction.response.defer(ephemeral=True)
            if not _is_admin_dm(interaction):
                await interaction.followup.send("Not authorized. Admin DM only.", ephemeral=True)
                return
            try:
                resp = await _post_orchestrator(
                    "/api/orchestrator/agent/execute",
                    {"agent_name": "stake_agent", "command": "get_portfolio_status", "parameters": {"include_performance": True}},
                )
                data = _unwrap(resp)
                port = data.get("portfolio") or data.get("data", {}).get("portfolio") or {}
                summary = port.get("portfolio_summary") or {}
                avail = float(summary.get("available_balance", 0.0) or 0.0)
                staked = float(summary.get("total_staked", 0.0) or 0.0)
                total = float(summary.get("total_value", avail + staked) or 0.0)
                fields = [
                    {"name": "Available TAO", "value": f"{avail:.6f}", "inline": True},
                    {"name": "Total Staked", "value": f"{staked:.6f}", "inline": True},
                    {"name": "Portfolio Total", "value": f"{total:.6f}", "inline": True},
                ]
                embed, view = self._make_card(
                    title="Admin Portfolio Balances",
                    description="Current portfolio summary (admin DM)",
                    color=0x2563EB,
                    fields=fields,
                )
                await self._safe_send_message(interaction, embed, view=view, ephemeral=True)
            except Exception as e:
                await interaction.followup.send(f"❌ Error: {e}", ephemeral=True)

        @bot.tree.command(name="admin_staking", description="[ADMIN DM] Show current staking positions")
        async def admin_staking_slash(interaction: discord.Interaction):
            await interaction.response.defer(ephemeral=True)
            if not _is_admin_dm(interaction):
                await interaction.followup.send("Not authorized. Admin DM only.", ephemeral=True)
                return
            try:
                resp = await _post_orchestrator(
                    "/api/orchestrator/agent/execute",
                    {"agent_name": "stake_agent", "command": "get_portfolio_status", "parameters": {"include_positions": True}},
                )
                data = _unwrap(resp)
                port = data.get("portfolio") or data.get("data", {}).get("portfolio") or {}
                positions = (port.get("positions") or [])
                if not positions:
                    await interaction.followup.send("No staking positions found.", ephemeral=True)
                    return
                # Show top 10 positions
                lines = []
                for p in positions[:10]:
                    try:
                        lines.append(f"• Subnet {p.get('netuid')}: {float(p.get('staked_alpha', 0.0)):.6f} α")
                    except Exception:
                        continue
                embed, view = self._make_card(
                    title="Admin Staking Positions",
                    description="\n".join(lines)[:1900],
                    color=0x1f2937,
                )
                await self._safe_send_message(interaction, embed, view=view, ephemeral=True)
            except Exception as e:
                await interaction.followup.send(f"❌ Error: {e}", ephemeral=True)

        @bot.tree.command(name="admin_rebalance_suggest", description="[ADMIN DM] Generate rebalancing suggestion (no execution)")
        @app_commands.describe(amount="Target TAO to deploy (optional)", timeframe="Target timeframe (e.g., 24h)", top_n="Top N subnets")
        async def admin_rebalance_suggest_slash(interaction: discord.Interaction, amount: float = 0.0, timeframe: str = "24h", top_n: int = 6):
            await interaction.response.defer(ephemeral=True)
            if not _is_admin_dm(interaction):
                await interaction.followup.send("Not authorized. Admin DM only.", ephemeral=True)
                return
            try:
                # Create workflow and execute a few steps for a dry suggestion
                wf = await _post_orchestrator(
                    "/api/orchestrator/agent/execute",
                    {
                        "agent_name": "orchestrator",
                        "command": "create_workflow_state_enhanced",
                        "parameters": {
                            "workflow_name": "llm_research_validate_only",
                            "parameters": {
                                "investment_amount": float(amount) if amount > 0 else 0.0,
                                "risk_tolerance": "moderate",
                                "target_timeframe": timeframe,
                                "top_n": int(top_n),
                            },
                            "output_format": "json",
                        },
                    },
                )
                wf_raw = _unwrap(wf)
                workflow_id = (wf_raw or {}).get("workflow_id")
                if not workflow_id:
                    await interaction.followup.send("Failed to create workflow", ephemeral=True)
                    return
                # Execute first three steps best-effort
                for step in range(1, 4):
                    try:
                        await _post_orchestrator(
                            "/api/orchestrator/agent/execute",
                            {"agent_name": "orchestrator", "command": "execute_workflow_step_enhanced", "parameters": {"workflow_id": workflow_id, "step_number": step}},
                            timeout=240,
                        )
                    except Exception:
                        break
                status_wrapped = await _post_orchestrator(
                    "/api/orchestrator/agent/execute",
                    {"agent_name": "orchestrator", "command": "get_workflow_status_enhanced", "parameters": {"workflow_id": workflow_id}},
                )
                status = _unwrap(status_wrapped)
                sc = (status or {}).get("shared_context", {}) or {}
                recs = sc.get("recommendations") or sc.get("strategy_agent_results") or {}
                text = str(recs) if isinstance(recs, (dict, list)) else (status.get("message") or "No recommendations available yet.")
                # Trim text for Discord
                if len(text) > 1800:
                    text = text[:1800] + "…"
                embed, view = self._make_card(
                    title="Admin Rebalance Suggestion",
                    description=f"Workflow: {workflow_id}\n```{text}```",
                    color=0xE67E22,
                )
                await self._safe_send_message(interaction, embed, view=view, ephemeral=True)
            except Exception as e:
                await interaction.followup.send(f"❌ Error: {e}", ephemeral=True)

        @bot.tree.command(name="admin_live_subnets", description="[ADMIN DM] Show top live subnet performers")
        @app_commands.describe(top_n="Number of top performers to show")
        async def admin_live_subnets_slash(interaction: discord.Interaction, top_n: int = 10):
            await interaction.response.defer(ephemeral=True)
            if not _is_admin_dm(interaction):
                await interaction.followup.send("Not authorized. Admin DM only.", ephemeral=True)
                return
            try:
                # Reuse returns endpoint via orchestrator pre-routing
                resp = await _post_orchestrator(
                    "/api/orchestrator/agent/execute",
                    {
                        "agent_name": "orchestrator",
                        "command": "returns_quick_summary",
                        "parameters": {"scope": "top", "res_hint": "auto", "top_n": int(top_n), "mode": "summary"},
                    },
                )
                data = _unwrap(resp)
                summary = data.get("summary") or data.get("text") or str(data)
                if len(summary) > 1800:
                    summary = summary[:1800] + "…"
                embed, view = self._make_card(
                    title="Admin Live Subnets",
                    description=f"```{summary}```",
                    color=0x22c55e,
                )
                await self._safe_send_message(interaction, embed, view=view, ephemeral=True)
            except Exception as e:
                await interaction.followup.send(f"❌ Error: {e}", ephemeral=True)

        # One-shot: Backfill → LLM plan → dry-run validate, then post results
        @bot.tree.command(name="invest_plan_dry", description="Backfill → LLM plan (amount) → dry-run validate and post results")
        @app_commands.describe(
            amount="Investment amount in TAO (e.g., 0.7)",
            timeframe="Target timeframe (e.g., 24h, 7d)",
            top_n="Top N subnets to consider",
            netuids="Optional CSV of subnet IDs (override discovery)",
            preset="Optional backfill preset (default: last_24h_1h)"
        )
        async def invest_plan_dry_slash(
            interaction: discord.Interaction,
            amount: float,
            timeframe: str = "24h",
            top_n: int = 6,
            netuids: str = "",
            preset: str = "last_24h_1h",
        ):
            await interaction.response.defer()
            try:
                if not _interaction_allowed(interaction) or not _sensitive_allowed(interaction):
                    await interaction.followup.send("Not authorized for this command.")
                    return
                if not self.config.can_write_stakes(int(interaction.user.id)):
                    await interaction.followup.send("Not authorized for stake operations.", ephemeral=True)
                    return

                backend = self.config.backend_base_url or "http://127.0.0.1:5001"
                async def _post_retry(path: str, payload: Dict[str, Any], retries: int = 5, backoff: float = 0.75):
                    last_err = None
                    for i in range(max(1, retries)):
                        try:
                            def _do():
                                r = requests.post(f"{backend}{path}", json=payload, timeout=180)
                                r.raise_for_status()
                                return r.json()
                            res = await asyncio.to_thread(_do)
                            return res
                        except Exception as e:
                            last_err = e
                            await asyncio.sleep(backoff * (1 + i))
                    raise last_err if last_err else RuntimeError("request_failed")

                # Helper to unwrap orchestrator formatted responses
                def _unwrap(resp: Dict[str, Any]) -> Dict[str, Any]:
                    try:
                        if isinstance(resp, dict):
                            data = resp.get("data")
                            if isinstance(data, dict):
                                raw = data.get("raw_result")
                                if isinstance(raw, dict):
                                    return raw
                    except Exception:
                        pass
                    return resp or {}

                # Step 1: Backfill preset (best-effort)
                bf_params: Dict[str, Any] = {"preset": preset}
                if netuids.strip():
                    try:
                        bf_params["netuids"] = [int(x) for x in netuids.replace(" ", "").split(",") if x]
                    except Exception:
                        pass
                try:
                    _ = await _post_retry("/api/orchestrator/agent/execute", {
                        "agent_name": "strategy_agent",
                        "command": "ohlc_backfill_preset_tool",
                        "parameters": bf_params,
                    })
                except Exception as e:
                    logger.warning(f"Backfill preset failed (non-fatal): {e}")

                # Step 2: Create LLM dry-run workflow
                await asyncio.sleep(0.8)
                wf = await _post_retry("/api/orchestrator/agent/execute", {
                    "agent_name": "orchestrator",
                    "command": "create_workflow_state_enhanced",
                    "parameters": {
                        "workflow_name": "llm_research_validate_only",
                        "parameters": {
                            "investment_amount": float(amount),
                            "risk_tolerance": "moderate",
                            "target_timeframe": timeframe,
                            "top_n": int(top_n),
                            **({"netuids": [int(x) for x in netuids.replace(' ', '').split(',') if x]} if netuids.strip() else {})
                        },
                        "output_format": "json",
                        "enable_real_time_updates": True,
                    }
                })
                wf_raw = _unwrap(wf)
                workflow_id = (wf_raw or {}).get("workflow_id")
                if not workflow_id:
                    err_msg = (wf_raw or {}).get("error") or (wf or {}).get("message") or "Failed to create workflow"
                    await interaction.followup.send(f"❌ {err_msg}", ephemeral=True)
                    return

                # Step 3: Execute steps 1..4
                for step in range(1, 5):
                    try:
                        _ = await _post_retry("/api/orchestrator/agent/execute", {
                            "agent_name": "orchestrator",
                            "command": "execute_workflow_step_enhanced",
                            "parameters": {"workflow_id": workflow_id, "step_number": step}
                        })
                    except Exception as e:
                        logger.warning(f"Step {step} failed: {e}")
                        break

                # Step 4: Get status and summarize
                status_wrapped = await _post_retry("/api/orchestrator/agent/execute", {
                    "agent_name": "orchestrator",
                    "command": "get_workflow_status_enhanced",
                    "parameters": {"workflow_id": workflow_id}
                })
                status = _unwrap(status_wrapped)
                sc = (status or {}).get("shared_context", {}) or {}
                ops = sc.get("batch_operations") or sc.get("stake_operations") or []
                total = sum(float(o.get("amount", 0.0)) for o in ops)

                # --- Auto risk-aware scaling before confirm ---
                risk_info = {}
                portfolio = {}
                try:
                    risk_wrapped = await _post_retry("/api/orchestrator/agent/execute", {
                        "agent_name": "stake_agent",
                        "command": "get_risk_config",
                        "parameters": {}
                    })
                    risk_info = _unwrap(risk_wrapped) or {}
                except Exception:
                    risk_info = {}
                try:
                    port_wrapped = await _post_retry("/api/orchestrator/agent/execute", {
                        "agent_name": "stake_agent",
                        "command": "get_portfolio_status",
                        "parameters": {"include_performance": False, "include_risk_metrics": False}
                    })
                    port = _unwrap(port_wrapped) or {}
                    # Normalize portfolio from formatted response
                    portfolio = (port.get("portfolio") or port.get("data", {}).get("portfolio") or {}) if isinstance(port, dict) else {}
                except Exception:
                    portfolio = {}

                hints_extra = []
                try:
                    # Extract numbers
                    ps = portfolio.get("portfolio_summary") or {}
                    total_balance = float(ps.get("total_value", 0.0) or 0.0)
                    free_balance = float(ps.get("available_balance", 0.0) or 0.0)
                    # Estimate current staked as total - free if missing
                    staked_amount = float(ps.get("total_staked", max(0.0, total_balance - free_balance)))
                    rc = (risk_info.get("risk_config") or risk_info or {})
                    min_cash_pct = float(rc.get("min_cash_reserve_pct", 20.0) or 0.0)
                    max_exposure_pct = float(rc.get("max_total_exposure_pct", 80.0) or 80.0)

                    # Compute constraints
                    required_reserve = (min_cash_pct / 100.0) * total_balance
                    max_by_reserve = max(0.0, free_balance - required_reserve)
                    max_by_exposure = max(0.0, (max_exposure_pct / 100.0) * total_balance - staked_amount)
                    allowed = min(float(total or 0.0), max_by_reserve, max_by_exposure)

                    if allowed < (total or 0.0) - 1e-12:
                        scale = allowed / total if total > 0 else 0.0
                        # Scale each op proportionally and filter tiny ops
                        new_ops = []
                        for o in ops:
                            amt = float(o.get("amount", 0.0) or 0.0)
                            new_amt = round(amt * scale, 6)
                            if new_amt >= 0.001:
                                o2 = dict(o)
                                o2["amount"] = new_amt
                                new_ops.append(o2)
                        ops = new_ops
                        total = sum(float(o.get("amount", 0.0)) for o in ops)
                        hints_extra.append(f"Scaled to satisfy risk: reserve>={required_reserve:.3f} TAO, exposure<={max_exposure_pct:.1f}%")
                        hints_extra.append(f"Projected exposure: {((staked_amount + total) / total_balance * 100.0) if total_balance>0 else 0:.1f}% • Free after ops: {max(0.0, free_balance - total):.3f} TAO")
                    else:
                        # Still show projected metrics
                        hints_extra.append(f"Projected exposure: {((staked_amount + total) / total_balance * 100.0) if total_balance>0 else 0:.1f}% • Free after ops: {max(0.0, free_balance - total):.3f} TAO")
                except Exception:
                    pass
                # Decision stats (if available)
                dec = sc.get("decision_agent_results") or {}
                dec_actions = 0
                try:
                    sa = dec.get("staking_actions") or {}
                    dec_actions = len((sa or {}).get("actions") or [])
                except Exception:
                    dec_actions = 0
                # Summarize findings; include helpful hints if no ops
                fields = [
                    {"name": "Workflow", "value": workflow_id, "inline": False},
                    {"name": "Prepared Ops", "value": str(len(ops)), "inline": True},
                    {"name": "Decision Actions", "value": str(dec_actions), "inline": True},
                    {"name": "Total TAO", "value": f"{total:.6f}", "inline": True},
                ]
                risk_err = (sc.get("stake_agent_results") or {}).get("error")
                if risk_err:
                    fields.append({"name": "Risk Validate", "value": f"Error: {risk_err}", "inline": False})
                if isinstance(dec, dict) and dec.get("error"):
                    fields.append({"name": "Decision", "value": f"Error: {dec.get('error')}", "inline": False})
                # If no ops, surface why and next hints
                if len(ops) == 0:
                    hints = []
                    if isinstance(dec, dict) and dec.get("staking_actions"):
                        sa = dec.get("staking_actions")
                        try:
                            count = len((sa or {}).get("actions") or [])
                            hints.append(f"Decision produced {count} actions; preparing batch may have filtered small amounts or zero free TAO.")
                        except Exception:
                            pass
                    if total <= 0:
                        hints.append("Ensure free TAO is available; ops are scaled to free balance and <0.001 TAO are filtered.")
                    if hints:
                        fields.append({"name": "Why No Ops", "value": "\n".join(hints)[:900], "inline": False})

                embed, view = self._make_card(
                    title="LLM Investment Plan (Dry-Run)",
                    description=f"Amount: {amount} TAO • TF: {timeframe} • Top N: {top_n}",
                    color=0x22c55e if len(ops) > 0 else 0xf59e0b,
                    fields=fields,
                    buttons=None,
                )
                await self._safe_send_message(interaction, embed, view=view, ephemeral=True)
                await self._post_log("/invest_plan_dry", f"wf={workflow_id}")
            except Exception as e:
                logger.exception("/invest_plan_dry failed: %s", e)
                await interaction.followup.send(f"❌ Error: {e}")
        
        # One-shot live execute with confirmation
        @bot.tree.command(name="invest_execute", description="Backfill → LLM plan → dry-run → Confirm to execute staking")
        @app_commands.describe(
            amount="Investment amount in TAO (e.g., 0.7)",
            timeframe="Target timeframe (e.g., 24h, 7d)",
            top_n="Top N subnets to consider",
            netuids="Optional CSV of subnet IDs (override discovery)",
            preset="Optional backfill preset (default: last_24h_1h)"
        )
        async def invest_execute_slash(
            interaction: discord.Interaction,
            amount: float,
            timeframe: str = "24h",
            top_n: int = 6,
            netuids: str = "",
            preset: str = "last_24h_1h",
        ):
            # Predeclare UI helper lists so they exist even if exceptions occur before later assignment
            hints_extra: list[str] = []
            await interaction.response.defer()
            try:
                if not _interaction_allowed(interaction) or not _sensitive_allowed(interaction):
                    await interaction.followup.send("Not authorized for this command.")
                    return
                if not self.config.can_write_stakes(int(interaction.user.id)):
                    await interaction.followup.send("Not authorized for stake operations.", ephemeral=True)
                    return

                backend = self.config.backend_base_url or "http://127.0.0.1:5001"
                async def _post(path: str, payload: Dict[str, Any]):
                    def _do():
                        r = requests.post(f"{backend}{path}", json=payload, timeout=180)
                        r.raise_for_status()
                        return r.json()
                    return await asyncio.to_thread(_do)
                async def _post_retry(path: str, payload: Dict[str, Any], retries: int = 3, backoff: float = 0.6):
                    last = None
                    for i in range(max(1, retries)):
                        try:
                            return await _post(path, payload)
                        except Exception as e:
                            last = e
                            await asyncio.sleep(backoff * (1 + i))
                    if last:
                        raise last
                    raise RuntimeError("request_failed")
                def _unwrap(resp: Dict[str, Any]) -> Dict[str, Any]:
                    try:
                        if isinstance(resp, dict):
                            data = resp.get("data")
                            if isinstance(data, dict):
                                raw = data.get("raw_result")
                                if isinstance(raw, dict):
                                    return raw
                    except Exception:
                        pass
                    return resp or {}

                # Backfill (best-effort)
                bf_params: Dict[str, Any] = {"preset": preset}
                if netuids.strip():
                    try:
                        bf_params["netuids"] = [int(x) for x in netuids.replace(" ", "").split(",") if x]
                    except Exception:
                        pass
                try:
                    _ = await _post_retry("/api/orchestrator/agent/execute", {
                        "agent_name": "strategy_agent",
                        "command": "ohlc_backfill_preset_tool",
                        "parameters": bf_params,
                    })
                except Exception:
                    pass

                # Create workflow
                wf = await _post_retry("/api/orchestrator/agent/execute", {
                    "agent_name": "orchestrator",
                    "command": "create_workflow_state_enhanced",
                    "parameters": {
                        "workflow_name": "llm_research_validate_only",
                        "parameters": {
                            "investment_amount": float(amount),
                            "risk_tolerance": "moderate",
                            "target_timeframe": timeframe,
                            "top_n": int(top_n),
                            **({"netuids": [int(x) for x in netuids.replace(' ', '').split(',') if x]} if netuids.strip() else {})
                        },
                        "output_format": "json",
                        "enable_real_time_updates": True,
                    }
                })
                wf_raw = _unwrap(wf)
                workflow_id = (wf_raw or {}).get("workflow_id")
                if not workflow_id:
                    err_msg = (wf_raw or {}).get("error") or (wf or {}).get("message") or "Failed to create workflow"
                    await interaction.followup.send(f"❌ {err_msg}", ephemeral=True)
                    return

                # Execute steps 1..4
                for step in range(1, 5):
                    try:
                        _ = await _post_retry("/api/orchestrator/agent/execute", {
                            "agent_name": "orchestrator",
                            "command": "execute_workflow_step_enhanced",
                            "parameters": {"workflow_id": workflow_id, "step_number": step}
                        })
                    except Exception:
                        break

                # Build confirmation view
                await asyncio.sleep(0.5)
                status_wrapped = await _post_retry("/api/orchestrator/agent/execute", {
                    "agent_name": "orchestrator",
                    "command": "get_workflow_status_enhanced",
                    "parameters": {"workflow_id": workflow_id}
                })
                status = _unwrap(status_wrapped)
                sc = (status or {}).get("shared_context", {}) or {}
                ops = sc.get("batch_operations") or sc.get("stake_operations") or []
                total = sum(float(o.get("amount", 0.0)) for o in ops)
                # Decision stats (if available)
                dec = sc.get("decision_agent_results") or {}
                dec_actions = 0
                try:
                    sa = dec.get("staking_actions") or {}
                    dec_actions = len((sa or {}).get("actions") or [])
                except Exception:
                    dec_actions = 0

                self_outer = self
                class ConfirmView(discord.ui.View):
                    def __init__(self, *, timeout: Optional[float] = 60.0, post_async=None):
                        super().__init__(timeout=timeout)
                        self.executed = False
                        self._post_async = post_async

                    @discord.ui.button(label="Confirm Execute", style=discord.ButtonStyle.success)
                    async def confirm(self, interaction_btn: discord.Interaction, button: discord.ui.Button):
                        try:
                            # Immediately defer to avoid interaction timeout (3s limit)
                            try:
                                await interaction_btn.response.defer(ephemeral=True, thinking=True)
                            except Exception:
                                pass
                            # Enforce DM-only + admin checks for sensitive actions
                            if not _interaction_allowed(interaction_btn) or not _sensitive_allowed(interaction_btn):
                                await interaction_btn.followup.send("Not authorized for this action.", ephemeral=True)
                                return
                            # Enforce stake-write permission again on button press
                            if not self_outer.config.can_write_stakes(int(interaction_btn.user.id)):
                                await interaction_btn.followup.send("Not authorized for execution.", ephemeral=True)
                                return
                            # Fetch latest ops from workflow
                            st_wrapped = await self._post_async("/api/orchestrator/agent/execute", {
                                "agent_name": "orchestrator",
                                "command": "get_workflow_status_enhanced",
                                "parameters": {"workflow_id": workflow_id}
                            })
                            st = _unwrap(st_wrapped)
                            _sc = (st or {}).get("shared_context", {}) or {}
                            _ops = _sc.get("batch_operations") or _sc.get("stake_operations") or []
                            try:
                                logger.info(f"/invest_execute confirm: executing {len(_ops)} ops; sample={_ops[:3]}")
                            except Exception:
                                pass
                            if not _ops:
                                await interaction_btn.followup.send("No operations to execute.", ephemeral=True)
                                return
                            # Execute batch add
                            exec_res = await self._post_async("/api/orchestrator/agent/execute", {
                                "agent_name": "stake_agent",
                                "command": "batch_stake_add",
                                "parameters": {"operations": _ops, "validate_risk": True}
                            })
                            exec_raw = _unwrap(exec_res)
                            if isinstance(exec_raw, dict) and (exec_raw.get("success") is False or exec_raw.get("error")):
                                err = exec_raw.get("error") or exec_raw.get("message") or "Execution failed"
                                await interaction_btn.followup.send(f"❌ {err}", ephemeral=True)
                                return
                            self.executed = True
                            # Build summary if available
                            try:
                                summ = ((exec_raw or {}).get("summary") or (exec_raw.get("data") or {}).get("summary")) if isinstance(exec_raw, dict) else None
                                if isinstance(summ, dict):
                                    succ = int(summ.get("successful_operations", 0))
                                    fail = int(summ.get("failed_operations", 0))
                                    tot = int(summ.get("total_operations", 0))
                                    amt = float(summ.get("total_amount", 0.0))
                                    await interaction_btn.followup.send(f"✅ Batch executed: {succ}/{tot} successful • {amt:.6f} TAO", ephemeral=True)
                                else:
                                    await interaction_btn.followup.send(f"✅ Executed {len(_ops)} ops.", ephemeral=True)
                            except Exception:
                                await interaction_btn.followup.send(f"✅ Executed {len(_ops)} ops.", ephemeral=True)
                            # Schedule post-execution auto-rebalance if enabled
                            try:
                                asyncio.create_task(self_outer._schedule_post_execute_rebalance(workflow_id))
                            except Exception:
                                pass
                        except Exception as e:
                            try:
                                await interaction_btn.followup.send(f"❌ Execution failed: {e}", ephemeral=True)
                            except Exception:
                                pass

                    @discord.ui.button(label="Cancel", style=discord.ButtonStyle.danger)
                    async def cancel(self, interaction_btn: discord.Interaction, button: discord.ui.Button):
                        await interaction_btn.response.send_message("Cancelled.", ephemeral=True)
                        self.stop()

                    @discord.ui.button(label="Force Execute (Bypass Risk)", style=discord.ButtonStyle.secondary)
                    async def force_execute(self, interaction_btn: discord.Interaction, button: discord.ui.Button):
                        try:
                            try:
                                await interaction_btn.response.defer(ephemeral=True, thinking=True)
                            except Exception:
                                pass
                            if not _interaction_allowed(interaction_btn) or not _sensitive_allowed(interaction_btn):
                                await interaction_btn.followup.send("Not authorized for this action.", ephemeral=True)
                                return
                            if not self_outer.config.can_write_stakes(int(interaction_btn.user.id)):
                                await interaction_btn.followup.send("Not authorized for execution.", ephemeral=True)
                                return
                            st_wrapped = await self._post_async("/api/orchestrator/agent/execute", {
                                "agent_name": "orchestrator",
                                "command": "get_workflow_status_enhanced",
                                "parameters": {"workflow_id": workflow_id}
                            })
                            st = _unwrap(st_wrapped)
                            _sc = (st or {}).get("shared_context", {}) or {}
                            _ops = _sc.get("batch_operations") or _sc.get("stake_operations") or []
                            if not _ops:
                                await interaction_btn.followup.send("No operations to execute.", ephemeral=True)
                                return
                            exec_res = await self._post_async("/api/orchestrator/agent/execute", {
                                "agent_name": "stake_agent",
                                "command": "batch_stake_add",
                                "parameters": {"operations": _ops, "validate_risk": False}
                            })
                            exec_raw = _unwrap(exec_res)
                            if isinstance(exec_raw, dict) and (exec_raw.get("success") is False or exec_raw.get("error")):
                                err = exec_raw.get("error") or exec_raw.get("message") or "Execution failed"
                                await interaction_btn.followup.send(f"❌ {err}", ephemeral=True)
                                return
                            try:
                                summ = ((exec_raw or {}).get("summary") or (exec_raw.get("data") or {}).get("summary")) if isinstance(exec_raw, dict) else None
                                if isinstance(summ, dict):
                                    succ = int(summ.get("successful_operations", 0))
                                    tot = int(summ.get("total_operations", 0))
                                    amt = float(summ.get("total_amount", 0.0))
                                    await interaction_btn.followup.send(f"✅ Forced batch executed: {succ}/{tot} successful • {amt:.6f} TAO", ephemeral=True)
                                else:
                                    await interaction_btn.followup.send(f"✅ Forced executed {len(_ops)} ops.", ephemeral=True)
                            except Exception:
                                await interaction_btn.followup.send(f"✅ Forced executed {len(_ops)} ops.", ephemeral=True)
                        except Exception as e:
                            try:
                                await interaction_btn.followup.send(f"❌ Force execute failed: {e}", ephemeral=True)
                            except Exception:
                                pass

                fields = [
                    {"name": "Workflow", "value": workflow_id, "inline": False},
                    {"name": "Prepared Ops", "value": str(len(ops)), "inline": True},
                    {"name": "Decision Actions", "value": str(dec_actions), "inline": True},
                    {"name": "Total TAO", "value": f"{total:.6f}", "inline": True},
                    {"name": "Note", "value": "Only free TAO is used; reserve and guardrails enforced.", "inline": False},
                ]
                if len(ops) == 0:
                    why = ["No executable amount after scaling to free TAO or decision produced no BUY actions."]
                    if hints_extra:
                        why.extend(hints_extra)
                    fields.append({"name": "Why No Ops", "value": "\n".join(why)[:900], "inline": False})
                    await interaction.followup.send(embed=self._make_card(
                        title="LLM Investment Plan — No Executable Ops",
                        description=f"Amount: {amount} TAO • TF: {timeframe} • Top N: {top_n}",
                        color=0xf59e0b,
                        fields=fields,
                        buttons=None
                    )[0], ephemeral=True)
                    return
                if len(ops) == 0 and hints_extra:
                    fields.append({"name": "Why No Ops (details)", "value": "\n".join(hints_extra)[:900], "inline": False})
                # Add risk status field if we applied scaling or projections available
                if hints_extra:
                    fields.append({
                        "name": "Risk/Exposure",
                        "value": "\n".join(hints_extra)[:900],
                        "inline": False
                    })
                embed, _ = self._make_card(
                    title="LLM Investment Plan — Confirm to Execute",
                    description=f"Amount: {amount} TAO • TF: {timeframe} • Top N: {top_n}",
                    color=0x2563EB,
                    fields=fields,
                    buttons=None,
                )
                view = ConfirmView(timeout=120.0, post_async=_post)
                await self._safe_send_message(interaction, embed, view=view, ephemeral=True)
            except Exception as e:
                logger.exception("/invest_execute failed: %s", e)
                await interaction.followup.send(f"❌ Error: {e}")

        # Decision-driven rebalance (one-click)
        @bot.tree.command(name="rebalance_decision", description="Run decision-driven rebalance: portfolio → strategy → plan; optional confirm to execute")
        @app_commands.describe(
            risk_tolerance="Risk tolerance (low|moderate|high)",
            target_timeframe="Target timeframe (12h|24h|48h|7d)",
            diversification_mode="Diversification mode (equal_weight|weighted|single)",
            override_execute="Bypass risk validation and execute plan as-is"
        )
        async def rebalance_decision_slash(
            interaction: discord.Interaction,
            risk_tolerance: str = "moderate",
            target_timeframe: str = "24h",
            diversification_mode: str = "equal_weight",
            override_execute: bool = False,
        ):
            await interaction.response.defer(ephemeral=True)
            try:
                if not _interaction_allowed(interaction):
                    await interaction.followup.send("Not authorized for this command.", ephemeral=True)
                    return

                backend = self.config.backend_base_url or "http://127.0.0.1:5001"
                def _post(path: str, payload: Dict[str, Any]):
                    r = requests.post(f"{backend}{path}", json=payload, timeout=180)
                    r.raise_for_status()
                    return r.json()
                def _unwrap(resp: Dict[str, Any]) -> Dict[str, Any]:
                    try:
                        data = resp.get('data') or {}
                        raw = data.get('raw_result')
                        if isinstance(raw, dict):
                            return raw
                    except Exception:
                        pass
                    return resp or {}

                # Create the rebalance workflow with defaults / provided params
                wf = _post('/api/orchestrator/agent/execute', {
                    'agent_name': 'orchestrator',
                    'command': 'create_workflow_state_enhanced',
                    'parameters': {
                        'workflow_name': 'rebalance_with_decision',
                        'parameters': {
                            'risk_tolerance': risk_tolerance,
                            'target_timeframe': target_timeframe,
                            'diversification_mode': diversification_mode,
                        },
                        'output_format': 'json',
                        'enable_real_time_updates': True,
                    }
                })
                wf_raw = _unwrap(wf)
                workflow_id = wf_raw.get('workflow_id')
                if not workflow_id:
                    await interaction.followup.send(f"❌ Failed to create workflow: {(wf_raw.get('error') or '')}", ephemeral=True)
                    return

                # Execute all steps in template
                # We will step through up to 5 steps as defined in template
                for step in range(1, 6):
                    try:
                        _post('/api/orchestrator/agent/execute', {
                            'agent_name': 'orchestrator',
                            'command': 'execute_workflow_step_enhanced',
                            'parameters': { 'workflow_id': workflow_id, 'step_number': step }
                        })
                    except Exception:
                        break

                status = _post('/api/orchestrator/agent/execute', {
                    'agent_name': 'orchestrator',
                    'command': 'get_workflow_status_enhanced',
                    'parameters': { 'workflow_id': workflow_id }
                })
                s = _unwrap(status)
                sc = (s or {}).get('shared_context') or {}
                preview = sc.get('ui_batch_preview') or {}
                ops = preview.get('operations') or sc.get('batch_operations') or []
                total = preview.get('total_tao') or sum(float(o.get('amount', 0.0)) for o in ops)
                issues = (sc.get('stake_agent_results') or {}).get('issues') or []

                fields = []
                fields.append({ 'name': 'Template', 'value': 'rebalance_with_decision', 'inline': True })
                fields.append({ 'name': 'Params', 'value': f"risk={risk_tolerance} timeframe={target_timeframe} mode={diversification_mode}", 'inline': False })
                fields.append({ 'name': 'Planned Ops', 'value': f"{len(ops)} op(s) • {total:.6f} TAO", 'inline': False })
                if issues:
                    fields.append({ 'name': 'Risk Issues', 'value': "\n".join(issues)[:900], 'inline': False })

                # Build a confirm+execute view similar to invest_execute flow
                self_outer = self
                class RebalanceConfirmView(discord.ui.View):
                    def __init__(self, *, timeout: Optional[float] = 120.0):
                        super().__init__(timeout=timeout)
                        self.executed = False

                    @discord.ui.button(label="Confirm Execute", style=discord.ButtonStyle.success)
                    async def confirm(self, interaction_btn: discord.Interaction, button: discord.ui.Button):
                        try:
                            # Permissions
                            if not _interaction_allowed(interaction_btn) or not self_outer.config.can_write_stakes(int(interaction_btn.user.id)):
                                await interaction_btn.response.send_message("Not authorized to execute stakes.", ephemeral=True)
                                return
                            try:
                                await interaction_btn.response.defer(ephemeral=True, thinking=True)
                            except Exception:
                                pass
                            if not ops:
                                await interaction_btn.followup.send("No operations to execute.", ephemeral=True)
                                return
                            # Execute via stake_agent.batch_stake_add; use override_execute to bypass validation
                            exec_payload = {
                                'agent_name': 'stake_agent',
                                'command': 'batch_stake_add',
                                'parameters': {
                                    'operations': ops,
                                    'validate_risk': (not override_execute)
                                }
                            }
                            exec_res_wrapped = _post('/api/orchestrator/agent/execute', exec_payload)
                            exec_res = _unwrap(exec_res_wrapped)
                            ok = bool(exec_res.get('success', True))
                            # Provide a compact summary
                            summary = (exec_res.get('data') or {}).get('summary') if isinstance(exec_res.get('data'), dict) else None
                            msg = f"Executed: {ok}. "
                            if summary:
                                msg += f"Ops: {summary.get('successful_operations',0)}/{summary.get('total_operations',0)} • TAO: {summary.get('total_amount',0):.6f}"
                            await interaction_btn.followup.send(msg, ephemeral=True)
                            self.executed = ok
                        except Exception as e:
                            logger.exception("Rebalance confirm execute failed: %s", e)
                            await interaction_btn.followup.send(f"❌ Execution error: {e}", ephemeral=True)

                embed, view = self._make_card(
                    title="Decision Rebalance Plan",
                    description=f"Workflow: {workflow_id}",
                    color=0x3b82f6,
                    fields=fields,
                    buttons=None
                )
                await self._safe_send_message(interaction, embed, view=RebalanceConfirmView(), ephemeral=True)
            except Exception as e:
                logger.exception("/rebalance_decision failed: %s", e)
                await interaction.followup.send(f"❌ Error: {e}", ephemeral=True)

        @bot.tree.command(name="subnets_live", description="Show top subnets by TAO/α reserves")
        @app_commands.describe(
            top_n="Number of top subnets to display",
            min_alpha_reserve="Minimum alpha reserve threshold"
        )
        async def subnets_live_slash(interaction: discord.Interaction, top_n: int = 10, min_alpha_reserve: float = 0.0):
            await self.returns_handler.subnets_live_command(interaction, top_n, min_alpha_reserve)

        # Strategy automation (returns-driven)
        @bot.tree.command(name="stake_returns", description="Run returns-driven strategy automation workflow")
        @app_commands.describe(
            amount="TAO amount to allocate",
            timeframe="Lookback window (e.g., 24h, 7d)",
            res="OHLC resolution (1m, 5m, 15m)",
            top_n="Top N subnets by return",
            netuids="Optional CSV of subnet IDs",
            strategy_type="Strategy type (balanced, conservative, aggressive, momentum)",
            risk_tolerance="Risk tolerance (low, moderate, high)"
        )
        async def stake_returns_slash(
            interaction: discord.Interaction,
            amount: float,
            timeframe: str = "24h",
            res: str = "5m",
            top_n: int = 5,
            netuids: str = "",
            strategy_type: str = "balanced",
            risk_tolerance: str = "moderate",
        ):
            await interaction.response.defer()
            try:
                backend = self.config.backend_base_url or "http://127.0.0.1:5001"
                # Convert timeframe to hours
                tf = timeframe.strip().lower()
                hours_from_end = 24
                try:
                    if tf.endswith("h"): hours_from_end = int(float(tf[:-1]))
                    elif tf.endswith("d"): hours_from_end = int(float(tf[:-1]) * 24)
                    else: hours_from_end = int(float(tf))
                except Exception:
                    hours_from_end = 24
                try:
                    resp = requests.post(
                        f"{backend}/api/orchestrator/workflow/create",
                        json={
                            "workflow_name": "stake_by_timeframe_returns",
                            "parameters": {
                                "hours_from_end": hours_from_end,
                                "res": res,
                                "netuids": [int(x) for x in netuids.split(',') if x.strip().isdigit()] if netuids else None,
                                "remaining_tao": amount,
                                "strategy_type": strategy_type,
                                "risk_tolerance": risk_tolerance,
                                "timeframe": timeframe,
                                "top_n": top_n,
                            },
                            "output_format": "json",
                            "enable_real_time_updates": True,
                        },
                        timeout=15,
                    )
                    if resp.status_code != 200:
                        await interaction.followup.send(f"❌ Failed to create workflow: HTTP {resp.status_code}")
                        return
                    wf = resp.json()
                    workflow_id = wf.get("workflow_id")
                    if not workflow_id:
                        await interaction.followup.send("❌ Workflow creation response missing ID")
                        return
                    # Kick off steps sequentially (non-blocking loop)
                    max_steps = int(wf.get("total_steps", 4))
                    exec_ok = True
                    for i in range(1, max_steps + 1):
                        step_resp = requests.post(
                            f"{backend}/api/orchestrator/workflow/execute-step",
                            json={"workflow_id": workflow_id, "step_number": i},
                            timeout=60,
                        )
                        if step_resp.status_code != 200:
                            exec_ok = False
                            break
                    # Send Discord embed
                    embed, view = self._make_card(
                        title="🤖 Strategy Automation Started",
                        description=f"Workflow `{workflow_id}` initiated for {amount} TAO over {timeframe} (res {res}).",
                        color=0x8B5CF6,
                        fields=[
                            {"name": "Strategy Type", "value": strategy_type, "inline": True},
                            {"name": "Risk", "value": risk_tolerance, "inline": True},
                            {"name": "Top N", "value": str(top_n), "inline": True},
                        ],
                        buttons=[
                            {"label": "Workflow Status", "url": f"{backend}/api/orchestrator/workflow/{workflow_id}/status"},
                            {"label": "Returns Explorer", "url": f"{backend}/returns"},
                        ]
                    )
                    await interaction.followup.send(embed=embed, view=view)
                    # Queue a strategy workflow alert for monitoring channel
                    self.send_strategy_workflow_alert(
                        workflow_id=workflow_id,
                        status="started",
                        remaining_tao=amount,
                        timeframe=timeframe,
                        strategy_type=strategy_type,
                        risk_tolerance=risk_tolerance,
                        workflow_url=f"{backend}/api/orchestrator/workflow/{workflow_id}/status",
                        returns_url=f"{backend}/returns",
                    )
                except Exception as e:
                    await interaction.followup.send(f"❌ Error: {e}")
            except Exception as e:
                await interaction.followup.send(f"❌ Failed to start automation: {e}")

        # Database commands
        @bot.tree.command(name="db_schema", description="Show database schema information")
        @app_commands.describe(
            db_path="Database path to examine",
            table_name="Specific table name (optional)"
        )
        async def db_schema_slash(interaction: discord.Interaction, db_path: str, table_name: str = ""):
            await self.database_handler.db_schema_command(interaction, db_path, table_name)

        # Monitoring commands
        @bot.tree.command(name="retry_status", description="Show retry queue and API usage status")
        @app_commands.describe(hours="Number of hours to look back for statistics")
        async def retry_status_slash(interaction: discord.Interaction, hours: int = 24):
            await self.monitoring_handler.retry_status_command(interaction, hours)

        # Logs commands
        @bot.tree.command(name="logs_recent", description="Summarize recent log issues")
        @app_commands.describe(lookback_minutes="Lookback window in minutes (default 180)")
        async def logs_recent_slash(interaction: discord.Interaction, lookback_minutes: int = 180):
            await self.logs_handler.logs_recent_command(interaction, lookback_minutes)

        @bot.tree.command(name="logs_startup", description="Find startup-related issues in logs")
        @app_commands.describe(lookback_minutes="Lookback window in minutes (default 180)")
        async def logs_startup_slash(interaction: discord.Interaction, lookback_minutes: int = 180):
            await self.logs_handler.logs_startup_command(interaction, lookback_minutes)

        @bot.tree.command(name="logs_search", description="Search logs for a pattern")
        @app_commands.describe(pattern="Regex pattern to search", case_insensitive="Case-insensitive search (default true)")
        async def logs_search_slash(interaction: discord.Interaction, pattern: str, case_insensitive: bool = True):
            await self.logs_handler.logs_search_command(interaction, pattern, case_insensitive)

        # Rebalance commands
        @bot.tree.command(name="rebalance_status", description="Show drift vs targets")
        async def rebalance_status_slash(interaction: discord.Interaction):
            await self.rebalance_handler.rebalance_status_command(interaction)

        @bot.tree.command(name="rebalance_set_target", description="Set target % for a subnet")
        @app_commands.describe(netuid="Subnet ID", target_pct="Target allocation %", snapshot_id="Optional snapshot id")
        async def rebalance_set_target_slash(interaction: discord.Interaction, netuid: int, target_pct: float, snapshot_id: str = ""):
            await self.rebalance_handler.rebalance_set_target_command(interaction, netuid, target_pct, snapshot_id)

        @bot.tree.command(name="rebalance_rules", description="Set drift threshold and execution flags")
        @app_commands.describe(drift_threshold_pct="Drift % threshold", min_trade_tao="Minimum trade TAO", execute_auto="Auto-execute", dry_run="Dry-run", snapshot_id="Optional snapshot id")
        async def rebalance_rules_slash(interaction: discord.Interaction, drift_threshold_pct: float, min_trade_tao: float, execute_auto: bool, dry_run: bool, snapshot_id: str = ""):
            await self.rebalance_handler.rebalance_rules_command(interaction, drift_threshold_pct, min_trade_tao, execute_auto, dry_run, snapshot_id)

        @bot.tree.command(name="rebalance_run_now", description="Run rebalancing workflow (admin only)")
        @app_commands.describe(dry_run="Whether to run as dry-run only")
        async def rebalance_run_now_slash(interaction: discord.Interaction, dry_run: bool = True):
            await self.rebalance_handler.rebalance_run_now_command(interaction, dry_run)

        # Trading Advisor Commands
        @bot.tree.command(name="trading_advice", description="Get AI-powered trading advice")
        @app_commands.describe(
            question="Your trading question",
            mode="Trading mode: manual (advice only) or automated (execution plan)"
        )
        async def trading_advice_slash(interaction: discord.Interaction, question: str, mode: str = "manual"):
            await self.trading_handler.trading_advice(interaction, question, mode)

        @bot.tree.command(name="market_status", description="Get current market analysis and status")
        async def market_status_slash(interaction: discord.Interaction):
            await self.trading_handler.market_status(interaction)

        @bot.tree.command(name="portfolio_advice", description="Get portfolio analysis and optimization advice")
        async def portfolio_advice_slash(interaction: discord.Interaction):
            await self.trading_handler.portfolio_advice(interaction)

        @bot.tree.command(name="subnet_opportunities", description="Find subnet investment opportunities")
        async def subnet_opportunities_slash(interaction: discord.Interaction):
            await self.trading_handler.subnet_opportunities(interaction)

        @bot.tree.command(name="risk_advice", description="Get risk assessment and management advice")
        @app_commands.describe(risk_level="Risk tolerance: low, medium, high")
        async def risk_advice_slash(interaction: discord.Interaction, risk_level: str = "medium"):
            await self.trading_handler.risk_advice(interaction, risk_level)

        @bot.tree.command(name="auto_trade_plan", description="Generate automated trading execution plan")
        @app_commands.describe(
            strategy="Trading strategy focus",
            amount="TAO amount to allocate (optional)"
        )
        async def auto_trade_plan_slash(interaction: discord.Interaction, strategy: str, amount: str = ""):
            await self.trading_handler.auto_trade_plan(interaction, strategy, amount)

    def _register_traditional_commands(self, bot):
        """Register traditional ! commands for backward compatibility."""
        
        @bot.command(name="ping")
        async def ping(ctx):
            await ctx.send("pong")

        @bot.command(name="status")
        async def status_cmd(ctx):
            await ctx.send("Enhanced bot is running. Use slash commands for full functionality.")

    async def _drain_outbound(self):
        """Drain the outbound message queue."""
        while True:
            try:
                # Check for messages in queue
                try:
                    msg = self._outbound.get_nowait()
                    await self._process_outbound_message(msg)
                except Empty:
                    pass
                
                # Sleep briefly to prevent busy waiting
                await asyncio.sleep(0.1)
                
            except Exception as e:
                logger.error(f"Error in outbound queue processing: {e}")
                await asyncio.sleep(1)

    async def _schedule_post_execute_rebalance(self, workflow_id: str):
        """After a successful execute, optionally run a delayed auto-rebalance.

        Reads env:
        - AUTO_REBALANCE_ENABLE: '1'|'true' to enable (default 0)
        - AUTO_REBALANCE_DELAY_SECONDS: int seconds (default 300)
        - AUTO_REBALANCE_MIN_DELTA_PCT: float threshold (default 2.0)
        - AUTO_REBALANCE_EXECUTE: '1' to execute rebalancing (default 0)
        """
        try:
            import os
            try:
                from config.loader import load_config as _load_cfg
                cfg = _load_cfg()
                ar = (cfg.get('auto_rebalance') or {}) if isinstance(cfg.get('auto_rebalance'), dict) else {}
            except Exception:
                ar = {}
            enable = (str(ar.get('enable', '')).lower() in ('1','true','yes','on')) or (os.getenv('AUTO_REBALANCE_ENABLE', '0') in ('1','true','True'))
            if not enable:
                return
            delay_s = int(ar.get('delay_seconds') or os.getenv('AUTO_REBALANCE_DELAY_SECONDS', '300'))
            threshold = float(ar.get('min_delta_pct') or os.getenv('AUTO_REBALANCE_MIN_DELTA_PCT', '2.0'))
            do_execute = (str(ar.get('execute', '')).lower() in ('1','true','yes','on')) or (os.getenv('AUTO_REBALANCE_EXECUTE', '0') in ('1','true','True'))
            backend = self.config.backend_base_url or "http://127.0.0.1:5001"

            await asyncio.sleep(max(0, delay_s))

            # Helper HTTP
            def _post(path: str, payload: Dict[str, Any]):
                r = requests.post(f"{backend}{path}", json=payload, timeout=180)
                r.raise_for_status()
                return r.json()
            def _unwrap(resp: Dict[str, Any]) -> Dict[str, Any]:
                if isinstance(resp, dict):
                    data = resp.get('data')
                    if isinstance(data, dict):
                        raw = data.get('raw_result')
                        if isinstance(raw, dict):
                            return raw
                return resp or {}

            # Pull latest workflow status to derive target allocations
            st_wrapped = _post("/api/orchestrator/agent/execute", {
                "agent_name": "orchestrator",
                "command": "get_workflow_status_enhanced",
                "parameters": {"workflow_id": workflow_id}
            })
            st = _unwrap(st_wrapped)
            sc = (st or {}).get("shared_context", {}) or {}
            strat = sc.get("investment_strategy") or sc.get("strategy") or {}
            alloc_map = {}
            try:
                # Strategy may contain explicit allocation map in TAO amounts
                am = strat.get("allocation") or {}
                if isinstance(am, dict) and am:
                    total = sum(float(v) for v in am.values())
                    if total > 0:
                        for k, v in am.items():
                            try:
                                alloc_map[int(k)] = (float(v) / total) * 100.0
                            except Exception:
                                continue
            except Exception:
                alloc_map = {}
            if not alloc_map:
                # Fallback: equal weight across any prepared ops
                ops = sc.get("batch_operations") or sc.get("stake_operations") or []
                if ops:
                    w = 100.0 / max(1, len(ops))
                    for o in ops:
                        try:
                            alloc_map[int(o.get("netuid"))] = w
                        except Exception:
                            continue
            if not alloc_map:
                return

            # Dry-run rebalance
            reb_wrapped = _post("/api/orchestrator/agent/execute", {
                "agent_name": "stake_agent",
                "command": "auto_rebalance_portfolio",
                "parameters": {"target_allocations": alloc_map, "dry_run": True, "rebalance_threshold": float(threshold)}
            })
            reb = _unwrap(reb_wrapped)
            plan = reb if isinstance(reb, dict) else {}
            needs = bool(plan.get("needs_rebalancing", False))
            trades = int(plan.get("total_trades", 0)) if isinstance(plan.get("total_trades"), (int,float)) else 0

            # Optionally execute
            executed = False
            if do_execute and needs and trades > 0:
                try:
                    reb2_wrapped = _post("/api/orchestrator/agent/execute", {
                        "agent_name": "stake_agent",
                        "command": "auto_rebalance_portfolio",
                        "parameters": {"target_allocations": alloc_map, "dry_run": False, "rebalance_threshold": float(threshold)}
                    })
                    _ = _unwrap(reb2_wrapped)
                    executed = True
                except Exception:
                    executed = False

            # Notify default channel if configured
            try:
                ch_id = self.config.default_channel_id
                if ch_id:
                    title = "Post-Execution Auto-Rebalance"
                    desc = f"Threshold {threshold:.1f}% • Trades: {trades} • Executed: {'Yes' if executed else 'No'}"
                    fields = [
                        {"name": "Workflow", "value": workflow_id, "inline": False},
                        {"name": "Needs Rebalancing", "value": str(needs), "inline": True},
                        {"name": "Execute Enabled", "value": str(do_execute), "inline": True},
                    ]
                    embed, view = self._make_card(title, desc, 0x0ea5e9, fields, [])
                    channel = self._bot.get_channel(int(ch_id))
                    if channel:
                        await channel.send(embed=embed, view=view)
            except Exception:
                pass
        except Exception as e:
            try:
                ch_id = getattr(self.config, 'default_channel_id', None)
                if ch_id:
                    embed, view = self._make_card("Auto-Rebalance Error", str(e)[:1000], 0xef4444, [], [])
                    channel = self._bot.get_channel(int(ch_id))
                    if channel:
                        await channel.send(embed=embed, view=view)
            except Exception:
                pass

    async def _process_outbound_message(self, msg: Dict[str, Any]):
        """Process an outbound message from the queue."""
        try:
            msg_type = msg.get("type")
            if msg_type == "alert" and self.config.default_channel_id:
                channel = self._bot.get_channel(self.config.default_channel_id)
                if channel:
                    embed, view = self._make_card(
                        title=msg.get("title", "Alert"),
                        description=msg.get("description", ""),
                        color=msg.get("color", 0x2563EB)
                    )
                    await channel.send(embed=embed, view=view)
            elif msg_type == "embed":
                # Generic embed sender with optional fields/buttons and optional channel override
                ch_id = msg.get("channel_id") or self.config.default_channel_id
                if ch_id:
                    channel = self._bot.get_channel(int(ch_id))
                    if channel:
                        title = msg.get("title") or ""
                        desc = msg.get("description") or ""
                        color = int(msg.get("color") or 0x2563EB)
                        fields = msg.get("fields") or []
                        buttons = msg.get("buttons") or []
                        # Optional content (for mentions) and critical flag to auto-mention
                        content = msg.get("content") or None
                        if (msg.get("critical") is True) and self.config.critical_mention_enable:
                            mentions: list[str] = []
                            try:
                                for uid in (self.config.critical_mention_users or []):
                                    mentions.append(f"<@{int(uid)}>")
                                for rid in (self.config.critical_mention_roles or []):
                                    mentions.append(f"<@&{int(rid)}>")
                            except Exception:
                                pass
                            if self.config.critical_mention_text:
                                mentions.append(self.config.critical_mention_text)
                            if mentions:
                                prefix = " ".join(mentions)
                                content = f"{prefix} {content}" if content else prefix
                        embed, view = self._make_card(title, desc, color, fields, buttons)
                        if content:
                            await channel.send(content=content, embed=embed, view=view)
                        else:
                            await channel.send(embed=embed, view=view)
            elif msg_type == "text":
                ch_id = msg.get("channel_id") or self.config.default_channel_id
                if ch_id:
                    channel = self._bot.get_channel(int(ch_id))
                    if channel:
                        await channel.send(msg.get("content") or msg.get("text") or "")
            elif msg_type == "trade_alert":
                ch_id = msg.get("channel_id") or self.config.default_channel_id
                if ch_id:
                    channel = self._bot.get_channel(int(ch_id))
                    if channel:
                        p = msg.get("payload") or {}
                        title = p.get("title") or "Trade Alert"
                        # Append suggested action inline to make alert actionable
                        desc = p.get("description") or ""
                        if p.get("suggested_action"):
                            desc = (desc + "\n\nTry: " + str(p.get("suggested_action"))).strip()
                        color = 0x16a34a if "Momentum" in title or "Re-Entry" in title else 0xef4444
                        fields = []
                        n = p.get("netuid")
                        if n is not None:
                            fields.append({"name": "Subnet", "value": str(n), "inline": True})
                        if p.get("price") is not None:
                            fields.append({"name": "Price", "value": f"{float(p['price']):.6f} TAO/α", "inline": True})
                        if p.get("change_pct") is not None:
                            fields.append({"name": "Δ%", "value": f"{float(p['change_pct']):+.2f}%", "inline": True})
                        # Include current position context when available
                        try:
                            pos = p.get("position") or {}
                            tao_val = pos.get("tao_value")
                            alpha_amt = pos.get("alpha_amount")
                            if tao_val is not None:
                                fields.append({"name": "Position (TAO)", "value": f"{float(tao_val):.6f}", "inline": True})
                            if alpha_amt is not None:
                                fields.append({"name": "Position (α)", "value": f"{float(alpha_amt):.6f}", "inline": True})
                        except Exception:
                            pass
                        # Prefer buttons provided by payload; else provide sensible defaults
                        buttons = []
                        try:
                            for b in (p.get("buttons") or [])[:3]:
                                if isinstance(b, dict) and b.get("label") and b.get("url"):
                                    buttons.append({"label": str(b.get("label")), "url": str(b.get("url"))})
                        except Exception:
                            buttons = []
                        if not buttons:
                            try:
                                from tools.url_utils import normalize_base, build_url
                                base = normalize_base(self.config.backend_base_url, "http://127.0.0.1:5001")
                                base_ui = normalize_base(self.config.frontend_base_url or base.replace(":5001", ":3000"))
                                if n is not None:
                                    buttons.append({"label": "Returns", "url": build_url(base, "/returns", {"scope": "all", "mode": "all", "netuids": n, "timeframe": "1h", "res_hint": "1m"})})
                                    buttons.append({"label": "Stake UI", "url": f"{base_ui}?netuid={n}"})
                            except Exception:
                                pass
                        embed, view = self._make_card(title, desc, color, fields, buttons)
                        await channel.send(embed=embed, view=view)
            elif msg_type == "strategy_workflow" and self.config.default_channel_id:
                channel = self._bot.get_channel(self.config.default_channel_id)
                if channel:
                    # Build a distinct embed for automated strategy workflows
                    title = msg.get("title") or "🤖 Automated Strategy Workflow"
                    desc = msg.get("description") or "Monitoring automated strategy execution"
                    color = msg.get("color", 0x8B5CF6)  # purple
                    fields = []
                    for k in ["workflow_id", "strategy_id", "strategy_type", "risk_tolerance", "timeframe", "remaining_tao", "status", "progress"]:
                        v = msg.get(k)
                        if v is not None:
                            fields.append({"name": k.replace('_',' ').title(), "value": f"{v}", "inline": True})
                    # Optional allocations summary
                    alloc = msg.get("allocation") or {}
                    if isinstance(alloc, dict) and alloc:
                        top = list(alloc.items())[:8]
                        alloc_text = "\n".join([f"Subnet {k}: {v} TAO" for k, v in top])
                        fields.append({"name": "Allocations", "value": alloc_text, "inline": False})
                    # Optional buttons
                    buttons = []
                    if msg.get("workflow_url"):
                        buttons.append({"label": "View Workflow", "url": msg["workflow_url"]})
                    if msg.get("returns_url"):
                        buttons.append({"label": "Returns Explorer", "url": msg["returns_url"]})
                    embed, view = self._make_card(title, desc, color, fields, buttons)
                    await channel.send(embed=embed, view=view)
        except Exception as e:
            logger.error(f"Failed to process outbound message: {e}")

    # Public API methods
    def start(self) -> None:
        """Start the Discord bot service."""
        if self._running:
            logger.warning("Discord bot service is already running")
            return

        self._running = True
        self._thread = threading.Thread(target=self._run_bot, daemon=True)
        self._thread.start()
        logger.info("Discord bot service started")

    def stop(self) -> None:
        """Stop the Discord bot service."""
        if not self._running:
            return

        self._running = False
        if self._loop and not self._loop.is_closed():
            asyncio.run_coroutine_threadsafe(self._bot.close(), self._loop)
        
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5)
        
        logger.info("Discord bot service stopped")

    def _run_bot(self) -> None:
        """Run the bot in its own thread with asyncio loop."""
        try:
            self._loop = asyncio.new_event_loop()
            asyncio.set_event_loop(self._loop)
            
            self._build_bot()
            self._loop.run_until_complete(self._bot.start(self.config.token))
        except Exception as e:
            logger.error(f"Discord bot failed to start: {e}")
        finally:
            self._running = False

    def send_alert(self, title: str, description: str = "", color: int = 0x2563EB) -> None:
        """Send an alert message to the default channel."""
        msg = {
            "type": "alert",
            "title": title,
            "description": description,
            "color": color
        }
        self._outbound.put(msg)

    # Back-compat helpers for services using notify_* API
    def notify_embed(self, embed: Dict[str, Any], channel_id: Optional[int] = None) -> None:
        msg = {"type": "embed", "channel_id": channel_id, **(embed or {})}
        self._outbound.put(msg)

    def notify_message(self, content: str, channel_id: Optional[int] = None) -> None:
        msg = {"type": "text", "channel_id": channel_id, "content": content}
        self._outbound.put(msg)

    def notify_trade_alert(self, payload: Dict[str, Any], channel_id: Optional[int] = None) -> None:
        msg = {"type": "trade_alert", "channel_id": channel_id, "payload": payload}
        self._outbound.put(msg)

    def send_strategy_workflow_alert(self, *, workflow_id: str, status: str, strategy_id: Optional[str] = None,
                                     strategy_type: Optional[str] = None, risk_tolerance: Optional[str] = None,
                                     timeframe: Optional[str] = None, remaining_tao: Optional[float] = None,
                                     allocation: Optional[Dict[str, Any]] = None,
                                     workflow_url: Optional[str] = None, returns_url: Optional[str] = None) -> None:
        """Send a specialized alert for automated strategy workflows."""
        msg = {
            "type": "strategy_workflow",
            "workflow_id": workflow_id,
            "status": status,
            "strategy_id": strategy_id,
            "strategy_type": strategy_type,
            "risk_tolerance": risk_tolerance,
            "timeframe": timeframe,
            "remaining_tao": remaining_tao,
            "allocation": allocation or {},
            "workflow_url": workflow_url,
            "returns_url": returns_url,
        }
        self._outbound.put(msg)

    def is_running(self) -> bool:
        """Check if the bot service is running."""
        return self._running

    def get_metrics(self) -> Dict[str, int]:
        """Get bot metrics."""
        return self._metrics.copy()


# Backward compatibility - create alias to original class name
DiscordBotService = EnhancedDiscordBotService
