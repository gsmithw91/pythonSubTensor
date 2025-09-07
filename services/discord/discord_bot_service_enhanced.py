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

from logs.logger import setup_logger
from .discord_bot_config import DiscordBotConfig
from .discord_thread_manager import ThreadSessionManager, ThreadManager
from .discord_chat_handler import ChatHandler, MessageValidator
from .discord_slash_handlers import (
    GeneralHandler, PortfolioHandler, AlertsHandler, StakeHandler, 
    FileHandler, ServiceHandler, BackfillHandler, ReturnsHandler,
    DatabaseHandler, MonitoringHandler
)

logger = setup_logger("discord_bot_enhanced", "logs/discord_bot.log")


class EnhancedDiscordBotService:
    """Enhanced Discord bot service with modular architecture."""
    
    def __init__(self, token: str = None, orchestrator=None) -> None:
        # Load configuration
        if token:
            # Create minimal config if token provided directly
            self.config = DiscordBotConfig(token=token)
        else:
            # Load from environment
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
        
        self._bot = bot

    def _register_slash_commands(self, bot):
        """Register all slash commands with their handlers."""
        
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
                        embed, view = self._make_card(title, desc, color, fields, buttons)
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
                        desc = p.get("description") or ""
                        color = 0x16a34a if "Momentum" in title else 0xef4444
                        fields = []
                        n = p.get("netuid")
                        if n is not None:
                            fields.append({"name": "Subnet", "value": str(n), "inline": True})
                        if p.get("price") is not None:
                            fields.append({"name": "Price", "value": f"{float(p['price']):.6f} TAO/α", "inline": True})
                        if p.get("change_pct") is not None:
                            fields.append({"name": "Δ%", "value": f"{float(p['change_pct']):+.2f}%", "inline": True})
                        buttons = []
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
        @bot.tree.command(name="quick_buy", description="Stake add (buy alpha) on a subnet (admin only)")
        async def quick_buy_slash(interaction: discord.Interaction, netuid: int, tao_amount: float = 0.25):
            await self.stake_handler.quick_buy_command(interaction, netuid, tao_amount)

        @bot.tree.command(name="quick_sell", description="Unstake (sell alpha) from a subnet (admin only)")
        async def quick_sell_slash(interaction: discord.Interaction, netuid: int, alpha_amount: float = 1.0):
            await self.stake_handler.quick_sell_command(interaction, netuid, alpha_amount)
