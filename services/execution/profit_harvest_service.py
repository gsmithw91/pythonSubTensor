"""Automated profit-harvest suggestion service."""

from __future__ import annotations

import os
import threading
import time
from datetime import datetime
from typing import Any, Dict, Optional

from config.logging_config import get_logger

try:
    from tools.tool_invoke import call_tool  # type: ignore
except Exception:  # pragma: no cover
    def call_tool(fn, payload):  # type: ignore
        return fn(**payload)


harvest_logger = get_logger("profit_harvest_service", extra={"service": "profit_harvest"})


class ProfitHarvestService:
    """Background helper that periodically prepares profit-harvest dry runs."""

    name: str = "profit_harvest_service"
    version: str = "1.0.0"

    def __init__(
        self,
        interval_seconds: Optional[int] = None,
        default_timeframe: str = "24h",
        default_threshold: float = 0.05,
        default_strategy: str = "risk",
    ) -> None:
        if interval_seconds is None:
            try:
                interval_seconds = int(os.getenv("PROFIT_HARVEST_INTERVAL_SECONDS", "3600"))
            except Exception:
                interval_seconds = 3600
        self.interval_seconds = max(300, int(interval_seconds))
        self.default_timeframe = default_timeframe
        try:
            self.default_threshold = float(os.getenv("PROFIT_HARVEST_DEFAULT_THRESHOLD", default_threshold))
        except Exception:
            self.default_threshold = default_threshold
        self.default_strategy = os.getenv("PROFIT_HARVEST_DEFAULT_STRATEGY", default_strategy)

        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self.stats: Dict[str, Any] = {
            "start_time": None,
            "last_cycle": None,
            "cycles": 0,
            "last_result": None,
            "last_error": None,
            "last_opportunity_summary": None,
            "last_opportunities": None,
        }

    # Lifecycle -----------------------------------------------------------
    def start(self) -> bool:
        if self._running:
            return False
        self._running = True
        self.stats["start_time"] = datetime.utcnow().isoformat()
        self._thread = threading.Thread(target=self._loop, name="ProfitHarvestLoop", daemon=True)
        self._thread.start()
        harvest_logger.info("ProfitHarvestService started (interval %ss)", self.interval_seconds)
        return True

    def stop(self) -> bool:
        if not self._running:
            return False
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5.0)
        return True

    def is_running(self) -> bool:
        return self._running

    # Service metadata ---------------------------------------------------
    def status(self) -> Dict[str, Any]:
        return {
            "running": self._running,
            "interval_seconds": self.interval_seconds,
            "stats": self.stats,
        }

    def health_check(self) -> Dict[str, Any]:
        try:
            return {"status": "ok" if self._running else "degraded", "details": self.status()}
        except Exception as exc:  # pragma: no cover
            return {"status": "error", "message": str(exc)}

    def get_metrics(self) -> Dict[str, Any]:
        try:
            return {
                "cycles": int(self.stats.get("cycles", 0) or 0),
                "last_cycle": self.stats.get("last_cycle"),
            }
        except Exception:
            return {}

    def get_config(self) -> Dict[str, Any]:
        return {
            "interval_seconds": int(self.interval_seconds),
            "default_timeframe": self.default_timeframe,
            "default_threshold": float(self.default_threshold),
            "default_strategy": self.default_strategy,
        }

    def update_config(self, cfg: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        if cfg is None:
            return {"success": True, "config": self.get_config()}
        try:
            if "interval_seconds" in cfg:
                try:
                    self.interval_seconds = max(300, int(cfg["interval_seconds"]))
                except Exception:
                    pass
            if "default_timeframe" in cfg:
                self.default_timeframe = str(cfg["default_timeframe"])
            if "default_threshold" in cfg:
                try:
                    self.default_threshold = float(cfg["default_threshold"])
                except Exception:
                    pass
            if "default_strategy" in cfg:
                self.default_strategy = str(cfg["default_strategy"])
            return {"success": True, "config": self.get_config()}
        except Exception as exc:
            return {"success": False, "error": str(exc)}

    # Core execution -----------------------------------------------------
    def _loop(self) -> None:
        while self._running:
            start = time.time()
            try:
                self._cycle(None)
            except Exception as exc:  # pragma: no cover
                harvest_logger.error("Profit harvest cycle failed: %s", exc)
            elapsed = time.time() - start
            sleep_for = max(30.0, self.interval_seconds - elapsed)
            time.sleep(sleep_for)

    def _cycle(self, override: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        if not self._lock.acquire(blocking=False):
            return {"success": False, "error": "cycle_locked"}
        try:
            payload = {
                "wallet_name": (override or {}).get("wallet_name"),
                "timeframe": (override or {}).get("timeframe", self.default_timeframe),
                "rebalancing_threshold": (override or {}).get("rebalancing_threshold", self.default_threshold),
                "top_n": int((override or {}).get("top_n", 10)),
                "max_candidates": int((override or {}).get("max_candidates", 5)),
                "dry_run": True,
                "redeploy": bool((override or {}).get("redeploy", True)),
                "redeploy_strategy": (override or {}).get("redeploy_strategy", self.default_strategy),
            }
            payload.update({k: v for k, v in (override or {}).items() if k not in payload})

            from tools.tools_stake_enhanced import plan_profit_harvest  # type: ignore
            result = call_tool(plan_profit_harvest, payload)

            self.stats["last_cycle"] = datetime.utcnow().isoformat()
            self.stats["cycles"] = int(self.stats.get("cycles", 0) or 0) + 1
            self.stats["last_result"] = result
            self.stats["last_error"] = None
            opp_plan = result.get("opportunity_plan") if isinstance(result, dict) else None
            if isinstance(opp_plan, dict):
                self.stats["last_opportunity_summary"] = opp_plan.get("summary")
                opps = opp_plan.get("opportunities")
                if isinstance(opps, list):
                    self.stats["last_opportunities"] = opps[:5]
            else:
                self.stats["last_opportunity_summary"] = None
                self.stats["last_opportunities"] = None
            return result
        except Exception as exc:  # pragma: no cover
            self.stats["last_error"] = str(exc)
            self.stats["last_opportunity_summary"] = None
            self.stats["last_opportunities"] = None
            return {"success": False, "error": str(exc)}
        finally:
            try:
                self._lock.release()
            except Exception:
                pass

    # Public API ---------------------------------------------------------
    def run_now(self, **override: Any) -> Dict[str, Any]:
        """Run a profit-harvest cycle immediately (dry-run by default)."""
        override = override or {}
        # Allow override to request execution; default remains dry-run
        if "dry_run" not in override:
            override["dry_run"] = True
        if override.get("dry_run"):
            override["execute"] = False
        return self._cycle(override)

    def suggest_profit_harvest(self, **params: Any) -> Dict[str, Any]:
        """Convenience wrapper to generate a single profit-harvest suggestion."""
        params = params or {}
        params.setdefault("dry_run", True)
        if params.get("dry_run"):
            params["execute"] = False
        from tools.tools_stake_enhanced import plan_profit_harvest  # type: ignore
        return call_tool(plan_profit_harvest, params)
