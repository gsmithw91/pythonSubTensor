#!/usr/bin/env python3
"""
All Subnets Alert Service

Hourly (configurable) alert summarizing top gainers/decliners/most-volatile across
all discovered subnets. Uses quick_returns_summary with netuids discovered from
live snapshot; falls back to live price ranking if returns data unavailable.

Env:
- ALL_SUBNET_ALERT_INTERVAL_SECONDS=3600
- ALL_SUBNET_ALERT_TOP_N=10
- DISCORD_ALL_SUBNET_ALERT_CHANNEL_ID=<optional>
"""

from __future__ import annotations

import os
import threading
import time
from typing import Dict, Any, List, Optional

from logs.logger import setup_logger

logger = setup_logger("all_subnet_alert", "logs/all_subnet_alert.log")


class AllSubnetsAlertService:
    def __init__(self,
                 interval_seconds: int = 3600,
                 top_n: int = 10,
                 alert_channel_id: Optional[int] = None,
                 orchestrator=None,
                 discord_service=None,
                 ) -> None:
        self.interval_seconds = max(300, int(interval_seconds))
        self.top_n = max(1, int(top_n))
        self.alert_channel_id = alert_channel_id
        self._orchestrator = orchestrator
        self._discord = discord_service
        self._running = False
        self._thread: Optional[threading.Thread] = None

    def start(self) -> bool:
        if self._running:
            return False
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        logger.info(f"AllSubnetsAlertService started with interval={self.interval_seconds}s top_n={self.top_n}")
        return True

    def stop(self) -> bool:
        if not self._running:
            return False
        self._running = False
        return True

    def status(self) -> Dict[str, Any]:
        return {
            "running": self._running,
            "interval_seconds": self.interval_seconds,
            "top_n": self.top_n,
            "alert_channel_id": self.alert_channel_id,
        }

    def update_config(self, cfg: Dict[str, Any]) -> Dict[str, Any]:
        try:
            if "interval_seconds" in cfg:
                self.interval_seconds = max(300, int(cfg["interval_seconds"]))
            if "top_n" in cfg:
                self.top_n = max(1, int(cfg["top_n"]))
            if "alert_channel_id" in cfg:
                v = cfg["alert_channel_id"]
                self.alert_channel_id = int(v) if v not in (None, "", 0) else None
            return {"success": True, "config": self.status()}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def _run_loop(self):
        while self._running:
            t0 = time.time()
            try:
                self._cycle()
            except Exception as e:
                logger.exception("AllSubnetsAlertService cycle failed: %s", e)
            dt = time.time() - t0
            time.sleep(max(1.0, self.interval_seconds - dt))

    def run_cycle_now(self) -> Dict[str, Any]:
        try:
            return self._cycle()
        except Exception as e:
            return {"success": False, "error": str(e)}

    def _discover_all_netuids(self) -> List[int]:
        try:
            from tools.tools_subnet import fetch_subnets_live
            rows = fetch_subnets_live.invoke({}) if hasattr(fetch_subnets_live, 'invoke') else fetch_subnets_live()
            ids = sorted({int(r.get("netuid")) for r in rows if r.get("netuid") is not None})
            logger.info(f"Discovered {len(ids)} live netuids")
            return ids
        except Exception as e:
            logger.error(f"Failed to discover netuids: {e}")
            return []

    def _cycle(self) -> Dict[str, Any]:
        tf = os.getenv("ALL_SUBNET_ALERT_TIMEFRAME", "1h")
        res = os.getenv("ALL_SUBNET_ALERT_RES", "1m")
        base = os.getenv("BACKEND_BASE_URL", "http://127.0.0.1:5001").rstrip('/')
        netuids = self._discover_all_netuids()
        if not netuids:
            return {"success": False, "error": "no_netuids"}
        # Try quick returns summary
        try:
            from tools.tools_returns_quick import quick_returns_summary
            payload = {"netuids": netuids, "timeframe": tf, "res_hint": res, "mode": "all", "top_n": self.top_n}
            qr = quick_returns_summary.invoke(payload) if hasattr(quick_returns_summary,'invoke') else quick_returns_summary(**payload)
            sections = (qr.get("summary",{}) or {}).get("sections", {}) if isinstance(qr, dict) else {}
            # Filter non-list metadata keys to satisfy tool schema (pydantic)
            clean_sections = {k: v for k, v in sections.items() if isinstance(v, list)}
            # Format via alert bridge tool
            from tools.tools_alert_bridge import alert_format_embed
            embed = (
                alert_format_embed.invoke({"title": "All Subnets Price Update (1h)", "sections": clean_sections, "timeframe": tf})
                if hasattr(alert_format_embed,'invoke')
                else alert_format_embed(title="All Subnets Price Update (1h)", sections=clean_sections, timeframe=tf)
            )
            if isinstance(embed, dict):
                embed.setdefault("buttons", []).append({"label": "Open Returns", "url": f"{base}/returns?scope=all&timeframe={tf}&res_hint={res}&mode=all&top_n={self.top_n}"})
                # Attach a brief description about netuids count
                embed["description"] = f"Evaluated from {len(netuids)} live subnets"
                self._send_embed(embed)
                logger.info("AllSubnetsAlertService sent returns summary embed")
                return {"success": True, "evaluated": len(netuids), "mode": "returns"}
        except Exception as e:
            logger.warning(f"Returns summary failed, will try live price ranking: {e}")

        # Fallback: live price ranking by current price
        try:
            from tools.tools_subnet import fetch_subnets_live
            rows = fetch_subnets_live.invoke({}) if hasattr(fetch_subnets_live, 'invoke') else fetch_subnets_live()
            top = sorted(rows, key=lambda r: (r.get("price_tao_per_alpha") or 0.0), reverse=True)[: self.top_n]
            # Build fields
            def fmt_top(lst):
                return "\n".join([f"{r.get('netuid')} — {float(r.get('price_tao_per_alpha') or 0):.6f} TAO/α" for r in lst]) or "(none)"
            fields = [
                {"name": f"Top by Price ({self.top_n})", "value": fmt_top(top), "inline": False}
            ]
            embed = {"title": "All Subnets Price Snapshot", "description": f"Now | {len(rows)} subnets", "color": 0x38bdf8, "fields": fields, "buttons": [{"label": "Open Returns", "url": f"{base}/returns?scope=all&timeframe={tf}&res_hint={res}&mode=all&top_n={self.top_n}"}]}
            self._send_embed(embed)
            return {"success": True, "evaluated": len(rows), "mode": "live_price"}
        except Exception as e:
            logger.error(f"Fallback live price ranking failed: {e}")
            return {"success": False, "error": str(e)}

    def _send_embed(self, embed: Dict[str, Any]):
        try:
            if self._discord is not None:
                self._discord.notify_embed(embed, channel_id=self.alert_channel_id)
        except Exception:
            pass
