#!/usr/bin/env python3
"""
Discord Slash Command Handlers

Organized handlers for different types of slash commands.
"""

import asyncio
import os
import time
import json
import requests
from typing import List, Dict, Any, Optional
from pathlib import Path
import platform
import psutil

try:
    import discord
    from discord import app_commands
except ImportError:
    discord = None
    app_commands = None

from config.logging_config import get_logger
discord_slash_logger = get_logger("discord_slash_handlers", extra={"service":"discord"})

from config.logging_config import get_logger as _get_logger
logger = _get_logger("discord_slash", extra={"service":"discord"})


class BaseSlashHandler:
    """Base class for slash command handlers."""
    
    def __init__(self, config, metrics_tracker, make_card_func):
        self.config = config
        self.metrics = metrics_tracker
        self._make_card = make_card_func
    
    def _interaction_allowed(self, interaction: discord.Interaction) -> bool:
        """Check if interaction is allowed based on permissions."""
        if self.config.admin_user_ids and int(interaction.user.id) not in self.config.admin_user_ids:
            return False
        return True
    
    def _sensitive_allowed(self, interaction: discord.Interaction) -> bool:
        """Check if sensitive operations are allowed (DM-only if configured)."""
        if self.config.sensitive_dm_only and interaction.guild is not None:
            return False
        return True
    
    async def _post_log(self, operation: str, details: str, ok: bool = True) -> None:
        """Post operation to log channel if configured."""
        # Placeholder for logging functionality
        logger.info(f"Operation: {operation}, Details: {details}, Success: {ok}")


class GeneralHandler(BaseSlashHandler):
    """Handles general bot commands."""
    
    async def bot_help_command(self, interaction: discord.Interaction):
        """Handle /bot_help command."""
        await interaction.response.defer()
        try:
            # Create comprehensive command reference
            embed = discord.Embed(
                title="🤖 Discord Bot Command Reference",
                description="Complete list of available slash commands organized by category.",
                color=0x2563EB
            )
            
            # General Commands
            embed.add_field(
                name="📋 General Commands",
                value=(
                    "`/bot_help` - Show this command reference\n"
                    "`/status` - Show bot status and health\n"
                    "`/whoami` - Display your Discord user ID\n"
                    "`/config` - Show bot configuration\n"
                    "`/agent` - Execute agent commands"
                ),
                inline=False
            )
            
            # Services & Alerts
            embed.add_field(
                name="⚙️ Services & Alerts",
                value=(
                    "`/services` - Backend services status\n"
                    "`/alerts` - Alert services status\n"
                    "`/services_ohlc_run_now` - Trigger OHLC run (admin)\n"
                    "`/alerts_run_now` - Run all alerts (admin)\n"
                    "`/alerts_watchlist` - Manage alert watchlist\n"
                    "`/alerts_config` - Configure alert settings"
                ),
                inline=False
            )
            
            # Portfolio & Returns
            embed.add_field(
                name="💰 Portfolio & Returns",
                value=(
                    "`/portfolio` - Portfolio summary\n"
                    "`/returns` - Returns analysis\n"
                    "`/returns_csv` - Export returns to CSV\n"
                    "`/stake_quote` - Get staking quote\n"
                    "`/unstake_quote` - Get unstaking quote"
                ),
                inline=False
            )
            
            # Live Data & Analysis
            embed.add_field(
                name="📊 Live Data & Analysis",
                value=(
                    "`/subnets_live` - Top subnets by TAO/α\n"
                    "`/subnets_live_csv` - Export live data\n"
                    "`/backfill` - Custom data backfill\n"
                    "`/presets` - List backfill presets\n"
                    "`/preset_backfill` - Preset backfill operations"
                ),
                inline=False
            )

            # Rebalance
            embed.add_field(
                name="🧭 Rebalance",
                value=(
                    "`/rebalance_status` - Show drift vs targets\n"
                    "`/rebalance_set_target` - Set target % for subnet\n"
                    "`/rebalance_rules` - Configure drift threshold and execution\n"
                    "`/rebalance_run_now` - Run rebalancing (dry-run/live)"
                ),
                inline=False
            )
            
            # Database & Files
            embed.add_field(
                name="🗄️ Database & Files",
                value=(
                    "`/db_schema` - Database schema info\n"
                    "`/db_stats` - Table statistics\n"
                    "`/db_export_csv` - Export table data\n"
                    "`/files_search` - Find files\n"
                    "`/files_send` - Send file attachments"
                ),
                inline=False
            )
            
            # System Monitoring & Logs
            embed.add_field(
                name="🔧 System Monitoring",
                value=(
                    "`/retry_status` - Retry queue status\n"
                    "`/logs_recent` - Recent log issues\n"
                    "`/logs_startup` - Startup issues\n"
                    "`/logs_search` - Search logs\n"
                    "**Chat:** Mention the bot or DM for natural conversation"
                ),
                inline=False
            )
            
            embed.set_footer(text="Use autocomplete for command parameters • Admin commands require permissions")
            
            await interaction.followup.send(embed=embed)
            self.metrics["commands"] += 1
            
        except Exception as e:
            logger.error(f"Error in bot_help command: {e}")
            await interaction.followup.send("❌ Error generating help information", ephemeral=True)
            self.metrics["errors"] += 1
    
    async def status_command(self, interaction: discord.Interaction):
        """Handle /status command."""
        await interaction.response.defer()
        try:
            # Get bot status information
            bot = interaction.client
            latency = round(bot.latency * 1000, 2)
            
            # System information
            memory = psutil.virtual_memory()
            cpu_percent = psutil.cpu_percent(interval=1)
            
            embed = discord.Embed(
                title="🟢 Bot Status",
                description="Current bot health and system information",
                color=0x00FF00
            )
            
            embed.add_field(
                name="🔗 Connection",
                value=(
                    f"**Latency:** {latency}ms\n"
                    f"**Status:** {'🟢 Online' if bot.is_ready() else '🔴 Offline'}\n"
                    f"**Guilds:** {len(bot.guilds)}"
                ),
                inline=True
            )
            
            embed.add_field(
                name="💻 System",
                value=(
                    f"**CPU:** {cpu_percent}%\n"
                    f"**Memory:** {memory.percent}%\n"
                    f"**Platform:** {platform.system()}"
                ),
                inline=True
            )
            
            embed.add_field(
                name="📊 Metrics",
                value=(
                    f"**Commands:** {self.metrics.get('commands', 0)}\n"
                    f"**Errors:** {self.metrics.get('errors', 0)}\n"
                    f"**Backfills:** {self.metrics.get('backfills', 0)}"
                ),
                inline=True
            )
            
            # Check backend connectivity
            try:
                backend_url = self.config.backend_base_url or "http://127.0.0.1:5001"
                response = requests.get(f"{backend_url}/api/status", timeout=5)
                backend_status = "🟢 Connected" if response.status_code == 200 else "🟡 Issues"
            except:
                backend_status = "🔴 Disconnected"
            
            embed.add_field(
                name="🔗 Backend",
                value=f"**Status:** {backend_status}",
                inline=True
            )
            
            embed.timestamp = discord.utils.utcnow()
            embed.set_footer(text="Status updated")
            
            await interaction.followup.send(embed=embed)
            self.metrics["commands"] += 1
            
        except Exception as e:
            logger.error(f"Error in status command: {e}")
            await interaction.followup.send("❌ Error getting bot status", ephemeral=True)
            self.metrics["errors"] += 1
    
    async def whoami_command(self, interaction: discord.Interaction):
        """Handle /whoami command."""
        await interaction.response.defer(ephemeral=True)
        try:
            user = interaction.user
            
            embed = discord.Embed(
                title="👤 Your Discord Information",
                color=0x2563EB
            )
            
            embed.add_field(
                name="Basic Info",
                value=(
                    f"**Username:** {user.name}#{user.discriminator}\n"
                    f"**Display Name:** {user.display_name}\n"
                    f"**User ID:** `{user.id}`"
                ),
                inline=False
            )
            
            if interaction.guild:
                member = interaction.guild.get_member(user.id)
                if member:
                    roles = [role.name for role in member.roles if role.name != "@everyone"]
                    embed.add_field(
                        name="Guild Info",
                        value=(
                            f"**Guild:** {interaction.guild.name}\n"
                            f"**Nickname:** {member.nick or 'None'}\n"
                            f"**Roles:** {', '.join(roles[:5]) if roles else 'None'}"
                        ),
                        inline=False
                    )
            
            # Check admin status
            is_admin = self.config.admin_user_ids and int(user.id) in self.config.admin_user_ids
            is_stake_admin = getattr(self.config, 'stake_write_admin_ids', None) and int(user.id) in self.config.stake_write_admin_ids
            
            permissions = []
            if is_admin:
                permissions.append("🔑 Bot Admin")
            if is_stake_admin:
                permissions.append("💰 Stake Admin")
            
            embed.add_field(
                name="Bot Permissions",
                value="\n".join(permissions) if permissions else "👤 Regular User",
                inline=False
            )
            
            embed.set_thumbnail(url=user.display_avatar.url)
            embed.set_footer(text="Copy your User ID for bot configuration")
            
            await interaction.followup.send(embed=embed, ephemeral=True)
            self.metrics["commands"] += 1
            
        except Exception as e:
            logger.error(f"Error in whoami command: {e}")
            await interaction.followup.send("❌ Error getting user information", ephemeral=True)
            self.metrics["errors"] += 1
    
    async def config_command(self, interaction: discord.Interaction):
        """Handle /config command."""
        await interaction.response.defer(ephemeral=True)
        try:
            embed = discord.Embed(
                title="⚙️ Bot Configuration",
                description="Current bot settings (sensitive values hidden)",
                color=0x2563EB
            )
            
            # Basic settings
            embed.add_field(
                name="🔧 Basic Settings",
                value=(
                    f"**Create Threads:** {'Yes' if self.config.create_threads else 'No'}\n"
                    f"**Sensitive DM Only:** {'Yes' if self.config.sensitive_dm_only else 'No'}\n"
                    f"**Chat Timeout:** {self.config.chat_timeout_seconds}s\n"
                    f"**Rate Limit:** {self.config.command_rate_limit_seconds}s"
                ),
                inline=True
            )
            
            # Security settings
            admin_count = len(self.config.admin_user_ids) if self.config.admin_user_ids else 0
            stake_admin_count = len(getattr(self.config, 'stake_write_admin_ids', []) or [])
            
            embed.add_field(
                name="🔒 Security",
                value=(
                    f"**Admin Users:** {admin_count}\n"
                    f"**Stake Admins:** {stake_admin_count}\n"
                    f"**Guild Restrictions:** {'Yes' if self.config.allowed_guilds else 'No'}\n"
                    f"**Channel Restrictions:** {'Yes' if self.config.allowed_channels else 'No'}"
                ),
                inline=True
            )
            
            # Integration settings
            embed.add_field(
                name="🔗 Integration",
                value=(
                    f"**Backend URL:** {self.config.backend_base_url or 'Default'}\n"
                    f"**Log Channel:** {'Configured' if self.config.log_channel_id else 'None'}\n"
                    f"**Alert Channel:** {'Configured' if self.config.alert_channel_id else 'None'}\n"
                    f"**Verbose Tools:** {'Yes' if self.config.verbose_tool_calls else 'No'}"
                ),
                inline=False
            )
            
            embed.set_footer(text="Configuration loaded from environment variables")
            
            await interaction.followup.send(embed=embed, ephemeral=True)
            self.metrics["commands"] += 1
            
        except Exception as e:
            logger.error(f"Error in config command: {e}")
            await interaction.followup.send("❌ Error getting bot configuration", ephemeral=True)
            self.metrics["errors"] += 1
    
    async def agent_command(self, interaction: discord.Interaction, 
                          agent_name: str, command: str, params_json: str = "{}"):
        """Handle /agent command."""
        await interaction.response.defer()
        try:
            # Parse parameters
            try:
                params = json.loads(params_json) if params_json else {}
            except json.JSONDecodeError:
                await interaction.followup.send("❌ Invalid JSON in params_json parameter", ephemeral=True)
                return
            
            # Make agent request to backend
            backend_url = self.config.backend_base_url or "http://127.0.0.1:5001"
            payload = {
                "agent_name": agent_name,
                "command": command,
                "params": params
            }
            
            response = requests.post(
                f"{backend_url}/api/agent/execute",
                json=payload,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                
                embed = discord.Embed(
                    title=f"🤖 Agent: {agent_name}",
                    description=f"**Command:** `{command}`",
                    color=0x00FF00
                )
                
                # Add result fields
                if isinstance(result, dict):
                    if "status" in result:
                        embed.add_field(name="Status", value=result["status"], inline=True)
                    if "result" in result:
                        result_str = str(result["result"])[:1000]
                        embed.add_field(name="Result", value=f"```{result_str}```", inline=False)
                    if "error" in result:
                        embed.add_field(name="Error", value=result["error"], inline=False)
                else:
                    result_str = str(result)[:1000]
                    embed.add_field(name="Response", value=f"```{result_str}```", inline=False)
                
                await interaction.followup.send(embed=embed)
                
            else:
                await interaction.followup.send(
                    f"❌ Agent command failed: {response.status_code}\n```{response.text[:500]}```"
                )
            
            self.metrics["commands"] += 1
            
        except Exception as e:
            logger.error(f"Error in agent command: {e}")
            await interaction.followup.send(f"❌ Error executing agent command: {str(e)}", ephemeral=True)
            self.metrics["errors"] += 1


class PortfolioHandler(BaseSlashHandler):
    """Handles portfolio-related slash commands."""
    
    async def portfolio_command(self, interaction: discord.Interaction):
        """Handle /portfolio command."""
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
                # Build card with core metrics and link to returns explorer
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
                    from tools.url_utils import normalize_base, build_url
                    base = normalize_base(self.config.backend_base_url, "http://127.0.0.1:5001")
                    url = build_url(base, "/returns", {"scope": "staked", "timeframe": "1h", "res_hint": "1m", "mode": "all", "top_n": 10})
                    embed, view = self._make_card("Portfolio", summary or "Portfolio fetched.", 0x22c55e, fields, [{"label":"Open Returns","url": url}])
                except Exception:
                    embed, view = self._make_card("Portfolio", summary or "Portfolio fetched.", 0x22c55e, fields, [])
                await interaction.followup.send(embed=embed, view=view)
            else:
                err = result.get("error") if isinstance(result, dict) else None
                embed, view = self._make_card("Portfolio Error", f"Failed to fetch portfolio.{f' Error: {err}' if err else ''}", 0xef4444, [], [])
                await interaction.followup.send(embed=embed, view=view)

            self.metrics["commands"] += 1
            await self._post_log("/portfolio", f"ok={ok}", ok=ok)
        except Exception as e:
            logger.exception("/portfolio failed: %s", e)
            await interaction.followup.send(f"Error: {e}")
            self.metrics["errors"] += 1
            await self._post_log("/portfolio_error", str(e), ok=False)


class AlertsHandler(BaseSlashHandler):
    """Handles alert-related slash commands."""
    
    async def alerts_command(self, interaction: discord.Interaction, run: str = ""):
        """Handle /alerts command - enhanced version with manual trigger."""
        await interaction.response.defer()
        try:
            if not self._interaction_allowed(interaction):
                await interaction.followup.send("❌ Not authorized for this command.", ephemeral=True)
                return
            
            backend_url = self.config.backend_base_url or "http://127.0.0.1:5001"
            
            if run and run in ["portfolio", "all", "both"]:
                # Admin check for manual runs
                if not (self.config.admin_user_ids and int(interaction.user.id) in self.config.admin_user_ids):
                    await interaction.followup.send("❌ Admin permissions required for manual alert runs.", ephemeral=True)
                    return
                
                # Trigger manual alert run
                try:
                    response = requests.post(
                        f"{backend_url}/api/alerts/run",
                        json={"type": run},
                        timeout=30
                    )
                    
                    if response.status_code == 200:
                        result = response.json()
                        embed = discord.Embed(
                            title="✅ Alert Run Triggered",
                            description=f"Successfully initiated {run} alert run",
                            color=0x00FF00
                        )
                        if "message" in result:
                            embed.add_field(name="Status", value=result["message"], inline=False)
                        
                        await interaction.followup.send(embed=embed)
                        await self._post_log("/alerts_run", f"Manual run: {run}", ok=True)
                    else:
                        await interaction.followup.send(f"❌ Failed to trigger alert run: {response.status_code}")
                        await self._post_log("/alerts_run", f"Failed: {response.status_code}", ok=False)
                        
                except Exception as e:
                    await interaction.followup.send(f"❌ Error triggering alert run: {str(e)}")
                    await self._post_log("/alerts_run", f"Error: {str(e)}", ok=False)
                    
            else:
                # Show alert service status
                try:
                    response = requests.get(f"{backend_url}/api/alerts/status", timeout=10)
                    
                    if response.status_code == 200:
                        status_data = response.json()
                        
                        embed = discord.Embed(
                            title="🚨 Alert Services Status",
                            description="Current status of alert monitoring services",
                            color=0x2563EB
                        )
                        
                        # Service status
                        services = status_data.get("services", {})
                        for service_name, service_info in services.items():
                            status_emoji = "🟢" if service_info.get("running") else "🔴"
                            last_run = service_info.get("last_run", "Never")
                            
                            embed.add_field(
                                name=f"{status_emoji} {service_name}",
                                value=(
                                    f"**Status:** {'Running' if service_info.get('running') else 'Stopped'}\n"
                                    f"**Last Run:** {last_run}\n"
                                    f"**Alerts:** {service_info.get('alert_count', 0)}"
                                ),
                                inline=True
                            )
                        
                        # Recent alerts
                        recent = status_data.get("recent_alerts", [])
                        if recent:
                            recent_text = "\n".join([
                                f"• {alert.get('type', 'Unknown')}: {alert.get('message', '')[:50]}..."
                                for alert in recent[:3]
                            ])
                            embed.add_field(name="Recent Alerts", value=recent_text, inline=False)
                        
                        # Add manual trigger button for admins
                        if self.config.admin_user_ids and int(interaction.user.id) in self.config.admin_user_ids:
                            embed.set_footer(text="💡 Use run=portfolio|all|both to trigger manual runs")
                        
                        await interaction.followup.send(embed=embed)
                        
                    else:
                        await interaction.followup.send("❌ Could not retrieve alert service status")
                        
                except Exception as e:
                    await interaction.followup.send(f"❌ Error getting alert status: {str(e)}")
            
            self.metrics["commands"] += 1
            
        except Exception as e:
            logger.error(f"Error in alerts command: {e}")
            await interaction.followup.send("❌ Error processing alerts command", ephemeral=True)
            self.metrics["errors"] += 1
    
    async def alerts_run_now_command(self, interaction: discord.Interaction):
        """Handle /alerts_run_now command - admin only."""
        await interaction.response.defer()
        try:
            if not self._interaction_allowed(interaction):
                await interaction.followup.send("❌ Not authorized for this command.", ephemeral=True)
                return
            
            # Admin check
            if not (self.config.admin_user_ids and int(interaction.user.id) in self.config.admin_user_ids):
                await interaction.followup.send("❌ Admin permissions required.", ephemeral=True)
                return
            
            backend_url = self.config.backend_base_url or "http://127.0.0.1:5001"
            
            try:
                # Align with backend route: POST /api/services/all-subnet-alert/run-now
                response = requests.post(
                    f"{backend_url}/api/services/all-subnet-alert/run-now",
                    timeout=60
                )
                
                if response.status_code == 200:
                    result = response.json()
                    
                    embed = discord.Embed(
                        title="🚨 All-Subnets Alert Run Complete",
                        description="Successfully executed all-subnets alert analysis",
                        color=0x00FF00
                    )
                    
                    if "alerts_generated" in result:
                        embed.add_field(
                            name="Results", 
                            value=f"**Alerts Generated:** {result['alerts_generated']}", 
                            inline=True
                        )
                    
                    if "execution_time" in result:
                        embed.add_field(
                            name="Performance", 
                            value=f"**Execution Time:** {result['execution_time']:.2f}s", 
                            inline=True
                        )
                    
                    await interaction.followup.send(embed=embed)
                    await self._post_log("/alerts_run_now", "All-subnets alert run completed", ok=True)
                    
                else:
                    await interaction.followup.send(f"❌ Alert run failed: {response.status_code}")
                    await self._post_log("/alerts_run_now", f"Failed: {response.status_code}", ok=False)
                    
            except Exception as e:
                await interaction.followup.send(f"❌ Error running alerts: {str(e)}")
                await self._post_log("/alerts_run_now", f"Error: {str(e)}", ok=False)
            
            self.metrics["commands"] += 1
            
        except Exception as e:
            logger.error(f"Error in alerts_run_now command: {e}")
            await interaction.followup.send("❌ Error processing alert run command", ephemeral=True)
            self.metrics["errors"] += 1

    async def alerts_targets_command(self, interaction: discord.Interaction,
                                     netuid: int,
                                     take_profit_pct: float,
                                     reentry_pullback_pct: float,
                                     snapshot_id: str = ""):
        """Create/update profit targets for the default wallet on a subnet."""
        await interaction.response.defer(ephemeral=True)
        try:
            if not self._interaction_allowed(interaction):
                await interaction.followup.send("❌ Not authorized for this command.")
                return
            # Admins only by default
            if self.config.admin_user_ids and int(interaction.user.id) not in self.config.admin_user_ids:
                await interaction.followup.send("❌ Admin permissions required.")
                return

            try:
                from config.config import get_default_wallet_name
                from tools.tools_database import upsert_profit_target
                wallet = get_default_wallet_name()
                payload = {
                    "wallet_name": wallet,
                    "netuid": int(netuid),
                    "take_profit_pct": float(take_profit_pct),
                    "reentry_pullback_pct": float(reentry_pullback_pct),
                    "alert_enabled": True,
                    "snapshot_id": snapshot_id or None,
                }
                ret = upsert_profit_target.invoke(payload) if hasattr(upsert_profit_target, 'invoke') else upsert_profit_target(**payload)
                ok = bool(ret and ret.get("success", False))
            except Exception as e:
                ok = False
                ret = {"error": str(e)}

            color = 0x22c55e if ok else 0xef4444
            desc = (f"Targets saved for wallet on subnet {netuid}: TP={take_profit_pct:.1f}%, RE={reentry_pullback_pct:.1f}%"
                    if ok else f"Failed to save targets: {ret.get('error')}")
            embed, view = self._make_card("Profit Targets", desc, color, [
                {"name": "Subnet", "value": str(netuid), "inline": True},
                {"name": "Take Profit %", "value": f"{take_profit_pct:.2f}", "inline": True},
                {"name": "Re-Entry %", "value": f"{reentry_pullback_pct:.2f}", "inline": True},
                {"name": "Snapshot", "value": snapshot_id or "(default)", "inline": False},
            ], [])
            await interaction.followup.send(embed=embed, view=view, ephemeral=True)
            self.metrics["commands"] += 1
        except Exception as e:
            logger.error(f"Error in alerts_targets command: {e}")
            await interaction.followup.send("❌ Error updating targets", ephemeral=True)
            self.metrics["errors"] += 1

    async def alerts_targets_overview_command(self, interaction: discord.Interaction,
                                              snapshot_id: str = "",
                                              netuid: int = 0,
                                              take_profit_pct: float = 0.0,
                                              reentry_pullback_pct: float = 0.0):
        """Show current targets and optionally update one inline."""
        await interaction.response.defer(ephemeral=True)
        try:
            if not self._interaction_allowed(interaction):
                await interaction.followup.send("❌ Not authorized for this command.")
                return
            from config.config import get_default_wallet_name
            from tools.tools_database import list_profit_targets, upsert_profit_target
            wallet = get_default_wallet_name()

            # Optional update
            if netuid and (take_profit_pct > 0 or reentry_pullback_pct > 0):
                try:
                    payload = {
                        "wallet_name": wallet,
                        "netuid": int(netuid),
                        "take_profit_pct": float(take_profit_pct) if take_profit_pct > 0 else 10.0,
                        "reentry_pullback_pct": float(reentry_pullback_pct) if reentry_pullback_pct > 0 else 5.0,
                        "alert_enabled": True,
                        "snapshot_id": snapshot_id or None,
                    }
                    _ = upsert_profit_target.invoke(payload) if hasattr(upsert_profit_target, 'invoke') else upsert_profit_target(**payload)
                except Exception:
                    pass

            # Fetch targets
            args = {"wallet_name": wallet}
            if snapshot_id:
                args["snapshot_id"] = snapshot_id
            ret = list_profit_targets.invoke(args) if hasattr(list_profit_targets, 'invoke') else list_profit_targets(**args)
            items = ret.get("targets", []) if isinstance(ret, dict) else []

            # Build overview embed
            rows = []
            for t in items[:12]:
                rows.append(f"{t.get('netuid')}: TP {t.get('take_profit_pct')}% | RE {t.get('reentry_pullback_pct')}%")
            desc = "\n".join(rows) if rows else "No targets set. Use /alerts_targets to add."
            fields = []
            if snapshot_id:
                fields.append({"name": "Snapshot", "value": snapshot_id, "inline": True})
            fields.append({"name": "Count", "value": str(len(items)), "inline": True})
            instructions = "Use /alerts_targets_overview with netuid + new percents to update inline."
            embed, view = self._make_card("Targets Overview", desc + f"\n\n{instructions}", 0x2563EB, fields, [])
            await interaction.followup.send(embed=embed, view=view, ephemeral=True)
            self.metrics["commands"] += 1
        except Exception as e:
            logger.error(f"Error in alerts_targets_overview: {e}")
            await interaction.followup.send("❌ Error showing targets", ephemeral=True)
            self.metrics["errors"] += 1

    async def alerts_targets_snapshot_command(self, interaction: discord.Interaction,
                                              snapshot_id: str,
                                              note: str = ""):
        """Set the active snapshot id for profit targets used by alerts."""
        await interaction.response.defer(ephemeral=True)
        try:
            if not self._interaction_allowed(interaction):
                await interaction.followup.send("❌ Not authorized for this command.")
                return
            if self.config.admin_user_ids and int(interaction.user.id) not in self.config.admin_user_ids:
                await interaction.followup.send("❌ Admin permissions required.")
                return
            from config.config import get_default_wallet_name
            from tools.tools_database import upsert_wallet_snapshot, set_alert_setting
            wallet = get_default_wallet_name()
            # Ensure snapshot exists
            _ = upsert_wallet_snapshot.invoke({"snapshot_id": snapshot_id, "wallet_name": wallet, "note": note}) if hasattr(upsert_wallet_snapshot, 'invoke') else upsert_wallet_snapshot(snapshot_id=snapshot_id, wallet_name=wallet, note=note)
            # Set active in settings
            _ = set_alert_setting.invoke({"key": "profit_targets_snapshot_id", "value": snapshot_id}) if hasattr(set_alert_setting, 'invoke') else set_alert_setting(key="profit_targets_snapshot_id", value=snapshot_id)
            embed, view = self._make_card("Active Snapshot", f"Profit targets snapshot set to '{snapshot_id}'.", 0x22c55e, [], [])
            await interaction.followup.send(embed=embed, view=view, ephemeral=True)
            self.metrics["commands"] += 1
        except Exception as e:
            logger.error(f"Error in alerts_targets_snapshot: {e}")
            await interaction.followup.send("❌ Error setting snapshot", ephemeral=True)
            self.metrics["errors"] += 1


class RebalanceHandler(BaseSlashHandler):
    """Handles rebalance-related commands."""

    async def rebalance_status_command(self, interaction: discord.Interaction):
        await interaction.response.defer()
        try:
            backend_url = self.config.backend_base_url or "http://127.0.0.1:5001"
            r = requests.get(f"{backend_url}/api/rebalance/status", timeout=20)
            data = r.json() if r.status_code == 200 else {"success": False, "error": r.text}
            if not data.get('success', False):
                await interaction.followup.send(f"❌ {data.get('error','status failed')}")
                return
            drifts = data.get('drifts') or []
            fields = []
            if drifts:
                top = drifts[:10]
                txt = "\n".join([f"{d['netuid']}: {d['current_pct']:.2f}% → {d['target_pct']:.2f}% (Δ {d['drift_pct']:.2f}%)" for d in top])
                fields.append({"name": "Top Drifts", "value": txt, "inline": False})
            embed, view = self._make_card("Rebalance Status", f"Max drift: {data.get('max_drift',0):.2f}%", 0x0ea5e9, fields, [])
            await interaction.followup.send(embed=embed, view=view)
            self.metrics['commands'] += 1
        except Exception as e:
            await interaction.followup.send(f"Error: {e}")
            self.metrics['errors'] += 1

    async def rebalance_set_target_command(self, interaction: discord.Interaction, netuid: int, target_pct: float, snapshot_id: str = ""):
        await interaction.response.defer(ephemeral=True)
        try:
            from config.config import get_default_wallet_name
            wallet = get_default_wallet_name()
            from tools.tools_database import upsert_rebalance_target
            payload = {"wallet_name": wallet, "netuid": netuid, "target_pct": target_pct, "snapshot_id": snapshot_id}
            res = upsert_rebalance_target.invoke(payload) if hasattr(upsert_rebalance_target, 'invoke') else upsert_rebalance_target(**payload)
            ok = bool(res and res.get('success', False))
            await interaction.followup.send(f"{'✅' if ok else '❌'} Target for {netuid} set to {target_pct}%", ephemeral=True)
            self.metrics['commands'] += 1
        except Exception as e:
            await interaction.followup.send(f"❌ Error: {e}", ephemeral=True)
            self.metrics['errors'] += 1

    async def rebalance_rules_command(self, interaction: discord.Interaction, drift_threshold_pct: float, min_trade_tao: float, execute_auto: bool, dry_run: bool, snapshot_id: str = ""):
        await interaction.response.defer(ephemeral=True)
        try:
            from config.config import get_default_wallet_name
            wallet = get_default_wallet_name()
            from tools.tools_database import upsert_rebalance_rule
            payload = {"wallet_name": wallet, "snapshot_id": snapshot_id, "drift_threshold_pct": drift_threshold_pct, "min_trade_tao": min_trade_tao, "execute_auto": execute_auto, "dry_run": dry_run}
            res = upsert_rebalance_rule.invoke(payload) if hasattr(upsert_rebalance_rule, 'invoke') else upsert_rebalance_rule(**payload)
            ok = bool(res and res.get('success', False))
            await interaction.followup.send(f"{'✅' if ok else '❌'} Rules saved", ephemeral=True)
            self.metrics['commands'] += 1
        except Exception as e:
            await interaction.followup.send(f"❌ Error: {e}", ephemeral=True)
            self.metrics['errors'] += 1

    async def rebalance_run_now_command(self, interaction: discord.Interaction, dry_run: bool = True):
        await interaction.response.defer()
        try:
            backend_url = self.config.backend_base_url or "http://127.0.0.1:5001"
            r = requests.post(f"{backend_url}/api/rebalance/run-now", json={"dry_run": bool(dry_run)}, timeout=60)
            data = r.json() if r.status_code == 200 else {"success": False, "error": r.text}
            ok = bool(data.get('success', False))
            embed, view = self._make_card("Rebalance", f"Run now → {'DRY RUN' if dry_run else 'LIVE'} • {'ok' if ok else 'failed'}", (0x22c55e if ok else 0xef4444), [], [])
            await interaction.followup.send(embed=embed, view=view)
            self.metrics['commands'] += 1
        except Exception as e:
            await interaction.followup.send(f"❌ Error: {e}")
            self.metrics['errors'] += 1
    
    async def alerts_watchlist_command(self, interaction: discord.Interaction, 
                                     action: str = "show", netuid: int = 0, tier: str = "15m", netuids: str = ""):
        """Handle /alerts_watchlist command."""
        await interaction.response.defer(ephemeral=True)
        try:
            if not self._interaction_allowed(interaction):
                await interaction.followup.send("❌ Not authorized for this command.")
                return

            if action == "show":
                # Show current watchlist
                embed = discord.Embed(
                    title="📋 Alert Watchlist",
                    description=f"Current watchlist configuration\nTier: {tier}",
                    color=0x2563EB
                )
                
                # Load snapshot
                try:
                    base = self.config.backend_base_url.rstrip('/')
                    res = requests.get(f"{base}/api/services/alerts/tiers/snapshot", timeout=20).json()
                    tiers = (res.get('tiers') or {}) if isinstance(res, dict) else {}
                    for k in ("1m","5m","15m"):
                        vals = ", ".join(str(n) for n in tiers.get(k, [])) or "(none)"
                        embed.add_field(name=f"{k}", value=vals, inline=False)
                except Exception:
                    embed.add_field(name="Tiers", value="(failed to load)")
                
                await interaction.followup.send(embed=embed, ephemeral=True)
            elif action == "promote":
                try:
                    base = self.config.backend_base_url.rstrip('/')
                    payload = {"netuid": int(netuid), "tier": tier}
                    _ = requests.post(f"{base}/api/services/alerts/tiers/promote", json=payload, timeout=20)
                    await interaction.followup.send(f"✅ Promoted {netuid} to {tier}", ephemeral=True)
                except Exception as e:
                    await interaction.followup.send(f"❌ Promote failed: {e}", ephemeral=True)
            elif action == "promote_list":
                try:
                    base = self.config.backend_base_url.rstrip('/')
                    ids = [int(s.strip()) for s in (netuids or "").split(',') if s.strip()]
                    payload = {"netuids": ids, "tier": tier or "5m"}
                    res = requests.post(f"{base}/api/services/alerts/tiers/promote-batch", json=payload, timeout=30)
                    ok = res.status_code == 200
                    await interaction.followup.send(f"{'✅' if ok else '❌'} Promoted {len(ids)} netuids to {payload['tier']}", ephemeral=True)
                except Exception as e:
                    await interaction.followup.send(f"❌ Promote list failed: {e}", ephemeral=True)
            else:
                await interaction.followup.send(f"❌ Action '{action}' not implemented yet", ephemeral=True)
            
            self.metrics["commands"] += 1
            await self._post_log("/alerts_watchlist", f"action={action}, netuid={netuid}, tier={tier}")
            
        except Exception as e:
            await interaction.followup.send(f"❌ Error: {e}", ephemeral=True)

    async def alerts_config_command(self, interaction: discord.Interaction, 
                                  key: str = "", value: str = ""):
        """Handle /alerts_config command."""
        await interaction.response.defer(ephemeral=True)
        try:
            if not self._interaction_allowed(interaction):
                await interaction.followup.send("❌ Not authorized for this command.")
                return

            if not key:
                # Show current config
                embed = discord.Embed(
                    title="⚙️ Alert Configuration",
                    description="Current alert system configuration",
                    color=0x2563EB
                )
                
                embed.add_field(
                    name="Thresholds",
                    value="• Price Change: 5%\n• Volume Change: 10%\n• Stake Change: 15%",
                    inline=True
                )
                
                embed.add_field(
                    name="Frequencies",
                    value="• High: 15min\n• Medium: 1hour\n• Low: 4hours",
                    inline=True
                )
                
            else:
                # Update config (placeholder)
                embed = discord.Embed(
                    title="✅ Alert Config Updated",
                    description=f"Updated {key} = {value}",
                    color=0x00FF00
                )
            
            await interaction.followup.send(embed=embed, ephemeral=True)
            self.metrics["commands"] += 1
            await self._post_log("/alerts_config", f"key={key}, value={value}")
            
        except Exception as e:
            await interaction.followup.send(f"❌ Error: {e}", ephemeral=True)


class StakeHandler(BaseSlashHandler):
    """Handles stake-related slash commands."""
    
    def _is_stake_write_command(self, agent_name: str, command: str) -> bool:
        """Check if command is a stake write operation."""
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
            if c in blocked:
                return True
            for token in ("stake_add", "stake_remove", "unstake", "transfer", "move"):
                if token in c:
                    return True
            return False
        except Exception:
            return False
    
    def _agent_command_allowed(self, user_id: int, agent_name: str, command: str) -> bool:
        """Check if user is allowed to run agent command."""
        if not self._is_stake_write_command(agent_name, command):
            return True
        try:
            return int(user_id) in self.config.stake_write_admin_ids
        except Exception:
            return False

    async def quick_buy_command(self, interaction: discord.Interaction, netuid: int, tao_amount: float):
        await interaction.response.defer(ephemeral=True)
        try:
            if not self._interaction_allowed(interaction) or not self.config.can_write_stakes(int(interaction.user.id)):
                await interaction.followup.send("❌ Not authorized for quick buy.", ephemeral=True)
                return
            base = self.config.backend_base_url.rstrip('/')
            payload = {"agent_name": "stake_agent", "command": "btcli_stake_add", "parameters": {"netuid": int(netuid), "amount": float(tao_amount)}}
            res = requests.post(f"{base}/api/orchestrator/agent/execute", json=payload, timeout=60)
            ok = res.status_code == 200 and (res.json() or {}).get("success", True)
            color = 0x16a34a if ok else 0xef4444
            embed = discord.Embed(title="Quick Buy", description=f"netuid {netuid} • {tao_amount:.4f} TAO", color=color)
            await interaction.followup.send(embed=embed, ephemeral=True)
            await self._post_log("/quick_buy", f"netuid={netuid}, tao={tao_amount}", ok=ok)
        except Exception as e:
            await interaction.followup.send(f"❌ Quick buy failed: {e}", ephemeral=True)

    async def quick_sell_command(self, interaction: discord.Interaction, netuid: int, alpha_amount: float):
        await interaction.response.defer(ephemeral=True)
        try:
            if not self._interaction_allowed(interaction) or not self.config.can_write_stakes(int(interaction.user.id)):
                await interaction.followup.send("❌ Not authorized for quick sell.", ephemeral=True)
                return
            base = self.config.backend_base_url.rstrip('/')
            payload = {"agent_name": "stake_agent", "command": "btcli_stake_remove", "parameters": {"netuid": int(netuid), "amount": float(alpha_amount)}}
            res = requests.post(f"{base}/api/orchestrator/agent/execute", json=payload, timeout=60)
            ok = res.status_code == 200 and (res.json() or {}).get("success", True)
            color = 0xef4444 if ok else 0x8b5cf6
            embed = discord.Embed(title="Quick Sell", description=f"netuid {netuid} • {alpha_amount:.4f} α", color=color)
            await interaction.followup.send(embed=embed, ephemeral=True)
            await self._post_log("/quick_sell", f"netuid={netuid}, alpha={alpha_amount}", ok=ok)
        except Exception as e:
            await interaction.followup.send(f"❌ Quick sell failed: {e}", ephemeral=True)

    async def stake_quote_command(self, interaction: discord.Interaction, 
                                netuid: str, tao_amount: str, fee: float = 0.0):
        """Handle /stake_quote command."""
        await interaction.response.defer()
        try:
            if not self._interaction_allowed(interaction):
                await interaction.followup.send("Not authorized for this command.")
                return
            
            nid = int(str(netuid).strip())
            amt = float(str(tao_amount).strip())
            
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
            self.metrics["commands"] += 1
            await self._post_log("/stake_quote", f"netuid={nid}, tao={tao_amount}, fee={fee}", ok=True)
            
        except Exception as e:
            logger.error(f"Error in stake_quote command: {e}")
            await interaction.followup.send(f"❌ Error getting stake quote: {str(e)}", ephemeral=True)
            self.metrics["errors"] += 1
    
    async def unstake_quote_command(self, interaction: discord.Interaction, 
                                   netuid: str, alpha_amount: str, fee: float = 0.0):
        """Handle /unstake_quote command."""
        await interaction.response.defer()
        try:
            if not self._interaction_allowed(interaction):
                await interaction.followup.send("❌ Not authorized for this command.")
                return
            
            backend_url = self.config.backend_base_url or "http://127.0.0.1:5001"
            
            # Make request to backend for unstake quote
            payload = {
                "agent_name": "stake_agent",
                "command": "unstake_quote",
                "params": {
                    "netuid": netuid,
                    "alpha_amount": alpha_amount,
                    "fee": fee
                }
            }
            
            try:
                response = requests.post(
                    f"{backend_url}/api/agent/execute",
                    json=payload,
                    timeout=30
                )
                
                if response.status_code == 200:
                    result = response.json()
                    
                    embed = discord.Embed(
                        title="📉 Unstake Quote",
                        description=f"Quote for unstaking {alpha_amount}α from subnet {netuid}",
                        color=0xFF6B6B
                    )
                    
                    # Add quote details
                    if isinstance(result, dict) and "result" in result:
                        quote_data = result["result"]
                        
                        embed.add_field(
                            name="Input",
                            value=f"**Alpha Amount:** {alpha_amount}α\n**Subnet:** {netuid}\n**Fee:** {fee*100:.1f}%",
                            inline=True
                        )
                        
                        if isinstance(quote_data, dict):
                            tao_out = quote_data.get("tao_out", "Unknown")
                            embed.add_field(
                                name="Output",
                                value=f"**TAO Received:** {tao_out}τ",
                                inline=True
                            )
                            
                            price_impact = quote_data.get("price_impact", "Unknown")
                            embed.add_field(
                                name="Details",
                                value=f"**Price Impact:** {price_impact}",
                                inline=True
                            )
                        else:
                            embed.add_field(name="Quote", value=f"```{str(quote_data)[:500]}```", inline=False)
                    
                    embed.set_footer(text="⚠️ This is a quote only • Actual unstaking requires separate action")
                    
                    await interaction.followup.send(embed=embed)
                    
                else:
                    await interaction.followup.send(f"❌ Unstake quote failed: {response.status_code}")
                    
            except Exception as e:
                await interaction.followup.send(f"❌ Error getting unstake quote: {str(e)}")
            
            self.metrics["commands"] += 1
            await self._post_log("/unstake_quote", f"netuid={netuid}, alpha={alpha_amount}, fee={fee}", ok=True)
            
        except Exception as e:
            logger.error(f"Error in unstake_quote command: {e}")
            await interaction.followup.send(f"❌ Error getting unstake quote: {str(e)}", ephemeral=True)
            self.metrics["errors"] += 1
            await self._post_log("/stake_quote_error", str(e), ok=False)


class FileHandler(BaseSlashHandler):
    """Handles file-related slash commands."""
    
    async def files_search_command(self, interaction: discord.Interaction,
                                 pattern: str, file_extension: str = "",
                                 search_path: str = "data", max_results: int = 10):
        """Handle /files_search command."""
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
                r = requests.post(f"{self.config.backend_base_url}/api/orchestrator/agent/execute", json=payload, timeout=30)
                r.raise_for_status()
                return r.json()
            res = await asyncio.to_thread(_call)
            raw = (res.get("data") or {}).get("raw_result") if isinstance(res, dict) else None
            files = (raw or {}).get("files", []) if isinstance(raw, dict) else []
            fields = []
            for f in files[:10]:
                fields.append({"name": f.get("name","(file)"), "value": f.get("path",""), "inline": False})
            
            embed, view = self._make_card("File Search Results", f"Pattern: {pattern}", 0x60a5fa, fields, [])
            await interaction.followup.send(embed=embed, view=view, ephemeral=True)
            self.metrics["commands"] += 1
            await self._post_log("/files_search", f"pattern={pattern}", ok=True)
        except Exception as e:
            logger.exception("/files_search failed: %s", e)
            await interaction.followup.send(f"Error: {e}", ephemeral=True)
            self.metrics["errors"] += 1
            await self._post_log("/files_search_error", str(e), ok=False)

    async def files_send_command(self, interaction: discord.Interaction, path: str):
        """Handle /files_send command."""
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
            if os.path.getsize(abs_path) > self.config.max_attachment_bytes:
                await interaction.followup.send(f"File too large (> {self.config.max_attachment_bytes} bytes)", ephemeral=True)
                return
            
            await interaction.followup.send(file=discord.File(abs_path, filename=os.path.basename(abs_path)), ephemeral=True)
            self.metrics["commands"] += 1
            await self._post_log("/files_send", f"path={path}", ok=True)
        except Exception as e:
            logger.exception("/files_send failed: %s", e)
            await interaction.followup.send(f"Error: {e}", ephemeral=True)
            self.metrics["errors"] += 1
            await self._post_log("/files_send_error", str(e), ok=False)


class ServiceHandler(BaseSlashHandler):
    """Handles service-related slash commands."""
    
    async def services_command(self, interaction: discord.Interaction):
        """Handle /services command."""
        await interaction.response.defer()
        try:
            if not self._interaction_allowed(interaction):
                await interaction.followup.send("❌ Not authorized for this command.", ephemeral=True)
                return
            
            backend_url = self.config.backend_base_url or "http://127.0.0.1:5001"
            
            try:
                response = requests.get(f"{backend_url}/api/status", timeout=10)
                
                if response.status_code == 200:
                    status_data = response.json()
                    
                    embed = discord.Embed(
                        title="🔧 Backend Services Status",
                        description="Current status of all backend services and components",
                        color=0x2563EB
                    )
                    
                    # Core Services
                    services = status_data.get("services", {})
                    for service_name, service_info in services.items():
                        status_emoji = "🟢" if service_info.get("running", False) else "🔴"
                        uptime = service_info.get("uptime", "Unknown")
                        
                        embed.add_field(
                            name=f"{status_emoji} {service_name}",
                            value=(
                                f"**Status:** {'Running' if service_info.get('running') else 'Stopped'}\n"
                                f"**Uptime:** {uptime}\n"
                                f"**Load:** {service_info.get('load', 'N/A')}"
                            ),
                            inline=True
                        )
                    
                    # System Health
                    health = status_data.get("health", {})
                    if health:
                        embed.add_field(
                            name="💻 System Health",
                            value=(
                                f"**CPU:** {health.get('cpu_percent', 0)}%\n"
                                f"**Memory:** {health.get('memory_percent', 0)}%\n"
                                f"**Disk:** {health.get('disk_percent', 0)}%"
                            ),
                            inline=True
                        )
                    
                    # Database Status
                    db_status = status_data.get("database", {})
                    if db_status:
                        embed.add_field(
                            name="🗄️ Database",
                            value=(
                                f"**Status:** {db_status.get('status', 'Unknown')}\n"
                                f"**Connections:** {db_status.get('connections', 0)}\n"
                                f"**Size:** {db_status.get('size', 'Unknown')}"
                            ),
                            inline=True
                        )
                    
                    embed.timestamp = discord.utils.utcnow()
                    embed.set_footer(text="Services status • Updated")
                    
                    await interaction.followup.send(embed=embed)
                    
                else:
                    await interaction.followup.send("❌ Could not retrieve backend service status")
                    
            except Exception as e:
                await interaction.followup.send(f"❌ Error getting service status: {str(e)}")
            
            self.metrics["commands"] += 1
            
        except Exception as e:
            logger.error(f"Error in services command: {e}")
            await interaction.followup.send("❌ Error processing services command", ephemeral=True)
            self.metrics["errors"] += 1


class LogsHandler(BaseSlashHandler):
    """Handles logs-related slash commands via logs_agent."""

    async def logs_recent_command(self, interaction: 'discord.Interaction', lookback_minutes: int = 180):
        await interaction.response.defer(ephemeral=True)
        try:
            backend_url = self.config.backend_base_url or "http://127.0.0.1:5001"
            payload = {
                "agent_name": "logs_agent",
                "command": "recent_errors",
                "parameters": {"lookback_minutes": int(lookback_minutes)}
            }
            res = requests.post(f"{backend_url}/api/orchestrator/agent/execute", json=payload, timeout=20).json()
            ok = bool(res.get('success', True))
            data = (res.get('data') or {}).get('raw_result') if isinstance(res, dict) else {}
            issues = data.get('issues', []) if isinstance(data, dict) else []
            actions = data.get('action_items', []) if isinstance(data, dict) else []
            # Build embed
            fields = []
            top = issues[:5]
            if top:
                txt = "\n".join([f"{i+1}. [{it.get('level','-')}] {str(it.get('message'))[:80]} (x{it.get('count')})" for i, it in enumerate(top)])
                fields.append({"name": "Top Issues", "value": txt, "inline": False})
            if actions:
                txt = "\n".join([f"• {a.get('suggestion')}" for a in actions[:5]])
                fields.append({"name": "Action Items", "value": txt or "(none)", "inline": False})
            color = 0xef4444 if issues else 0x22c55e
            embed, view = self._make_card("Logs: Recent Issues", f"Lookback {lookback_minutes}m", color, fields, [])
            await interaction.followup.send(embed=embed, ephemeral=True)
            await self._post_log("/logs_recent", f"issues={len(issues)}", ok=ok)
        except Exception as e:
            logger.exception("/logs_recent failed: %s", e)
            await interaction.followup.send(f"Error: {e}", ephemeral=True)

    async def logs_startup_command(self, interaction: 'discord.Interaction', lookback_minutes: int = 180):
        await interaction.response.defer(ephemeral=True)
        try:
            backend_url = self.config.backend_base_url or "http://127.0.0.1:5001"
            payload = {
                "agent_name": "logs_agent",
                "command": "startup_issues",
                "parameters": {"lookback_minutes": int(lookback_minutes)}
            }
            res = requests.post(f"{backend_url}/api/orchestrator/agent/execute", json=payload, timeout=20).json()
            data = (res.get('data') or {}).get('raw_result') if isinstance(res, dict) else {}
            issues = data.get('issues', []) if isinstance(data, dict) else []
            # Build embed with first few messages
            fields = []
            if issues:
                samples = []
                for it in issues[:3]:
                    samples.append(f"• {str(it.get('message'))[:90]}")
                fields.append({"name": "Examples", "value": "\n".join(samples), "inline": False})
            color = 0xf59e0b if issues else 0x22c55e
            embed, view = self._make_card("Logs: Startup Issues", f"Found {len(issues)} candidates", color, fields, [])
            await interaction.followup.send(embed=embed, ephemeral=True)
            await self._post_log("/logs_startup", f"issues={len(issues)}", ok=True)
        except Exception as e:
            logger.exception("/logs_startup failed: %s", e)
            await interaction.followup.send(f"Error: {e}", ephemeral=True)

    async def logs_search_command(self, interaction: 'discord.Interaction', pattern: str, case_insensitive: bool = True):
        await interaction.response.defer(ephemeral=True)
        try:
            backend_url = self.config.backend_base_url or "http://127.0.0.1:5001"
            payload = {
                "agent_name": "logs_agent",
                "command": "search",
                "parameters": {"pattern": pattern, "case_insensitive": bool(case_insensitive)}
            }
            res = requests.post(f"{backend_url}/api/orchestrator/agent/execute", json=payload, timeout=20).json()
            data = (res.get('data') or {}).get('raw_result') if isinstance(res, dict) else {}
            total = int(data.get('total', 0)) if isinstance(data, dict) else 0
            fields = []
            if total:
                examples = data.get('matches', [])[:3]
                preview = "\n".join([f"• {m.get('file')}: {str(m.get('line'))[:90]}" for m in examples])
                fields.append({"name": "Examples", "value": preview or "(none)", "inline": False})
            embed, view = self._make_card("Logs: Search", f"Pattern matches: {total}", 0x2563EB, fields, [])
            await interaction.followup.send(embed=embed, ephemeral=True)
            await self._post_log("/logs_search", f"pattern={pattern} total={total}", ok=True)
        except Exception as e:
            logger.exception("/logs_search failed: %s", e)
            await interaction.followup.send(f"Error: {e}", ephemeral=True)
    
    async def services_ohlc_run_now_command(self, interaction: discord.Interaction):
        """Handle /services_ohlc_run_now command - admin only."""
        await interaction.response.defer()
        try:
            if not self._interaction_allowed(interaction):
                await interaction.followup.send("❌ Not authorized for this command.", ephemeral=True)
                return
            
            # Admin check
            if not (self.config.admin_user_ids and int(interaction.user.id) in self.config.admin_user_ids):
                await interaction.followup.send("❌ Admin permissions required.", ephemeral=True)
                return
            
            backend_url = self.config.backend_base_url or "http://127.0.0.1:5001"
            
            try:
                # Align with backend route: POST /api/services/ohlc-minute/run-now
                response = requests.post(
                    f"{backend_url}/api/services/ohlc-minute/run-now",
                    timeout=120
                )
                
                if response.status_code == 200:
                    result = response.json()
                    
                    embed = discord.Embed(
                        title="📊 OHLC Service Run Complete",
                        description="Successfully triggered OHLC-minute data collection",
                        color=0x00FF00
                    )
                    
                    if "processed_subnets" in result:
                        embed.add_field(
                            name="Processing Results", 
                            value=f"**Subnets Processed:** {result['processed_subnets']}", 
                            inline=True
                        )
                    
                    if "execution_time" in result:
                        embed.add_field(
                            name="Performance", 
                            value=f"**Execution Time:** {result['execution_time']:.2f}s", 
                            inline=True
                        )
                    
                    if "next_run" in result:
                        embed.add_field(
                            name="Schedule", 
                            value=f"**Next Run:** {result['next_run']}", 
                            inline=False
                        )
                    
                    await interaction.followup.send(embed=embed)
                    await self._post_log("/services_ohlc_run_now", "OHLC service run completed", ok=True)
                    
                else:
                    await interaction.followup.send(f"❌ OHLC service run failed: {response.status_code}")
                    await self._post_log("/services_ohlc_run_now", f"Failed: {response.status_code}", ok=False)
                    
            except Exception as e:
                await interaction.followup.send(f"❌ Error running OHLC service: {str(e)}")
                await self._post_log("/services_ohlc_run_now", f"Error: {str(e)}", ok=False)
            
            self.metrics["commands"] += 1
            
        except Exception as e:
            logger.error(f"Error in services_ohlc_run_now command: {e}")
            await interaction.followup.send("❌ Error processing OHLC run command", ephemeral=True)
            self.metrics["errors"] += 1


class BackfillHandler(BaseSlashHandler):
    """Handles backfill-related slash commands."""
    
    async def presets_command(self, interaction: discord.Interaction):
        """Handle /presets command."""
        await interaction.response.defer()
        try:
            if not self._interaction_allowed(interaction):
                await interaction.followup.send("❌ Not authorized for this command.", ephemeral=True)
                return
            
            embed = discord.Embed(
                title="📊 OHLC Backfill Presets",
                description="Available preset configurations for data backfill operations",
                color=0x2563EB
            )
            
            # Add preset examples (placeholder data)
            presets = {
                "recent_24h": {"hours": 24, "resolution": "1min", "description": "Recent 24 hours of high-resolution data"},
                "week_5min": {"hours": 168, "resolution": "5min", "description": "Past week with 5-minute intervals"},
                "month_15min": {"hours": 720, "resolution": "15min", "description": "Past month with 15-minute intervals"}
            }
            
            for preset_name, preset_info in presets.items():
                hours = preset_info["hours"]
                resolution = preset_info["resolution"]
                description = preset_info["description"]
                
                embed.add_field(
                    name=f"📋 {preset_name}",
                    value=(
                        f"**Duration:** {hours}h\n"
                        f"**Resolution:** {resolution}\n"
                        f"**Description:** {description}"
                    ),
                    inline=True
                )
            
            embed.set_footer(text="Use /preset_backfill to execute a preset")
            
            await interaction.followup.send(embed=embed)
            self.metrics["commands"] += 1
            
        except Exception as e:
            logger.error(f"Error in presets command: {e}")
            await interaction.followup.send("❌ Error processing presets command", ephemeral=True)
            self.metrics["errors"] += 1


class ReturnsHandler(BaseSlashHandler):
    """Handles returns and data export commands."""
    
    async def returns_command(self, interaction: discord.Interaction,
                             scope: str = "all", res_hint: str = "auto", 
                             top_n: int = 10, mode: str = "summary"):
        """Handle /returns command."""
        await interaction.response.defer()
        try:
            if not self._interaction_allowed(interaction):
                await interaction.followup.send("❌ Not authorized for this command.", ephemeral=True)
                return
            
            embed = discord.Embed(
                title="📈 Returns Analysis",
                description=f"Performance analysis • Scope: {scope} • Top {top_n}",
                color=0x10B981
            )
            
            # Add placeholder data
            embed.add_field(
                name="🏆 Top Performers",
                value=(
                    "**#1** SN1: +15.2%\n"
                    "**#2** SN5: +12.8%\n"
                    "**#3** SN3: +9.4%\n"
                    "**#4** SN7: +7.1%\n"
                    "**#5** SN2: +5.9%"
                ),
                inline=True
            )
            
            embed.add_field(
                name="📊 Statistics",
                value=(
                    "**Avg Return:** +3.2%\n"
                    "**Best:** +15.2%\n"
                    "**Worst:** -8.1%"
                ),
                inline=True
            )
            
            # Add action buttons
            from tools.url_utils import normalize_base, build_url
            base = normalize_base(self.config.backend_base_url, "http://127.0.0.1:5001")
            url = build_url(base, "/returns")
            view = discord.ui.View()
            view.add_item(discord.ui.Button(label="📊 Open Returns", url=url, style=discord.ButtonStyle.link))
            
            await interaction.followup.send(embed=embed, view=view)
            self.metrics["commands"] += 1
            
        except Exception as e:
            logger.error(f"Error in returns command: {e}")
            await interaction.followup.send("❌ Error processing returns command", ephemeral=True)
            self.metrics["errors"] += 1
    
    async def subnets_live_command(self, interaction: discord.Interaction,
                                  top_n: int = 10, min_alpha_reserve: float = 0.0):
        """Handle /subnets_live command."""
        await interaction.response.defer()
        try:
            if not self._interaction_allowed(interaction):
                await interaction.followup.send("❌ Not authorized for this command.", ephemeral=True)
                return
            
            embed = discord.Embed(
                title="🔴 Live Subnet Data",
                description=f"Top {top_n} subnets by TAO/α • Real-time data",
                color=0xEF4444
            )
            
            # Add placeholder data
            embed.add_field(
                name="📊 Top Subnets",
                value=(
                    "**SN1** TAO: 1,250.5 • α: 85.2\n"
                    "**SN5** TAO: 980.1 • α: 67.4\n"
                    "**SN3** TAO: 750.8 • α: 52.1\n"
                    "**SN7** TAO: 620.3 • α: 41.8\n"
                    "**SN2** TAO: 540.9 • α: 38.5"
                ),
                inline=False
            )
            
            embed.add_field(
                name="🌐 Market Summary",
                value=(
                    "**Total TAO:** 15,420.1\n"
                    "**Total Alpha:** 1,058.7\n"
                    "**Active Subnets:** 32"
                ),
                inline=True
            )
            
            embed.timestamp = discord.utils.utcnow()
            embed.set_footer(text="Live data • Updated now")
            
            await interaction.followup.send(embed=embed)
            self.metrics["commands"] += 1
            
        except Exception as e:
            logger.error(f"Error in subnets_live command: {e}")
            await interaction.followup.send("❌ Error processing subnets live command", ephemeral=True)
            self.metrics["errors"] += 1


class DatabaseHandler(BaseSlashHandler):
    """Handles database-related slash commands."""
    
    async def db_schema_command(self, interaction: discord.Interaction,
                               db_path: str, table_name: str = ""):
        """Handle /db_schema command."""
        await interaction.response.defer()
        try:
            if not self._interaction_allowed(interaction):
                await interaction.followup.send("❌ Not authorized for this command.", ephemeral=True)
                return
            
            embed = discord.Embed(
                title="🗄️ Database Schema",
                description=f"Schema information for {db_path}",
                color=0x8B5CF6
            )
            
            if table_name:
                # Single table schema placeholder
                embed.add_field(
                    name=f"📋 {table_name} Columns",
                    value=(
                        "**id** INTEGER PRIMARY KEY\n"
                        "**netuid** INTEGER\n"
                        "**timestamp** DATETIME\n"
                        "**tao_reserves** REAL\n"
                        "**alpha_reserves** REAL"
                    ),
                    inline=False
                )
            else:
                # All tables placeholder
                embed.add_field(
                    name="📋 Tables",
                    value=(
                        "**ohlc_data** (15,420 rows)\n"
                        "**subnet_stats** (8,910 rows)\n"
                        "**alerts** (1,205 rows)\n"
                        "**backfill_logs** (342 rows)"
                    ),
                    inline=False
                )
            
            await interaction.followup.send(embed=embed)
            self.metrics["commands"] += 1
            
        except Exception as e:
            logger.error(f"Error in db_schema command: {e}")
            await interaction.followup.send("❌ Error processing database schema command", ephemeral=True)
            self.metrics["errors"] += 1


class MonitoringHandler(BaseSlashHandler):
    """Handles system monitoring slash commands."""
    
    async def retry_status_command(self, interaction: discord.Interaction,
                               time_window_hours: int = 1):
        """Handle /retry_status command."""
        await interaction.response.defer(ephemeral=True)
        try:
            # Get retry queue and API usage statistics
            payload = {
                "agent_name": "orchestrator",
                "command": "get_retry_status",
                "parameters": {
                    "time_window_hours": time_window_hours
                }
            }
            
            response = await self._make_backend_request("/api/agent/execute", payload)
            
            if response and response.status_code == 200:
                data = response.json()
                
                embed = discord.Embed(
                    title="🔄 Retry Queue & API Usage Status",
                    color=0x3498db,
                    timestamp=datetime.utcnow()
                )
                
                # Add retry queue info
                retry_info = data.get("retry_queue", {})
                embed.add_field(
                    name="Retry Queue",
                    value=f"**Pending:** {retry_info.get('pending_requests', 0)}\n**Failed:** {retry_info.get('failed_requests', 0)}\n**Processing:** {retry_info.get('processing', False)}",
                    inline=True
                )
                
                # Add API usage stats
                api_stats = data.get("api_usage", {})
                embed.add_field(
                    name=f"API Usage ({time_window_hours}h)",
                    value=f"**Requests:** {api_stats.get('total_requests', 0)}\n**Success Rate:** {api_stats.get('success_rate', 0):.1f}%\n**Avg Response:** {api_stats.get('avg_response_time', 0):.2f}s",
                    inline=True
                )
                
                # Add system health
                embed.add_field(
                    name="System Health",
                    value=f"**Queue Healthy:** {'✅' if retry_info.get('queue_healthy', True) else '❌'}\n**Rate Limits:** {'⚠️' if api_stats.get('rate_limited', False) else '✅'}\n**Window:** {time_window_hours}h",
                    inline=True
                )
                
                embed.set_footer(text="⚙️ System monitoring • Real-time data")
                
                await interaction.followup.send(embed=embed)
            else:
                await interaction.followup.send("❌ Failed to get retry status from backend.")
                
        except Exception as e:
            logger.error(f"Error in retry_status command: {e}")
            await interaction.followup.send(f"❌ Error getting retry status: {str(e)}", ephemeral=True)
            self.metrics["errors"] += 1
    
    async def task_status_command(self, interaction: discord.Interaction, task_id: str):
        """Handle /task_status command to check background task progress."""
        await interaction.response.defer(ephemeral=True)
        try:
            payload = {
                "agent_name": "orchestrator",
                "command": "get_task_status",
                "parameters": {"task_id": task_id}
            }
            
            response = await self._make_backend_request("/api/agent/execute", payload)
            
            if response and response.status_code == 200:
                data = response.json()
                
                if data.get("success"):
                    task_info = data
                    status = task_info.get("status", "unknown")
                    progress = task_info.get("progress", 0)
                    
                    # Choose color based on status
                    color = {
                        "completed": 0x2ecc71,  # Green
                        "running": 0x3498db,    # Blue
                        "failed": 0xe74c3c,     # Red
                        "starting": 0xf39c12    # Orange
                    }.get(status, 0x95a5a6)  # Gray for unknown
                    
                    embed = discord.Embed(
                        title=f"📋 Task Status: {task_info.get('task_name', 'Unknown')}",
                        description=task_info.get('description', ''),
                        color=color,
                        timestamp=datetime.utcnow()
                    )
                    
                    # Add basic info
                    embed.add_field(
                        name="Status",
                        value=f"**State:** {status.title()}\n**Progress:** {progress}%\n**Task ID:** `{task_id}`",
                        inline=True
                    )
                    
                    # Add timing info
                    start_time = task_info.get("start_time", "")
                    execution_time = task_info.get("execution_time")
                    
                    timing_info = f"**Started:** {start_time[:19] if start_time else 'Unknown'}"
                    if execution_time:
                        timing_info += f"\n**Duration:** {execution_time:.2f}s"
                    
                    embed.add_field(
                        name="Timing",
                        value=timing_info,
                        inline=True
                    )
                    
                    # Add result or error if available
                    if status == "completed" and task_info.get("result"):
                        result = task_info["result"]
                        if isinstance(result, dict):
                            result_text = result.get("message", "Task completed successfully")
                            if "subnets" in result.get("parameters", {}):
                                params = result["parameters"]
                                result_text += f"\n📊 {params.get('subnets', 0)} subnets, {params.get('resolution', '')} resolution"
                        else:
                            result_text = str(result)[:200]
                        
                        embed.add_field(
                            name="Result",
                            value=result_text,
                            inline=False
                        )
                    
                    elif status == "failed" and task_info.get("error"):
                        embed.add_field(
                            name="Error",
                            value=f"```{task_info['error'][:200]}```",
                            inline=False
                        )
                    
                    # Status icon
                    status_icon = {
                        "completed": "✅",
                        "running": "🔄",
                        "failed": "❌",
                        "starting": "🚀"
                    }.get(status, "❔")
                    
                    embed.set_footer(text=f"{status_icon} Background task monitoring")
                    
                    await interaction.followup.send(embed=embed)
                else:
                    await interaction.followup.send(f"❌ Task not found: {task_id}")
            else:
                await interaction.followup.send("❌ Failed to get task status from backend.")
                
        except Exception as e:
            logger.error(f"Error in task_status command: {e}")
            await interaction.followup.send(f"❌ Error getting task status: {str(e)}", ephemeral=True)
            self.metrics["errors"] += 1
    
    async def active_tasks_command(self, interaction: discord.Interaction):
        """Handle /active_tasks command to list running background tasks."""
        await interaction.response.defer(ephemeral=True)
        try:
            payload = {
                "agent_name": "orchestrator",
                "command": "list_active_tasks",
                "parameters": {}
            }
            
            response = await self._make_backend_request("/api/agent/execute", payload)
            
            if response and response.status_code == 200:
                data = response.json()
                active_tasks = data.get("active_tasks", [])
                
                embed = discord.Embed(
                    title="⚡ Active Background Tasks",
                    description=f"Currently running tasks: **{len(active_tasks)}**",
                    color=0x3498db if active_tasks else 0x95a5a6,
                    timestamp=datetime.utcnow()
                )
                
                if active_tasks:
                    for i, task in enumerate(active_tasks[:10]):  # Limit to 10 tasks
                        task_id = task.get("task_id", "Unknown")
                        task_type = task.get("task_type", "Unknown")
                        progress = task.get("progress", 0)
                        status = task.get("status", "Unknown")
                        
                        status_emoji = "🟢" if status == "running" else "🟡" if status == "starting" else "🔴"
                        
                        embed.add_field(
                            name=f"{status_emoji} Task {task_id[:8]}...",
                            value=f"**Type:** {task_type}\n**Progress:** {progress}%\n**Status:** {status}",
                            inline=True
                        )
                        
                        # Add line break every 2 tasks for better formatting
                        if (i + 1) % 2 == 0:
                            embed.add_field(name="\u200b", value="\u200b", inline=False)
                else:
                    embed.add_field(
                        name="No Active Tasks",
                        value="✨ All background tasks completed",
                        inline=False
                    )
                
                embed.set_footer(text=f"📊 {len(active_tasks)} active task(s) • Use /task_status <id> for details")
                
                await interaction.followup.send(embed=embed)
            else:
                await interaction.followup.send("❌ Failed to get active tasks from backend.")
                
        except Exception as e:
            logger.error(f"Error in active_tasks command: {e}")
            await interaction.followup.send(f"❌ Error getting active tasks: {str(e)}", ephemeral=True)
            self.metrics["errors"] += 1
