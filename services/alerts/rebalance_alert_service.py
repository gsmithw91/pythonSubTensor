#!/usr/bin/env python3
"""
Rebalance Alert Service

Periodically checks drift vs stored rebalance targets and sends actionable alerts.
Optionally executes rebalancing automatically based on rules.
"""

from __future__ import annotations

import os
import threading
import time
from typing import Dict, Any, Optional, List

from config.logging_config import get_logger
rebalance_alerts_logger = get_logger("rebalance_alert_service", extra={"service":"alerts"})


class RebalanceAlertService:
    # Standardized metadata
    name: str = "rebalance_alert"
    version: str = "0.1.0"
    def __init__(self, interval_seconds: int = 1800, alert_channel_id: Optional[int] = None, discord_service=None, orchestrator=None) -> None:
        self.interval_seconds = max(300, int(interval_seconds))
        self.alert_channel_id = alert_channel_id
        self._discord = discord_service
        self._orchestrator = orchestrator
        self._running = False
        self._thread: Optional[threading.Thread] = None

    def start(self) -> bool:
        if self._running:
            return False
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        rebalance_alerts_logger.info(f"RebalanceAlertService started (interval {self.interval_seconds}s)")
        return True

    def stop(self) -> bool:
        if not self._running:
            return False
        self._running = False
        return True

    def status(self) -> Dict[str, Any]:
        return {"running": self._running, "interval_seconds": self.interval_seconds, "alert_channel_id": self.alert_channel_id}

    # BaseService-compatible helpers
    def health_check(self) -> Dict[str, Any]:
        try:
            st = self.status()
            return {"status": "ok" if st.get("running") else "degraded", "details": st}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_metrics(self) -> Dict[str, Any]:
        try:
            # No internal counters; expose interval for observability
            return {"interval_seconds": int(self.interval_seconds)}
        except Exception:
            return {}

    def _run_loop(self):
        while self._running:
            t0 = time.time()
            try:
                self._cycle()
            except Exception as e:
                rebalance_alerts_logger.exception("Rebalance cycle failed: %s", e)
            dt = time.time() - t0
            time.sleep(max(1.0, self.interval_seconds - dt))

    def _load_rules(self) -> Dict[str, Any]:
        from tools.tools_database import list_rebalance_rules
        try:
            ret = list_rebalance_rules.invoke({}) if hasattr(list_rebalance_rules, 'invoke') else list_rebalance_rules()
            if ret.get("rules"):
                return ret["rules"][0]
        except Exception:
            pass
        # Defaults
        return {"drift_threshold_pct": float(os.getenv("REBALANCE_DRIFT_THRESHOLD_PCT", 5.0) or 5.0),
                "min_trade_tao": float(os.getenv("REBALANCE_MIN_TRADE_TAO", 0.05) or 0.05),
                "execute_auto": os.getenv("REBALANCE_EXECUTE_AUTO", "0") in ("1","true","True"),
                "dry_run": os.getenv("REBALANCE_DRY_RUN", "1") in ("1","true","True")}

    def _cycle(self) -> Dict[str, Any]:
        # Compute drifts
        try:
            from agents.rebalance_agent import rebalance_status as _status, rebalance_now as _now
            status = _status.invoke({}) if hasattr(_status, 'invoke') else _status()
            if not status or not status.get("success", False):
                return {"success": False, "error": "status_failed"}
            rules = self._load_rules()
            thr = float(rules.get("drift_threshold_pct", 5.0))
            drifts = [d for d in (status.get("drifts") or []) if float(d.get("drift_pct", 0.0)) >= thr]
            if not drifts:
                return {"success": True, "message": "no_rebalance_needed"}
            # Build embed
            title = "Rebalance Needed"
            desc = f"{len(drifts)} subnet(s) exceed drift ≥ {thr:.1f}%"
            fields = []
            top = drifts[:8]
            fields.append({"name": "Top Drifts", "value": "\n".join([f"{d['netuid']}: {d['current_pct']:.2f}% → {d['target_pct']:.2f}% (Δ {d['drift_pct']:.2f}%)" for d in top])})
            fields.append({"name": "Try", "value": "/agent agent_name:rebalance_agent command:rebalance_now params_json:{\"dry_run\":false}", "inline": False})
            embed = {"title": title, "description": desc, "color": 0x0ea5e9, "fields": fields, "critical": True}
            # Auto-execute if configured
            if bool(rules.get("execute_auto", False)):
                try:
                    res = _now.invoke({"dry_run": bool(rules.get("dry_run", True))}) if hasattr(_now, 'invoke') else _now(dry_run=bool(rules.get("dry_run", True)))
                    embed.setdefault("fields", []).append({"name": "Auto-Execute", "value": f"{('DRY RUN' if rules.get('dry_run', True) else 'LIVE')} • success={res.get('success', False)}"})
                except Exception:
                    pass
            if self._discord is not None:
                self._discord.notify_embed(embed, channel_id=self.alert_channel_id)
            return {"success": True, "drifts": drifts, "rules": rules}
        except Exception as e:
            return {"success": False, "error": str(e)}

