#!/usr/bin/env python3
"""
OHLC Minute Collector Service

Collects last-hour 1m OHLC candles for all subnets on a fixed cadence, saves to CSVs,
copies snapshots to `data/servicesnapshots/`, and imports into a SQLite database for
up-to-the-minute analysis and prediction.

Respects API rate limits via tools.api_rate_manager used in tools_subnet.
"""

import time
import threading
import shutil
import os
import sys
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional, Callable
from config.logging_config import get_logger

# Import the new configuration loader
try:
    from config.services_config_loader import (
        get_services_config,
        get_services_config_bool,
        get_services_config_int
    )
except ImportError:
    # Fallback to environment-only if config loader not available
    def get_services_config(key_path, env_var=None, default=None, value_type=str):
        return os.getenv(env_var, default) if env_var else default
    def get_services_config_bool(key_path, env_var=None, default=False):
        val = os.getenv(env_var, str(default))
        return val.lower() in ("1", "true", "yes", "on")
    def get_services_config_int(key_path, env_var=None, default=0):
        return int(os.getenv(env_var, str(default)))

# Module path is managed by server/app_enhanced.py; avoid local sys.path hacks

ohlc_logger = get_logger("ohlc_minute", extra={"service":"ohlc"})
logger = get_logger("ohlc_minute_service", extra={"service":"ohlc"})

# Import tools
from tools.tools_subnet import save_all_subnets_ohlc_data
from tools.tools_database import merge_csv_files_to_database


class OHLCMinuteService:
    # Optional metadata for standardized service reporting
    name: str = "ohlc_minute"
    version: str = "0.1.0"
    def __init__(
        self,
        interval_seconds: int = 3600,
        hours_from_end: int = 1,
        res: str = "1m",
        max_subnet_id: int = 128,
        db_path: str = "data/market_data.db",
        table_name: str = "ohlc_1m",
        snapshot_dir: str = "data/servicesnapshots",
        on_cycle_complete: Optional[Callable[[Dict[str, Any]], None]] = None,
        align_to_hour: bool = True,
        state_file: str = "data/servicesnapshots/ohlc_minute_state.json",
    ):
        self.interval_seconds = interval_seconds
        self.hours_from_end = hours_from_end
        self.resolution = res
        self.max_subnet_id = max_subnet_id
        # Prefer OHLC database path for storing fresh market data
        self.db_path = get_services_config("database.ohlc_db_path", "OHLC_DB_PATH", db_path)
        self.table_name = table_name
        self.snapshot_dir = snapshot_dir
        self._is_running = False
        self._thread: threading.Thread | None = None
        self._on_cycle_complete = on_cycle_complete
        self.align_to_hour = align_to_hour
        self.state_file = state_file
        self._exec_lock = threading.Lock()
        self._executing = False
        self.stats: Dict[str, Any] = {
            "start_time": None,
            "last_cycle": None,
            "cycles": 0,
            "total_files": 0,
            "total_rows": 0,
            "last_message": "",
            "last_imported_rows": 0,
        }

    def run_cycle(self) -> Dict[str, Any]:
        """Run one collection + import cycle."""
        # Prevent concurrent executions
        if not self._exec_lock.acquire(blocking=False):
            return {"success": False, "error": "OHLC cycle already running"}
        self._executing = True
        logger.info(
            f"Starting OHLC collection: {self.resolution} for last {self.hours_from_end}h across 1..{self.max_subnet_id}"
        )
        # Call tool function (supports LangChain Tool via .invoke)
        params = {
            "hours_from_end": self.hours_from_end,
            "res": self.resolution,
            "max_subnet_id": self.max_subnet_id,
            "filename_prefix": "minute",
            "batch_size": 20,
            "enable_retry_logic": True,
        }
        try:
            # Direct function call since LangChain decorator was removed
            collect = save_all_subnets_ohlc_data(**params)  # type: ignore[misc]
            if not collect.get("success"):
                msg = collect.get("error") or "Unknown collection error"
                logger.error(f"Collection failed: {msg}")
                self.stats["last_message"] = f"Collection failed: {msg}"
                return {"success": False, "error": msg}

            file_paths: List[str] = collect.get("collection_summary", {}).get("file_paths", [])
            total_rows = collect.get("total_rows_collected", 0)
            logger.info(f"Collected {len(file_paths)} files, {total_rows} rows")

            # Ensure snapshot directory exists and copy files for this cycle
            imported_rows = 0
            try:
                ts = datetime.now().strftime("%Y%m%d_%H%M%S")
                snap_base = Path(self.snapshot_dir)
                snap_base.mkdir(parents=True, exist_ok=True)
                snap_dir = snap_base / f"ohlc_minute_{ts}"
                snap_dir.mkdir(parents=True, exist_ok=True)
                for fp in file_paths:
                    try:
                        shutil.copy2(fp, snap_dir / Path(fp).name)
                    except Exception as copy_err:
                        logger.warning(f"Failed to copy {fp} to snapshot dir: {copy_err}")
            except Exception as dir_err:
                logger.warning(f"Snapshot directory preparation failed: {dir_err}")

            if file_paths:
                # Prefer structured OHLC DB import if enabled
                use_structured = get_services_config_bool("services.ohlc_db_ingest.enabled", "OHLC_DB_INGEST", True)
                if use_structured:
                    try:
                        from tools.tools_ohlc_db import ohlc_create_schema, ohlc_import_csvs
                        # Ensure schema exists (idempotent)
                        _ = ohlc_create_schema.invoke({"db_path": self.db_path, "drop_existing": False}) if hasattr(ohlc_create_schema,'invoke') else ohlc_create_schema(self.db_path, False)
                        imp = ohlc_import_csvs.invoke({"db_path": self.db_path, "interval": "1m", "csv_files": file_paths}) if hasattr(ohlc_import_csvs,'invoke') else ohlc_import_csvs(self.db_path, "1m", file_paths)
                        if imp.get("success"):
                            imported_rows = int(imp.get("inserted", 0))
                            logger.info(f"Structured import: {imported_rows} rows -> {self.db_path}:{self.table_name}")
                        else:
                            logger.error(f"Structured import failed: {imp.get('error')}")
                    except Exception as e:
                        logger.error(f"Structured OHLC DB import error, falling back: {e}")
                        use_structured = False

                if not use_structured:
                    # Legacy: merge CSVs into a single table (less structured)
                    merge_params = {
                        "csv_files": file_paths,
                        "db_path": self.db_path,
                        "table_name": self.table_name,
                        "merge_strategy": "append",
                    }
                    try:
                        if hasattr(merge_csv_files_to_database, "invoke"):
                            merge_res = merge_csv_files_to_database.invoke(merge_params)  # type: ignore[attr-defined]
                        else:
                            merge_res = merge_csv_files_to_database(**merge_params)  # type: ignore[misc]
                    except TypeError:
                        merge_res = merge_csv_files_to_database(merge_params)  # type: ignore[misc]
                    if merge_res.get("success"):
                        imported_rows = merge_res.get("total_rows", 0)
                        logger.info(
                            f"Imported {imported_rows} rows into {self.db_path}:{self.table_name}"
                        )
                    else:
                        logger.error(f"DB import failed: {merge_res.get('error')}")

            now = datetime.now().isoformat()
            self.stats.update(
                {
                    "last_cycle": now,
                    "cycles": self.stats.get("cycles", 0) + 1,
                    "total_files": self.stats.get("total_files", 0) + len(file_paths),
                    "total_rows": self.stats.get("total_rows", 0) + total_rows,
                    "last_imported_rows": imported_rows,
                    "last_message": collect.get("message", "done"),
                }
            )
            summary = {
                "success": True,
                "files": len(file_paths),
                "rows": total_rows,
                "imported_rows": imported_rows,
                "snapshot_dir": str(self.snapshot_dir),
            }

            # Optional callback to external notifiers (e.g., Discord bot)
            try:
                if self._on_cycle_complete:
                    self._on_cycle_complete(summary)
            except Exception as e:
                logger.warning(f"on_cycle_complete callback failed: {e}")

            return summary
        finally:
            self._executing = False
            try:
                self._exec_lock.release()
            except Exception:
                pass

    def _loop(self):
        self._is_running = True
        self.stats["start_time"] = datetime.now().isoformat()
        logger.info(
            f"OHLCMinuteService loop started (interval {self.interval_seconds}s)."
        )
        try:
            next_run = self._compute_initial_next_run()
            while self._is_running:
                now = datetime.now()
                if now < next_run:
                    time.sleep(min(5, max(0.0, (next_run - now).total_seconds())))
                    continue
                if self.align_to_hour and self._already_ran_this_hour(now):
                    next_run = self._ceil_to_next_hour(now)
                    continue
                self.run_cycle()
                self._save_last_run(datetime.now())
                next_run = self._ceil_to_next_hour(datetime.now()) if self.align_to_hour else (datetime.now() + timedelta(seconds=self.interval_seconds))
        except Exception as e:
            logger.exception(f"Service loop error: {e}")
        finally:
            self._is_running = False
            logger.info("OHLCMinuteService loop stopped.")

    def _ceil_to_next_hour(self, ref: datetime) -> datetime:
        return ref.replace(minute=0, second=0, microsecond=0) + timedelta(hours=1)

    def _already_ran_this_hour(self, ref: datetime) -> bool:
        try:
            state = self._load_state()
            last_iso = state.get("last_run")
            if not last_iso:
                return False
            last_dt = datetime.fromisoformat(last_iso)
            return last_dt.replace(minute=0, second=0, microsecond=0) == ref.replace(minute=0, second=0, microsecond=0)
        except Exception:
            return False

    def _compute_initial_next_run(self) -> datetime:
        now = datetime.now()
        if not self.align_to_hour:
            return now
        if self._already_ran_this_hour(now):
            return self._ceil_to_next_hour(now)
        current_hour_start = now.replace(minute=0, second=0, microsecond=0)
        if now <= current_hour_start + timedelta(seconds=5):
            return now
        return self._ceil_to_next_hour(now)

    def _load_state(self) -> Dict[str, Any]:
        try:
            p = Path(self.state_file)
            if p.exists():
                with open(p, 'r') as f:
                    return json.load(f)
        except Exception:
            pass
        return {}

    def _save_last_run(self, when: datetime) -> None:
        try:
            p = Path(self.state_file)
            p.parent.mkdir(parents=True, exist_ok=True)
            with open(p, 'w') as f:
                json.dump({"last_run": when.isoformat()}, f)
        except Exception as e:
            logger.warning(f"Failed to save state file '{self.state_file}': {e}")

    def start(self) -> bool:
        if self._is_running:
            return False
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()
        return True

    def stop(self) -> bool:
        if not self._is_running:
            return False
        self._is_running = False
        return True

    def status(self) -> Dict[str, Any]:
        return {
            "running": self._is_running,
            "executing": self._executing,
            "interval_seconds": self.interval_seconds,
            "hours_from_end": self.hours_from_end,
            "resolution": self.resolution,
            "max_subnet_id": self.max_subnet_id,
            "db_path": self.db_path,
            "table_name": self.table_name,
            "snapshot_dir": self.snapshot_dir,
            "stats": self.stats,
        }

    # New standardized health and metrics methods
    def health_check(self) -> Dict[str, Any]:
        try:
            status = "ok" if self._is_running else "degraded"
            details = {
                "executing": self._executing,
                "last_cycle": self.stats.get("last_cycle"),
                "cycles": self.stats.get("cycles", 0),
            }
            return {"status": status, "details": details}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_metrics(self) -> Dict[str, Any]:
        try:
            return {
                "cycles_total": int(self.stats.get("cycles", 0)),
                "rows_total": int(self.stats.get("total_rows", 0)),
                "files_total": int(self.stats.get("total_files", 0)),
                "last_imported_rows": int(self.stats.get("last_imported_rows", 0)),
            }
        except Exception:
            return {}


if __name__ == "__main__":
    svc = OHLCMinuteService()
    svc.start()
    try:
        while True:
            time.sleep(5)
    except KeyboardInterrupt:
        svc.stop()
