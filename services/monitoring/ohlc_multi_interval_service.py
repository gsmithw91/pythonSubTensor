#!/usr/bin/env python3
"""
OHLC Multi-Interval Scheduler Service

Maintains up-to-date OHLC data in the OHLC database by:
- Every 15 minutes: upserting 15m candles for subnets you have stake in
- Every hour: upserting 1h candles for all discovered subnets

Uses direct DB upsert tools (no CSV), honoring YAML/env database paths.

Env/Config (via services_config_loader with env fallbacks):
- STAKED_INTERVAL_SECONDS (default 900)
- ALL_INTERVAL_SECONDS (default 3600)
- STAKED_HOURS_FROM_END (default 24)
- ALL_HOURS_FROM_END (default 48)
- OHLC_DB_PATH (default data/market_data.db)
"""

from __future__ import annotations

import os
import threading
import time
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional

from config.logging_config import get_logger
logger = get_logger("ohlc_multi_interval", extra={"service": "ohlc"})

try:
    from config.services_config_loader import (
        get_services_config,
        get_services_config_int,
    )
except Exception:
    def get_services_config(key_path, env_var=None, default=None, value_type=str):
        return os.getenv(env_var, default) if env_var else default
    def get_services_config_int(key_path, env_var=None, default=0):
        try:
            return int(os.getenv(env_var, str(default)))
        except Exception:
            return default

from tools.tools_subnet import (
    fetch_subnets_live,
    upsert_multi_subnet_ohlc_last_hours_to_db,
)
from tools.tools_stake_enhanced import get_portfolio_status


class OHLCMultiIntervalService:
    name: str = "ohlc_multi_interval"
    version: str = "0.1.0"

    def __init__(
        self,
        staked_interval_seconds: int = 900,
        all_interval_seconds: int = 3600,
        staked_hours_from_end: int = 24,
        all_hours_from_end: int = 48,
        res_staked: str = "15m",
        res_all: str = "1h",
        db_path: Optional[str] = None,
    ) -> None:
        self.staked_interval_seconds = max(300, int(staked_interval_seconds))
        self.all_interval_seconds = max(1800, int(all_interval_seconds))
        self.staked_hours_from_end = max(1, int(staked_hours_from_end))
        self.all_hours_from_end = max(1, int(all_hours_from_end))
        self.res_staked = res_staked
        self.res_all = res_all
        # Prefer YAML -> env -> fallback
        self.db_path = db_path or get_services_config("database.ohlc_db_path", "OHLC_DB_PATH", "data/market_data.db")

        self._running = False
        self._threads: List[threading.Thread] = []
        self._stop_event = threading.Event()
        self._stats: Dict[str, Any] = {
            "staked": {"last_run": None, "last_result": None, "cycles": 0, "last_inserted": 0},
            "all": {"last_run": None, "last_result": None, "cycles": 0, "last_inserted": 0},
        }

    # --------- Scheduling loops ---------
    def _loop_staked(self):
        next_run = datetime.now()
        while not self._stop_event.is_set():
            now = datetime.now()
            if now >= next_run:
                try:
                    self._collect_staked()
                except Exception as e:
                    logger.error(f"staked loop error: {e}")
                next_run = now + timedelta(seconds=self.staked_interval_seconds)
            self._stop_event.wait(5)

    def _loop_all(self):
        # Align to next hour boundary for stability
        now = datetime.now()
        next_run = now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
        while not self._stop_event.is_set():
            now = datetime.now()
            if now >= next_run:
                try:
                    self._collect_all()
                except Exception as e:
                    logger.error(f"all loop error: {e}")
                # schedule next hour
                next_run = now.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)
            self._stop_event.wait(5)

    # --------- Collection implementations ---------
    def _get_staked_netuids(self) -> List[int]:
        try:
            res = get_portfolio_status.invoke({}) if hasattr(get_portfolio_status, 'invoke') else get_portfolio_status()
            positions = res.get("data", {}).get("portfolio", {}).get("positions", []) if isinstance(res, dict) else []
            netuids = {int(p.get("netuid")) for p in positions if p.get("netuid") is not None}
            return sorted(netuids)
        except Exception as e:
            logger.warning(f"get_portfolio_status failed: {e}")
            return []

    def _get_all_netuids(self) -> List[int]:
        try:
            rows = fetch_subnets_live.invoke({}) if hasattr(fetch_subnets_live, 'invoke') else fetch_subnets_live()
            netuids = {int(r.get("netuid")) for r in (rows or []) if r.get("netuid") is not None}
            return sorted(netuids)
        except Exception as e:
            logger.warning(f"fetch_subnets_live failed: {e}")
            return []

    def _collect_staked(self) -> Dict[str, Any]:
        netuids = self._get_staked_netuids()
        if not netuids:
            msg = "no_staked_netuids"
            logger.info(f"15m staked cycle: {msg}")
            self._stats["staked"].update({"last_run": datetime.now().isoformat(), "last_result": msg})
            return {"success": True, "message": msg}
        payload = {
            "netuids": netuids,
            "hours_from_end": self.staked_hours_from_end,
            "res": self.res_staked,
            "db_path": self.db_path,
        }
        logger.info(f"15m staked cycle: upserting {len(netuids)} subnets, last {self.staked_hours_from_end}h")
        res = upsert_multi_subnet_ohlc_last_hours_to_db.invoke(payload) if hasattr(upsert_multi_subnet_ohlc_last_hours_to_db, 'invoke') else upsert_multi_subnet_ohlc_last_hours_to_db(**payload)
        inserted = int(res.get("inserted", 0)) if isinstance(res, dict) else 0
        self._stats["staked"].update({
            "last_run": datetime.now().isoformat(),
            "last_result": res,
            "cycles": int(self._stats["staked"].get("cycles", 0)) + 1,
            "last_inserted": inserted,
        })
        return {"success": bool(res.get("success", True)), **res}

    def _collect_all(self) -> Dict[str, Any]:
        netuids = self._get_all_netuids()
        if not netuids:
            msg = "no_subnets_found"
            logger.info(f"1h all-subnets cycle: {msg}")
            self._stats["all"].update({"last_run": datetime.now().isoformat(), "last_result": msg})
            return {"success": True, "message": msg}
        payload = {
            "netuids": netuids,
            "hours_from_end": self.all_hours_from_end,
            "res": self.res_all,
            "db_path": self.db_path,
        }
        logger.info(f"1h all-subnets cycle: upserting {len(netuids)} subnets, last {self.all_hours_from_end}h")
        res = upsert_multi_subnet_ohlc_last_hours_to_db.invoke(payload) if hasattr(upsert_multi_subnet_ohlc_last_hours_to_db, 'invoke') else upsert_multi_subnet_ohlc_last_hours_to_db(**payload)
        inserted = int(res.get("inserted", 0)) if isinstance(res, dict) else 0
        self._stats["all"].update({
            "last_run": datetime.now().isoformat(),
            "last_result": res,
            "cycles": int(self._stats["all"].get("cycles", 0)) + 1,
            "last_inserted": inserted,
        })
        return {"success": bool(res.get("success", True)), **res}

    # --------- Service interface ---------
    def start(self) -> bool:
        if self._running:
            return False
        self._running = True
        self._stop_event.clear()
        # Initialize threads
        t1 = threading.Thread(target=self._loop_staked, daemon=True, name="OHLCStaked15m")
        t2 = threading.Thread(target=self._loop_all, daemon=True, name="OHLCHourlyAll")
        self._threads = [t1, t2]
        for t in self._threads:
            t.start()
        logger.info("OHLCMultiIntervalService started")
        return True

    def stop(self) -> bool:
        if not self._running:
            return False
        self._running = False
        self._stop_event.set()
        return True

    def status(self) -> Dict[str, Any]:
        return {
            "running": self._running,
            "staked_interval_seconds": self.staked_interval_seconds,
            "all_interval_seconds": self.all_interval_seconds,
            "res_staked": self.res_staked,
            "res_all": self.res_all,
            "db_path": self.db_path,
            "stats": self._stats,
        }

    def health_check(self) -> Dict[str, Any]:
        try:
            status = "ok" if self._running else "degraded"
            return {"status": status, "details": {"staked_cycles": self._stats["staked"].get("cycles", 0), "all_cycles": self._stats["all"].get("cycles", 0)}}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_metrics(self) -> Dict[str, Any]:
        try:
            return {
                "staked_cycles": int(self._stats["staked"].get("cycles", 0)),
                "all_cycles": int(self._stats["all"].get("cycles", 0)),
                "staked_last_inserted": int(self._stats["staked"].get("last_inserted", 0)),
                "all_last_inserted": int(self._stats["all"].get("last_inserted", 0)),
            }
        except Exception:
            return {}


if __name__ == "__main__":
    svc = OHLCMultiIntervalService(
        staked_interval_seconds=get_services_config_int("services.ohlc_multi.staked_interval", "STAKED_INTERVAL_SECONDS", 900),
        all_interval_seconds=get_services_config_int("services.ohlc_multi.all_interval", "ALL_INTERVAL_SECONDS", 3600),
        staked_hours_from_end=get_services_config_int("services.ohlc_multi.staked_hours", "STAKED_HOURS_FROM_END", 24),
        all_hours_from_end=get_services_config_int("services.ohlc_multi.all_hours", "ALL_HOURS_FROM_END", 48),
    )
    svc.start()
    try:
        while True:
            time.sleep(10)
    except KeyboardInterrupt:
        svc.stop()

