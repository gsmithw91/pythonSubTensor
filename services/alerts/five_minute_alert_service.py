#!/usr/bin/env python3
"""
Five-Minute Alert Service

Targets netuids in the 5m alert tier and posts a unified summary every N seconds (default 300s).
Uses live subnet prices and highlights buy/sell signals with color-shifted embeds.
"""

from __future__ import annotations

import os
import threading
import time
from typing import Dict, Any, List, Optional

from config.logging_config import get_logger
five_min_alerts_logger = get_logger("five_minute_alert_service", extra={"service":"alerts"})
from logs.logger import setup_logger

logger = setup_logger("five_minute_alert", "logs/five_minute_alert.log")


class FiveMinuteAlertService:
    # Standardized metadata
    name: str = "five_minute_alert"
    version: str = "0.1.0"
    def __init__(self,
                 interval_seconds: int = 300,
                 alert_channel_id: Optional[int] = None,
                 orchestrator=None,
                 discord_service=None,
                 ) -> None:
        self.interval_seconds = max(60, int(interval_seconds))
        self.alert_channel_id = alert_channel_id
        self._orchestrator = orchestrator
        self._discord = discord_service
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._state: Dict[str, Any] = {"last": {}}

    # Lifecycle
    def start(self) -> bool:
        if self._running:
            return False
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        logger.info(f"FiveMinuteAlertService started (interval {self.interval_seconds}s)")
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
            "alert_channel_id": self.alert_channel_id,
            "last_seen_count": len((self._state or {}).get("last", {})),
        }

    # BaseService-compatible helpers
    def health_check(self) -> Dict[str, Any]:
        try:
            st = self.status()
            return {"status": "ok" if st.get("running") else "degraded", "details": st}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_metrics(self) -> Dict[str, Any]:
        try:
            return {
                "tracked_assets": int(len((self._state or {}).get("last", {}))),
            }
        except Exception:
            return {}

    def run_cycle_now(self) -> Dict[str, Any]:
        try:
            return self._cycle()
        except Exception as e:
            return {"success": False, "error": str(e)}

    # Internals
    def _run_loop(self):
        while self._running:
            t0 = time.time()
            try:
                self._cycle()
            except Exception as e:
                logger.exception("FiveMinuteAlertService cycle failed: %s", e)
            dt = time.time() - t0
            time.sleep(max(1.0, self.interval_seconds - dt))

    def _get_5m_tier_netuids(self) -> List[int]:
        try:
            from services.alerts.alert_tier_manager import AlertTierManager
            tiers = AlertTierManager().tiers_snapshot()
            return [int(n) for n in tiers.get("5m", [])]
        except Exception as e:
            logger.warning(f"Failed to read tiers: {e}")
            return []

    def _fetch_live_prices(self) -> Dict[int, float]:
        try:
            from tools.tools_subnet import fetch_subnets_live
            rows = fetch_subnets_live.invoke({}) if hasattr(fetch_subnets_live, 'invoke') else fetch_subnets_live()
            out: Dict[int, float] = {}
            for r in rows:
                n = r.get("netuid"); p = r.get("price_tao_per_alpha")
                if n is not None and p is not None:
                    out[int(n)] = float(p)
            return out
        except Exception as e:
            logger.error(f"Live fetch failed: {e}")
            return {}

    def _cycle(self) -> Dict[str, Any]:
        if self._discord is None:
            return {"success": False, "error": "discord_service_unavailable"}
        netuids = self._get_5m_tier_netuids()
        if not netuids:
            return {"success": True, "message": "no_5m_netuids"}
        prices = self._fetch_live_prices()
        if not prices:
            return {"success": False, "error": "no_prices"}

        last = self._state.get("last", {})
        lines: List[str] = []
        buys: List[Dict[str, Any]] = []
        sells: List[Dict[str, Any]] = []
        now_seen: Dict[str, Any] = dict(last)
        # Robust parsing for threshold envs (tolerate inline comments)
        def _pf(name: str, default_val: float) -> float:
            val = os.getenv(name)
            if val is None:
                return default_val
            try:
                token = str(val).strip().split()[0]
                return float(token)
            except Exception:
                return default_val
        thr = _pf("FIVE_MINUTE_ALERT_SIGNAL_PCT", _pf("ALERT_ENTRY_5M_RET_PCT", 3.0))
        for n in netuids:
            cur = prices.get(n)
            if cur is None:
                continue
            prev = last.get(str(n))
            pct = None
            if isinstance(prev, (int, float)) and prev > 0:
                pct = (cur / float(prev) - 1.0) * 100.0
            if pct is None or abs(pct) >= 0.1:  # always show first, tiny threshold later
                lines.append(f"{n:>3}: {cur:.6f} TAO/α{f' ({pct:+.2f}%)' if pct is not None else ''}")
            if pct is not None:
                if pct >= thr:
                    buys.append({"netuid": n, "change_pct": pct})
                elif pct <= -thr:
                    sells.append({"netuid": n, "change_pct": pct})
            now_seen[str(n)] = float(cur)
        self._state["last"] = now_seen

        if not lines:
            return {"success": True, "message": "no_changes"}

        desc = "📈 5m Watchlist Update\n" + "\n".join(lines)
        fields: List[Dict[str, Any]] = []
        if buys:
            top_b = sorted(buys, key=lambda x: x.get("change_pct", 0), reverse=True)[:5]
            fields.append({"name": f"🟢 Buy Signals (≥ {thr:.1f}%)", "value": "\n".join([f"{r['netuid']} {r['change_pct']:+.2f}%" for r in top_b]) or "(none)", "inline": True})
        if sells:
            top_s = sorted(sells, key=lambda x: abs(x.get("change_pct", 0)), reverse=True)[:5]
            fields.append({"name": f"🔴 Sell Watch (≤ -{thr:.1f}%)", "value": "\n".join([f"{r['netuid']} {r['change_pct']:+.2f}%" for r in top_s]) or "(none)", "inline": True})
        fields.append({"name": "Legend", "value": "🟢 Buy ≥ thr | 🔴 Sell ≤ -thr", "inline": False})
        color = 0x22c55e
        if sells:
            color = 0xef4444
        elif buys:
            color = 0x16a34a

        # Add execute hints (slash commands) and critical emphasis
        try:
            suggestions: List[str] = []
            for r in sorted(buys, key=lambda x: x.get("change_pct", 0), reverse=True)[:3]:
                suggestions.append(f"/stake_quote netuid:{int(r['netuid'])} tao_amount:0.5")
            for r in sorted(sells, key=lambda x: abs(x.get("change_pct", 0)), reverse=True)[:3]:
                suggestions.append(f"/unstake_quote netuid:{int(r['netuid'])} alpha_amount:0.250000")
            if suggestions:
                fields.append({"name": "Try", "value": "\n".join(suggestions), "inline": False})
            # Critical styling if any abs(Δ%) >= threshold
            crit_thr = float(os.getenv("FIVE_MINUTE_CRITICAL_PCT", 7.0))
            has_critical = any(abs(float(r.get("change_pct", 0.0) or 0.0)) >= crit_thr for r in (buys + sells))
            title = "5-Minute Price Update (watchlist)"
            if has_critical:
                title = f"🚨 CRITICAL 5m Signals"
                color = 0xdc2626
                desc = desc + "\nAct now: consider executing the suggested trades."
        except Exception:
            title = "5-Minute Price Update (watchlist)"

        # Buttons to Returns/Stake
        try:
            from tools.url_utils import build_url, normalize_base
            base = normalize_base(os.getenv("BACKEND_BASE_URL"), "http://127.0.0.1:5001")
            tf = os.getenv("PRICE_ALERT_ANALYSIS_TIMEFRAME", "1h"); res = os.getenv("PRICE_ALERT_ANALYSIS_RES", "1m")
            buttons = [{"label": "Open Returns", "url": build_url(base, "/returns", {"scope": "all", "timeframe": tf, "res_hint": res, "mode": "all", "top_n": 10})}]
            # Add Stake UI prefill for top candidate
            try:
                preferred = None
                if buys:
                    preferred = int(sorted(buys, key=lambda x: x.get("change_pct", 0), reverse=True)[0]["netuid"])
                elif sells:
                    preferred = int(sorted(sells, key=lambda x: abs(x.get("change_pct", 0)), reverse=True)[0]["netuid"])
                if preferred is not None:
                    base_ui = normalize_base(os.getenv("FRONTEND_BASE_URL") or base.replace(":5001", ":3000"))
                    buttons.append({"label": "Stake UI", "url": f"{base_ui}?netuid={preferred}&prefill=stake&tao=0.5"})
            except Exception:
                pass
        except Exception:
            buttons = []

        embed = {"title": title, "description": desc, "color": color, "fields": fields, "buttons": buttons}
        try:
            # mark embed as critical for mentions when configured
            if title.startswith("🚨"):
                embed["critical"] = True
            self._discord.notify_embed(embed, channel_id=self.alert_channel_id)
        except Exception:
            self._discord.notify_message(desc, channel_id=self.alert_channel_id)
        logger.info("5m alert sent for %d netuids", len(lines))
        return {"success": True, "notified": len(lines)}
