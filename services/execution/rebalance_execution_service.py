#!/usr/bin/env python3
"""
Rebalance Execution Service

Optionally executes portfolio rebalancing on an interval based on stored
targets and rules. This is distinct from the alerting service and can be
enabled/disabled independently via environment variables.

Env controls (defaults in parentheses):
- ENABLE_REBALANCE_EXECUTION_SERVICE (0)
- REBALANCE_EXECUTION_INTERVAL_SECONDS (1800)
"""

from __future__ import annotations

import os
import threading
import time
from datetime import datetime
from typing import Any, Dict, Optional

from config.logging_config import get_logger

rebalance_exec_logger = get_logger("rebalance_exec_service", extra={"service": "rebalance"})


class RebalanceExecutionService:
    # Standardized metadata
    name: str = "rebalance_execution_service"
    version: str = "0.1.0"
    def __init__(self, interval_seconds: int = 1800) -> None:
        self.interval_seconds = max(60, int(interval_seconds))
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self.stats: Dict[str, Any] = {
            "start_time": None,
            "last_cycle": None,
            "cycles": 0,
            "last_status": None,
            "last_execute": None,
        }

    def start(self) -> bool:
        if self._running:
            return False
        self._running = True
        self.stats["start_time"] = datetime.now().isoformat()
        self._thread = threading.Thread(target=self._loop, name="RebalanceExecutionLoop", daemon=True)
        self._thread.start()
        rebalance_exec_logger.info(f"RebalanceExecutionService started (interval {self.interval_seconds}s)")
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
            "stats": self.stats,
        }

    # BaseService-compatible helpers
    def health_check(self) -> Dict[str, Any]:
        try:
            st = self.status()
            # OK if running; degraded otherwise (still fine if disabled)
            return {"status": "ok" if st.get("running") else "degraded", "details": st}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_metrics(self) -> Dict[str, Any]:
        try:
            s = self.stats or {}
            return {
                "cycles": int(s.get("cycles", 0) or 0),
                "executed_last_cycle": bool((s.get("last_execute") or {}).get("executed", False)),
            }
        except Exception:
            return {}

    # ---- Config accessors for hot-apply ----
    def get_config(self) -> Dict[str, Any]:
        try:
            return {
                "interval_seconds": int(self.interval_seconds),
            }
        except Exception:
            return {"interval_seconds": int(self.interval_seconds or 1800)}

    def update_config(self, cfg: Dict[str, Any]) -> Dict[str, Any]:
        try:
            if cfg is None:
                cfg = {}
            if "interval_seconds" in cfg:
                try:
                    self.interval_seconds = max(60, int(cfg["interval_seconds"]))
                except Exception:
                    pass
            return {"success": True, "config": self.get_config()}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def run_now(self, override_execute: Optional[bool] = None, override_dry_run: Optional[bool] = None) -> Dict[str, Any]:
        try:
            # _cycle now increments cycles itself; just pass through and mark manual
            result = self._cycle(override_execute=override_execute, override_dry_run=override_dry_run)
            try:
                self.stats["last_execute"] = {"executed": bool((result or {}).get("executed", False)), "manual": True}
                # Defensive bump in case cycle was locked by background thread
                if not result or (result.get("success") is False and result.get("error") == "cycle_locked"):
                    prev = int(self.stats.get("cycles", 0) or 0)
                    self.stats["cycles"] = prev + 1
                    self.stats["last_cycle"] = datetime.now().isoformat()
            except Exception:
                pass
            return result
        except Exception as e:
            return {"success": False, "error": str(e)}

    def _loop(self) -> None:
        # small delay to allow server start ordering
        time.sleep(2.0)
        while self._running:
            t0 = time.time()
            try:
                self._cycle()
            except Exception as e:
                rebalance_exec_logger.exception("RebalanceExecutionService cycle failed: %s", e)
            dt = time.time() - t0
            time.sleep(max(1.0, self.interval_seconds - dt))

    def _load_rules(self) -> Dict[str, Any]:
        from tools.tools_database import list_rebalance_rules
        try:
            ret = list_rebalance_rules.invoke({}) if hasattr(list_rebalance_rules, 'invoke') else list_rebalance_rules()
            if isinstance(ret, dict) and ret.get("rules"):
                return ret["rules"][0]
        except Exception:
            pass
        # Defaults (env-driven fallbacks)
        return {
            "drift_threshold_pct": float(os.getenv("REBALANCE_DRIFT_THRESHOLD_PCT", 5.0) or 5.0),
            "min_trade_tao": float(os.getenv("REBALANCE_MIN_TRADE_TAO", 0.05) or 0.05),
            "execute_auto": os.getenv("REBALANCE_EXECUTE_AUTO", "0") in ("1", "true", "True"),
            "dry_run": os.getenv("REBALANCE_DRY_RUN", "1") in ("1", "true", "True"),
        }

    def _cycle(self, override_execute: Optional[bool] = None, override_dry_run: Optional[bool] = None) -> Dict[str, Any]:
        if not self._lock.acquire(blocking=False):
            return {"success": False, "error": "cycle_locked"}
        exec_result: Optional[Dict[str, Any]] = None
        try:
            # 1) Compute current drift status
            from agents.rebalance_agent import rebalance_status as _status, rebalance_now as _now
            status = _status.invoke({}) if hasattr(_status, 'invoke') else _status()
            if not status or not bool(status.get("success", False)):
                self.stats["last_status"] = status
                return {"success": False, "error": "status_failed", "status": status}

            self.stats["last_status"] = status
            rules = self._load_rules()
            execute_auto = bool(rules.get("execute_auto", False)) if override_execute is None else bool(override_execute)
            dry_run = bool(rules.get("dry_run", True)) if override_dry_run is None else bool(override_dry_run)
            threshold = float(rules.get("drift_threshold_pct", 5.0))

            drifts = [d for d in (status.get("drifts") or []) if float(d.get("drift_pct", 0.0)) >= threshold]
            needs = bool(drifts)

            payload: Dict[str, Any] = {
                "success": True,
                "evaluated": len(status.get("drifts") or []),
                "exceeds_threshold": len(drifts),
                "needs_rebalance": needs,
                "rules": rules,
                "executed": False,
                "dry_run": dry_run,
            }

            # 2) Execute if configured and needed
            if needs and execute_auto:
                rebalance_exec_logger.info(
                    f"Auto-executing rebalance (dry_run={dry_run}) for {len(drifts)} drift(s) ≥ {threshold:.2f}%"
                )
                try:
                    exec_result = _now.invoke({"dry_run": dry_run}) if hasattr(_now, 'invoke') else _now(dry_run=dry_run)
                    payload["executed"] = True
                    payload["execute_result"] = exec_result
                except Exception as e:
                    payload["executed"] = False
                    payload["execute_error"] = str(e)

            # 3) Return summary (stats updated in finally)
            return payload
        finally:
            try:
                # Always record a cycle and timestamps, even on failures
                prev = int(self.stats.get("cycles", 0) or 0)
                self.stats["cycles"] = prev + 1
                self.stats["last_cycle"] = datetime.now().isoformat()
                if exec_result is not None:
                    self.stats["last_execute"] = exec_result
                elif "last_execute" not in self.stats:
                    self.stats["last_execute"] = {"executed": False}
                self._lock.release()
            except Exception:
                pass
