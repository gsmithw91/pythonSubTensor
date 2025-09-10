#!/usr/bin/env python3
"""
OHLC DB Service

Thin wrapper around tools.tools_ohlc_db to provide a programmatic service interface
for agents and the backend to write/read OHLC data with interval-specific tables.
"""

from __future__ import annotations

from typing import Dict, Any, List, Optional

from config.logging_config import get_logger
ohlc_db_service_logger = get_logger("ohlc_db_service", extra={"service":"ohlc"})

logger = get_logger("ohlc_db_service", extra={"service":"data"})

try:
    from tools.tools_ohlc_db import (
        ohlc_create_schema,
        ohlc_upsert_rows,
        ohlc_import_csvs,
        ohlc_query,
    )
except Exception as e:
    logger.error(f"Failed to import OHLC DB tools: {e}")


class OHLCDBService:
    # Standardized metadata
    name: str = "ohlc_db_service"
    version: str = "0.1.0"
    def __init__(self, db_path: str = "data/market_data.db") -> None:
        self.db_path = db_path

    def init_schema(self, drop_existing: bool = False) -> Dict[str, Any]:
        return ohlc_create_schema.invoke({"db_path": self.db_path, "drop_existing": drop_existing}) if hasattr(ohlc_create_schema, 'invoke') else ohlc_create_schema(self.db_path, drop_existing)

    def import_csvs(self, interval: str, csv_files: List[str]) -> Dict[str, Any]:
        payload = {"db_path": self.db_path, "interval": interval, "csv_files": csv_files}
        return ohlc_import_csvs.invoke(payload) if hasattr(ohlc_import_csvs,'invoke') else ohlc_import_csvs(**payload)

    def upsert(self, interval: str, rows: List[Dict[str, Any]]) -> Dict[str, Any]:
        payload = {"db_path": self.db_path, "interval": interval, "rows": rows}
        return ohlc_upsert_rows.invoke(payload) if hasattr(ohlc_upsert_rows,'invoke') else ohlc_upsert_rows(**payload)

    def query(self, interval: str, netuids: Optional[List[int]] = None, start_unix: Optional[int] = None, end_unix: Optional[int] = None, limit: Optional[int] = 1000) -> Dict[str, Any]:
        payload = {"db_path": self.db_path, "interval": interval, "netuids": netuids, "start_unix": start_unix, "end_unix": end_unix, "limit": limit}
        return ohlc_query.invoke(payload) if hasattr(ohlc_query,'invoke') else ohlc_query(**payload)

    # BaseService-style helpers
    def status(self) -> Dict[str, Any]:
        try:
            # Best-effort: simple query to count rows for an interval if present
            sample_intervals = ["1m", "5m", "15m", "1h", "4h"]
            available = []
            for iv in sample_intervals:
                try:
                    res = self.query(iv, limit=1) or {}
                    if isinstance(res, dict) and (res.get("rows") or res.get("data")):
                        available.append(iv)
                except Exception:
                    continue
            return {
                "db_path": self.db_path,
                "available_intervals": available,
            }
        except Exception:
            return {"db_path": self.db_path}

    def health_check(self) -> Dict[str, Any]:
        try:
            st = self.status()
            status = "ok" if (st.get("available_intervals") is not None) else "degraded"
            return {"status": status, "details": st}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_metrics(self) -> Dict[str, Any]:
        try:
            st = self.status()
            return {"available_intervals_count": len(st.get("available_intervals", []))}
        except Exception:
            return {}
