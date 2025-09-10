#!/usr/bin/env python3
"""
Minute Spike Collector Service

Polls the alert tier manager for current 1m-tier netuids and collects
recent 1m OHLC data for those subnets on a short cadence (default 5m).
Runs only when there are active "hot" netuids, and backs off otherwise.

Integrates with tools.orchestrator ohlc_backfill_tool and persists basic stats.
"""

from __future__ import annotations

import os
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable

from config.logging_config import get_logger
minute_spike_logger = get_logger("minute_spike_service", extra={"service":"minute_spike"})
from logs.logger import setup_logger

logger = setup_logger("minute_spike_service", "logs/minute_spike_service.log")


class MinuteSpikeCollectorService:
    # Standardized metadata
    name: str = "minute_spike"
    version: str = "0.1.0"
    def __init__(
        self,
        interval_seconds: int = 300,
        hours_from_end: int = 2,
        res: str = "1m",
        on_cycle_complete: Optional[Callable[[Dict[str, Any]], None]] = None,
        state_path: str = "data/servicesnapshots/minute_spike_state.json",
    ) -> None:
        self.interval_seconds = max(60, int(interval_seconds))
        self.hours_from_end = int(hours_from_end)
        self.resolution = str(res)
        self._on_cycle_complete = on_cycle_complete
        self.state_path = state_path
        Path(self.state_path).parent.mkdir(parents=True, exist_ok=True)
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self.stats: Dict[str, Any] = {
            "start_time": None,
            "last_cycle": None,
            "cycles": 0,
            "last_hot_count": 0,
            "last_netuids": [],
            "last_result": None,
        }

    def start(self) -> bool:
        if self._running:
            return False
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        logger.info(f"MinuteSpikeCollectorService loop started (interval {self.interval_seconds}s)")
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
            "hours_from_end": self.hours_from_end,
            "resolution": self.resolution,
            "stats": self.stats,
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
            s = self.stats or {}
            return {
                "cycles_total": int(s.get("cycles", 0)),
                "last_hot_count": int(s.get("last_hot_count", 0)),
            }
        except Exception:
            return {}

    def run_cycle_now(self) -> Dict[str, Any]:
        try:
            return self._cycle()
        except Exception as e:
            return {"success": False, "error": str(e)}

    def _loop(self):
        # Add startup delay to avoid race condition with Flask server
        startup_delay = 10.0  # Wait 10 seconds for Flask server to be ready
        logger.info(f"MinuteSpikeCollectorService waiting {startup_delay}s for server startup...")
        time.sleep(startup_delay)
        
        while self._running:
            t0 = time.time()
            try:
                self._cycle()
            except Exception as e:
                logger.exception("MinuteSpikeCollectorService cycle failed: %s", e)
            dt = time.time() - t0
            time.sleep(max(1.0, self.interval_seconds - dt))

    def _get_hot_netuids(self) -> List[int]:
        try:
            from services.alerts.alert_tier_manager import AlertTierManager
            mgr = AlertTierManager()
            tiers = mgr.tiers_snapshot()
            return [int(n) for n in tiers.get("1m", [])]
        except Exception as e:
            logger.warning(f"Failed to read tiers: {e}")
            return []

    def _cycle(self) -> Dict[str, Any]:
        if not self._lock.acquire(blocking=False):
            return {"success": False, "error": "cycle_locked"}
        try:
            netuids = self._get_hot_netuids()
            self.stats["last_hot_count"] = len(netuids)
            self.stats["last_netuids"] = netuids
            # Back off if nothing is hot
            if not netuids:
                self.stats["last_cycle"] = datetime.now().isoformat()
                self.stats["last_result"] = {"success": True, "message": "idle_no_hot"}
                return {"success": True, "message": "idle_no_hot"}
            # Execute a focused backfill for hot netuids
            payload = {"hours_from_end": self.hours_from_end, "res": self.resolution, "netuids": netuids}
            logger.info(f"Collecting {self.resolution} OHLC for hot netuids: {netuids}")
            try:
                from tools.tools_services_client import ohlc_backfill_tool
                res = ohlc_backfill_tool.invoke(payload) if hasattr(ohlc_backfill_tool, 'invoke') else ohlc_backfill_tool(**payload)
            except TypeError:
                from tools.tools_services_client import ohlc_backfill_tool
                res = ohlc_backfill_tool(payload)
            ok = bool(res.get("success")) if isinstance(res, dict) else False
            self.stats["last_cycle"] = datetime.now().isoformat()
            self.stats["cycles"] = int(self.stats.get("cycles", 0)) + 1
            self.stats["last_result"] = res
            summary = {"success": ok, "evaluated": len(netuids), "result": res}
            # Optional callback
            try:
                if self._on_cycle_complete:
                    self._on_cycle_complete(summary)
            except Exception:
                pass
            return summary
        finally:
            try:
                self._lock.release()
            except Exception:
                pass
