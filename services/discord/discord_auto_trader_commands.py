#!/usr/bin/env python3
"""
Discord Auto-Trader Commands

Slash commands to control the AutomatedTradingService from Discord:
- /auto_trader_status
- /auto_trader_start
- /auto_trader_stop
- /auto_trader_run_now
"""

from __future__ import annotations

import discord
from discord.ext import commands
from datetime import datetime
from typing import Dict, Any, Optional
import requests

from config.logging_config import get_logger
from services.discord.discord_bot_config import DiscordBotConfig

logger = get_logger("discord_auto_trader", extra={"service": "discord"})


def _backend() -> str:
    try:
        return DiscordBotConfig.from_environment().backend_base_url or "http://127.0.0.1:5001"
    except Exception:
        return "http://127.0.0.1:5001"


def _get(path: str, timeout: int = 60) -> Dict[str, Any]:
    r = requests.get(f"{_backend()}{path}", timeout=timeout)
    r.raise_for_status()
    return r.json()


def _post(path: str, payload: Optional[Dict[str, Any]] = None, timeout: int = 60) -> Dict[str, Any]:
    r = requests.post(f"{_backend()}{path}", json=payload or {}, timeout=timeout)
    r.raise_for_status()
    return r.json()


class AutoTraderCommands(commands.Cog):
    """Discord commands for managing the automated trading service"""

    def __init__(self, bot):
        self.bot = bot
        self.service_name = "automated_trading_service"

    @discord.app_commands.command(name="auto_trader_status", description="Show automated trader service status")
    async def auto_trader_status(self, interaction: discord.Interaction):
        await interaction.response.defer(thinking=True)
        try:
            st = _get(f"/api/services/{self.service_name}/status")
            svc = st.get("status", {}) if isinstance(st, dict) else {}
            metrics = st.get("metrics", {}) if isinstance(st, dict) else {}
            running = bool(svc.get("running"))

            color = 0x22c55e if running else 0xf59e0b
            embed = discord.Embed(
                title="🤖 Automated Trader",
                description="Service status",
                color=color,
                timestamp=datetime.now(),
            )

            fields = []
            fields.append({"name": "Running", "value": "✅ Yes" if running else "❌ No", "inline": True})
            fields.append({"name": "Interval (s)", "value": str((svc or {}).get("interval_seconds") or "-"), "inline": True})
            fields.append({"name": "Strategies", "value": ", ".join((svc or {}).get("strategies") or []) or "-", "inline": False})
            fields.append({"name": "Dry Run", "value": "Yes" if (svc or {}).get("dry_run") else "No", "inline": True})

            if metrics:
                fields.append({"name": "Cycles", "value": str(metrics.get("cycles", 0)), "inline": True})
                fields.append({"name": "Success/Failed", "value": f"{metrics.get('success',0)}/{metrics.get('failed',0)}", "inline": True})

            for f in fields:
                embed.add_field(name=f["name"], value=f["value"], inline=f.get("inline", True))

            await interaction.followup.send(embed=embed)
        except Exception as e:
            logger.error(f"auto_trader_status error: {e}")
            await interaction.followup.send(f"❌ Error fetching status: {e}")

    @discord.app_commands.command(name="auto_trader_start", description="Start automated trading with optional config")
    @discord.app_commands.describe(
        strategies="Comma-separated strategies (e.g., 'balanced,momentum,arbitrage')",
        interval_seconds="Loop interval in seconds",
        dry_run="If true, do not execute real trades",
        max_tao_per_cycle="Max TAO to allocate per cycle"
    )
    async def auto_trader_start(
        self,
        interaction: discord.Interaction,
        strategies: str = "balanced,momentum",
        interval_seconds: int = 300,
        dry_run: bool = True,
        max_tao_per_cycle: float = 0.25,
    ):
        await interaction.response.defer(thinking=True)
        try:
            # Push config, then start
            _post(f"/api/services/{self.service_name}/config", {
                "strategies": strategies,
                "interval_seconds": interval_seconds,
                "dry_run": dry_run,
                "max_tao_per_cycle": max_tao_per_cycle,
            })
            res = _post(f"/api/services/{self.service_name}/start")
            ok = bool(res.get("success"))
            await interaction.followup.send("✅ Auto-trader started" if ok else f"❌ Start failed: {res}")
        except Exception as e:
            logger.error(f"auto_trader_start error: {e}")
            await interaction.followup.send(f"❌ Error starting: {e}")

    @discord.app_commands.command(name="auto_trader_stop", description="Stop automated trader")
    async def auto_trader_stop(self, interaction: discord.Interaction):
        await interaction.response.defer(thinking=True)
        try:
            res = _post(f"/api/services/{self.service_name}/stop")
            ok = bool(res.get("success"))
            await interaction.followup.send("🛑 Auto-trader stopped" if ok else f"❌ Stop failed: {res}")
        except Exception as e:
            logger.error(f"auto_trader_stop error: {e}")
            await interaction.followup.send(f"❌ Error stopping: {e}")

    @discord.app_commands.command(name="auto_trader_run_now", description="Trigger a single auto-trader cycle now")
    async def auto_trader_run_now(self, interaction: discord.Interaction):
        await interaction.response.defer(thinking=True)
        try:
            res = _post(f"/api/services/{self.service_name}/run-now")
            ok = bool(res.get("success"))
            msg = "Cycle executed" if ok else f"Cycle failed: {res.get('error','unknown')}"
            await interaction.followup.send(f"⚙️ {msg}")
        except Exception as e:
            logger.error(f"auto_trader_run_now error: {e}")
            await interaction.followup.send(f"❌ Error: {e}")


async def setup(bot):
    await bot.add_cog(AutoTraderCommands(bot))

