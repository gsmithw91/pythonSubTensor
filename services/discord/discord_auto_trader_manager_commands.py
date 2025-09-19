#!/usr/bin/env python3
from __future__ import annotations

"""
Discord Auto-Trader Manager Commands (DM-only)

Create/list/select instances, control start/stop/run-now, update config (dry_run, strategies,
execution_mode, wallet, paper_user), and show reasoning from last cycle. Sends notifications
to the alerts router via backend /api/alerts/emit.
"""

import discord
from discord.ext import commands
from typing import Any, Dict, Optional
import os
from datetime import datetime
import requests

from config.logging_config import get_logger
from services.discord.discord_bot_config import DiscordBotConfig

logger = get_logger("discord_auto_mgr", extra={"service": "discord"})


def _backend() -> str:
    try:
        return DiscordBotConfig.from_environment().backend_base_url or "http://127.0.0.1:5001"
    except Exception:
        return "http://127.0.0.1:5001"


def _get(path: str, timeout: int = 45) -> Dict[str, Any]:
    r = requests.get(f"{_backend()}{path}", timeout=timeout)
    r.raise_for_status()
    return r.json()


def _post(path: str, payload: Optional[Dict[str, Any]] = None, timeout: int = 60) -> Dict[str, Any]:
    r = requests.post(f"{_backend()}{path}", json=payload or {}, timeout=timeout)
    r.raise_for_status()
    return r.json()


def _alerts_emit(message: str, payload: Optional[Dict[str, Any]] = None, severity: str = "info") -> None:
    try:
        requests.post(f"{_backend()}/api/alerts/emit", json={
            "source": "auto_trader",
            "severity": severity,
            "message": message,
            "payload": payload or {},
            "channels": ["discord"],
        }, timeout=10)
    except Exception:
        pass


class AutoTraderManagerCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self._selected: Dict[int, str] = {}  # user_id -> service_id

    def _dm_only(self, interaction: discord.Interaction) -> bool:
        return interaction.guild is None

    def _sel(self, user_id: int) -> Optional[str]:
        return self._selected.get(int(user_id))

    @discord.app_commands.command(name="auto_list", description="List your automated trader instances (DM-only)")
    async def auto_list(self, interaction: discord.Interaction):
        if not self._dm_only(interaction):
            return await interaction.response.send_message("Please use this command in DM.", ephemeral=True)
        await interaction.response.defer(thinking=True, ephemeral=True)
        try:
            res = _get("/api/auto-trader/instances")
            profs = res.get("profiles") or []
            embed = discord.Embed(title="🤖 Auto-Trader Instances", color=0x2563eb, timestamp=datetime.now())
            for p in profs[:25]:
                embed.add_field(name=p.get("service_id"), value=p.get("name") or "-", inline=False)
            await interaction.followup.send(embed=embed, ephemeral=True)
        except Exception as e:
            await interaction.followup.send(f"❌ Error: {e}", ephemeral=True)

    @discord.app_commands.command(name="auto_create", description="Create a new auto-trader instance (DM-only)")
    @discord.app_commands.describe(service_id="Identifier", strategies="comma list", dry_run="true/false", interval_seconds="loop seconds", max_tao_per_cycle="cap", execution_mode="dry|live|paper", wallet_name="for live", paper_user_id="for paper", budget_tao="total budget")
    async def auto_create(self, interaction: discord.Interaction, service_id: str, strategies: str = "balanced,momentum", dry_run: bool = True, interval_seconds: int = 300, max_tao_per_cycle: float = 0.25, execution_mode: str = "dry", wallet_name: str = "default", paper_user_id: str = "", budget_tao: float = 0.0):
        if not self._dm_only(interaction):
            return await interaction.response.send_message("Please use this command in DM.", ephemeral=True)
        await interaction.response.defer(thinking=True, ephemeral=True)
        try:
            cfg = {
                "strategies": [s.strip() for s in strategies.split(',') if s.strip()],
                "dry_run": dry_run,
                "interval_seconds": interval_seconds,
                "max_tao_per_cycle": max_tao_per_cycle,
                "execution_mode": execution_mode,
                "wallet_name": wallet_name,
                "paper_user_id": paper_user_id,
                "budget_tao": budget_tao,
            }
            res = _post("/api/auto-trader/instances", {"service_id": service_id, "name": service_id, "config": cfg})
            ok = bool(res.get("success"))
            if ok:
                self._selected[int(interaction.user.id)] = service_id
                await interaction.followup.send(f"✅ Created {service_id}", ephemeral=True)
            else:
                await interaction.followup.send(f"❌ Create failed: {res}", ephemeral=True)
        except Exception as e:
            await interaction.followup.send(f"❌ Error: {e}", ephemeral=True)

    @discord.app_commands.command(name="auto_select", description="Select an instance for subsequent commands (DM-only)")
    async def auto_select(self, interaction: discord.Interaction, service_id: str):
        if not self._dm_only(interaction):
            return await interaction.response.send_message("Please use this command in DM.", ephemeral=True)
        self._selected[int(interaction.user.id)] = service_id
        await interaction.response.send_message(f"Selected {service_id}", ephemeral=True)

    @discord.app_commands.command(name="auto_status", description="Show status for selected instance (DM-only)")
    async def auto_status(self, interaction: discord.Interaction):
        if not self._dm_only(interaction):
            return await interaction.response.send_message("Please use this command in DM.", ephemeral=True)
        await interaction.response.defer(thinking=True, ephemeral=True)
        sid = self._sel(int(interaction.user.id))
        if not sid:
            return await interaction.followup.send("No instance selected. Use /auto_select.", ephemeral=True)
        st = _get(f"/api/auto-trader/instances/{sid}/status")
        if not st.get("success"):
            return await interaction.followup.send(f"❌ {st}", ephemeral=True)
        svc = st.get("status") or {}
        embed = discord.Embed(title=f"🤖 {sid}", description="Instance Status", color=0x22c55e if svc.get("running") else 0xf59e0b, timestamp=datetime.now())
        embed.add_field(name="Running", value=str(svc.get("running")), inline=True)
        embed.add_field(name="Mode", value=str(svc.get("execution_mode")), inline=True)
        embed.add_field(name="Dry Run", value=str(svc.get("dry_run")), inline=True)
        embed.add_field(name="Strategies", value=", ".join(svc.get("strategies") or []), inline=False)
        await interaction.followup.send(embed=embed, ephemeral=True)

    @discord.app_commands.command(name="auto_start", description="Start selected instance (DM-only)")
    async def auto_start(self, interaction: discord.Interaction):
        if not self._dm_only(interaction):
            return await interaction.response.send_message("Please use this command in DM.", ephemeral=True)
        await interaction.response.defer(thinking=True, ephemeral=True)
        sid = self._sel(int(interaction.user.id))
        if not sid:
            return await interaction.followup.send("No instance selected. Use /auto_select.", ephemeral=True)
        out = _post(f"/api/auto-trader/instances/{sid}/start")
        await interaction.followup.send("Started" if out.get("success") else f"❌ {out}", ephemeral=True)
        if out.get("success"):
            _alerts_emit(f"Auto-trader {sid} started", {"service_id": sid, "event": "start"})

    @discord.app_commands.command(name="auto_stop", description="Stop selected instance (DM-only)")
    async def auto_stop(self, interaction: discord.Interaction):
        if not self._dm_only(interaction):
            return await interaction.response.send_message("Please use this command in DM.", ephemeral=True)
        await interaction.response.defer(thinking=True, ephemeral=True)
        sid = self._sel(int(interaction.user.id))
        if not sid:
            return await interaction.followup.send("No instance selected. Use /auto_select.", ephemeral=True)
        out = _post(f"/api/auto-trader/instances/{sid}/stop")
        await interaction.followup.send("Stopped" if out.get("success") else f"❌ {out}", ephemeral=True)
        if out.get("success"):
            _alerts_emit(f"Auto-trader {sid} stopped", {"service_id": sid, "event": "stop"})

    @discord.app_commands.command(name="auto_run", description="Run one cycle now (DM-only)")
    async def auto_run(self, interaction: discord.Interaction):
        if not self._dm_only(interaction):
            return await interaction.response.send_message("Please use this command in DM.", ephemeral=True)
        await interaction.response.defer(thinking=True, ephemeral=True)
        sid = self._sel(int(interaction.user.id))
        if not sid:
            return await interaction.followup.send("No instance selected. Use /auto_select.", ephemeral=True)
        out = _post(f"/api/auto-trader/instances/{sid}/run-now")
        await interaction.followup.send("Cycle executed" if out.get("success") else f"❌ {out}", ephemeral=True)
        _alerts_emit(f"Auto-trader {sid} cycle", {"service_id": sid, "event": "run_now", "ok": bool(out.get("success"))})

    @discord.app_commands.command(name="auto_config", description="Update config on selected instance (DM-only)")
    @discord.app_commands.describe(strategies="comma list", dry_run="true/false", execution_mode="dry|live|paper", budget_tao="total budget")
    async def auto_config(self, interaction: discord.Interaction, strategies: Optional[str] = None, dry_run: Optional[bool] = None, execution_mode: Optional[str] = None, budget_tao: Optional[float] = None):
        if not self._dm_only(interaction):
            return await interaction.response.send_message("Please use this command in DM.", ephemeral=True)
        await interaction.response.defer(thinking=True, ephemeral=True)
        sid = self._sel(int(interaction.user.id))
        if not sid:
            return await interaction.followup.send("No instance selected. Use /auto_select.", ephemeral=True)
        payload: Dict[str, Any] = {}
        if strategies is not None:
            payload["strategies"] = strategies
        if dry_run is not None:
            payload["dry_run"] = dry_run
        if execution_mode is not None:
            payload["execution_mode"] = execution_mode
        if budget_tao is not None:
            payload["budget_tao"] = budget_tao
        out = _post(f"/api/auto-trader/instances/{sid}/config", payload)
        await interaction.followup.send("Config updated" if out.get("success") else f"❌ {out}", ephemeral=True)

    @discord.app_commands.command(name="auto_reason", description="Show last strategy reasoning (DM-only)")
    async def auto_reason(self, interaction: discord.Interaction):
        if not self._dm_only(interaction):
            return await interaction.response.send_message("Please use this command in DM.", ephemeral=True)
        await interaction.response.defer(thinking=True, ephemeral=True)
        sid = self._sel(int(interaction.user.id))
        if not sid:
            return await interaction.followup.send("No instance selected. Use /auto_select.", ephemeral=True)
        # Pull last event and try to extract reasoning
        ev = _get(f"/api/auto-trader/instances/{sid}/events?limit=1")
        rows = ev.get("events") or []
        reason = "-"
        if rows:
            try:
                import json
                payload = json.loads(rows[0].get("payload") or "{}")
                results = payload.get("results") or []
                if results:
                    # Find any 'strategy' with reasoning in recommendations
                    stg = results[0].get("strategy_details") or payload.get("strategy") or {}
                    if not stg and payload.get("results"):
                        stg = payload.get("results")[0].get("strategy")
                    if isinstance(stg, dict):
                        recs = stg.get("recommendations") or []
                        if recs and isinstance(recs[0], dict):
                            reason = recs[0].get("reasoning") or reason
            except Exception:
                pass
        await interaction.followup.send(f"Reasoning: {reason}", ephemeral=True)

    @discord.app_commands.command(name="auto_propose", description="Propose auto-trader config from free text (DM-only)")
    @discord.app_commands.describe(text="Describe what you want the auto-trader to do")
    async def auto_propose(self, interaction: discord.Interaction, text: str):
        if not self._dm_only(interaction):
            return await interaction.response.send_message("Please use this command in DM.", ephemeral=True)
        await interaction.response.defer(thinking=True, ephemeral=True)
        try:
            res = requests.post(f"{_backend()}/api/auto-trader/instances/propose-from-text", json={"text": text}, timeout=60)
            res.raise_for_status()
            data = res.json()
            if not data.get("success"):
                return await interaction.followup.send(f"❌ {data}", ephemeral=True)
            cfg = data.get("proposed_config") or {}
            embed = discord.Embed(title="🧩 Proposed Auto-Trader Config", description="Review and confirm with /auto_create", color=0x14b8a6, timestamp=datetime.now())
            embed.add_field(name="Strategies", value=", ".join(cfg.get("strategies") or []) or "-", inline=False)
            embed.add_field(name="Mode", value=str(cfg.get("execution_mode") or "dry"), inline=True)
            embed.add_field(name="Budget TAO", value=str(cfg.get("budget_tao") or 0), inline=True)
            await interaction.followup.send(embed=embed, ephemeral=True)
        except Exception as e:
            await interaction.followup.send(f"❌ Error: {e}", ephemeral=True)

    @discord.app_commands.command(name="auto_insight", description="Get insight for last cycle (DM-only)")
    async def auto_insight(self, interaction: discord.Interaction):
        if not self._dm_only(interaction):
            return await interaction.response.send_message("Please use this command in DM.", ephemeral=True)
        await interaction.response.defer(thinking=True, ephemeral=True)
        sid = self._sel(int(interaction.user.id))
        if not sid:
            return await interaction.followup.send("No instance selected. Use /auto_select.", ephemeral=True)
        try:
            ins = _get(f"/api/auto-trader/instances/{sid}/insight")
            ok = bool(ins.get("success"))
            summary = ins.get("insight") if isinstance(ins, dict) else ins
            embed = discord.Embed(title=f"🧠 Insight for {sid}", color=0x6366f1, timestamp=datetime.now())
            if isinstance(summary, dict):
                text = summary.get("message") or summary.get("reasoning") or str(summary)[:1000]
            else:
                text = str(summary)[:1000]
            embed.description = text or "No insight available"
            await interaction.followup.send(embed=embed, ephemeral=True)
        except Exception as e:
            await interaction.followup.send(f"❌ Error: {e}", ephemeral=True)

    @discord.app_commands.command(name="auto_receipts", description="Post recent trade receipts to alerts channel (DM-only)")
    @discord.app_commands.describe(limit="Number of recent receipts to include (default 10)")
    async def auto_receipts(self, interaction: discord.Interaction, limit: int = 10):
        if not self._dm_only(interaction):
            return await interaction.response.send_message("Please use this command in DM.", ephemeral=True)
        await interaction.response.defer(thinking=True, ephemeral=True)
        sid = self._sel(int(interaction.user.id))
        if not sid:
            return await interaction.followup.send("No instance selected. Use /auto_select.", ephemeral=True)
        try:
            data = _get(f"/api/auto-trader/instances/{sid}/receipts?limit={max(1, int(limit))}")
            rows = data.get("rows") or []
            if not rows:
                return await interaction.followup.send("No receipts found yet.", ephemeral=True)
            embed = discord.Embed(title=f"🧾 Recent Receipts — {sid}", color=0x0ea5e9, timestamp=datetime.now())
            lines = []
            for r in rows[:10]:
                try:
                    lines.append(f"{r.get('ts','')}: {r.get('side','')} netuid {r.get('netuid')} amt {float(r.get('amount_tao',0.0)):.6f} @ {float(r.get('price_close',0.0)):.6f}")
                except Exception:
                    continue
            embed.description = "\n".join(lines)[:1900]
            await interaction.followup.send(embed=embed, ephemeral=True)
            # Forward to alerts channel if configured
            try:
                ch_id = int((os.getenv("DISCORD_ALERTS_CHANNEL_ID") or os.getenv("DISCORD_CHANNEL_ID") or "0").strip() or 0)
            except Exception:
                ch_id = 0
            if ch_id:
                ch = self.bot.get_channel(ch_id)
                if ch is not None:
                    await ch.send(embed=embed)
        except Exception as e:
            await interaction.followup.send(f"❌ Error: {e}", ephemeral=True)

    @discord.app_commands.command(name="auto_events", description="Post recent auto-trader events to alerts channel (DM-only)")
    @discord.app_commands.describe(limit="Number of recent events to include (default 10)")
    async def auto_events(self, interaction: discord.Interaction, limit: int = 10):
        if not self._dm_only(interaction):
            return await interaction.response.send_message("Please use this command in DM.", ephemeral=True)
        await interaction.response.defer(thinking=True, ephemeral=True)
        sid = self._sel(int(interaction.user.id))
        if not sid:
            return await interaction.followup.send("No instance selected. Use /auto_select.", ephemeral=True)
        try:
            data = _get(f"/api/auto-trader/instances/{sid}/events?limit={max(1, int(limit))}")
            events = data.get("events") or []
            if not events:
                return await interaction.followup.send("No events found yet.", ephemeral=True)
            embed = discord.Embed(title=f"📣 Recent Events — {sid}", color=0x22c55e, timestamp=datetime.now())
            lines = []
            for ev in events[:10]:
                ts = ev.get('ts', '')
                kind = ev.get('kind', '')
                msg = ev.get('message', '')
                lines.append(f"{ts}: [{kind}] {msg}")
            embed.description = "\n".join(lines)[:1900]
            await interaction.followup.send(embed=embed, ephemeral=True)
            try:
                ch_id = int((os.getenv("DISCORD_ALERTS_CHANNEL_ID") or os.getenv("DISCORD_CHANNEL_ID") or "0").strip() or 0)
            except Exception:
                ch_id = 0
            if ch_id:
                ch = self.bot.get_channel(ch_id)
                if ch is not None:
                    await ch.send(embed=embed)
        except Exception as e:
            await interaction.followup.send(f"❌ Error: {e}", ephemeral=True)


async def setup(bot):
    await bot.add_cog(AutoTraderManagerCommands(bot))
