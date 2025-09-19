#!/usr/bin/env python3
"""
Generic DB Service

Centralized SQLite access with simple helpers used across services/agents.
Provides a single db_path from env: GENERIC_DB_PATH (default: data/system.db).
"""

from __future__ import annotations

import os
from typing import Dict, Any, List, Optional

from config.logging_config import get_logger
generic_db_logger = get_logger("generic_db_service", extra={"service":"db"})

logger = get_logger("generic_db_service", extra={"service":"db"})

try:
    from tools.tools_db_generic import (
        db_create_table,
        db_upsert_rows,
        db_insert_rows,
        db_query,
        db_list_tables,
        db_describe_table,
        db_create_index,
    )
except Exception as e:
    logger.error(f"Failed to import generic DB tools: {e}")


class GenericDBService:
    # Standardized metadata
    name: str = "generic_db_service"
    version: str = "0.1.0"

    def __init__(self, db_path: Optional[str] = None) -> None:
        self.db_path = db_path or os.getenv("GENERIC_DB_PATH") or "data/system.db"

    def list_tables(self) -> Dict[str, Any]:
        return db_list_tables.invoke({"db_path": self.db_path}) if hasattr(db_list_tables,'invoke') else db_list_tables(self.db_path)

    def describe(self, table: str) -> Dict[str, Any]:
        payload = {"db_path": self.db_path, "table_name": table}
        return db_describe_table.invoke(payload) if hasattr(db_describe_table,'invoke') else db_describe_table(**payload)

    def query(self, sql: str, params: Optional[List[Any]] = None, limit: Optional[int] = None) -> Dict[str, Any]:
        payload = {"db_path": self.db_path, "sql": sql, "params": params, "limit": limit}
        return db_query.invoke(payload) if hasattr(db_query,'invoke') else db_query(**payload)

    def create_table(self, table: str, schema: Dict[str, str], primary_key: Optional[List[str]] = None, if_not_exists: bool = True) -> Dict[str, Any]:
        # Prefer the plain-Python wrapper to avoid tooling 'invoke' differences
        try:
            from tools.tools_db_generic import db_create_table_py
            return db_create_table_py(self.db_path, table, schema, primary_key, if_not_exists)
        except Exception:
            payload = {"db_path": self.db_path, "table_name": table, "schema": schema, "primary_key": primary_key, "if_not_exists": if_not_exists}
            return db_create_table.invoke(payload) if hasattr(db_create_table,'invoke') else db_create_table(**payload)

    def insert_rows(self, table: str, rows: List[Dict[str, Any]]) -> Dict[str, Any]:
        payload = {"db_path": self.db_path, "table_name": table, "rows": rows}
        return db_insert_rows.invoke(payload) if hasattr(db_insert_rows,'invoke') else db_insert_rows(**payload)

    def upsert_rows(self, table: str, rows: List[Dict[str, Any]], key_columns: List[str]) -> Dict[str, Any]:
        payload = {"db_path": self.db_path, "table_name": table, "rows": rows, "key_columns": key_columns}
        return db_upsert_rows.invoke(payload) if hasattr(db_upsert_rows,'invoke') else db_upsert_rows(**payload)

    def create_index(self, table: str, columns: List[str], unique: bool = False, index_name: Optional[str] = None, if_not_exists: bool = True) -> Dict[str, Any]:
        payload = {"db_path": self.db_path, "table_name": table, "columns": columns, "unique": unique, "index_name": index_name, "if_not_exists": if_not_exists}
        return db_create_index.invoke(payload) if hasattr(db_create_index,'invoke') else db_create_index(**payload)

    # BaseService-style helpers
    def status(self) -> Dict[str, Any]:
        try:
            table_count = 0
            try:
                lt = self.list_tables() or {}
                if isinstance(lt, dict):
                    rows = lt.get("tables") or lt.get("rows") or []
                    table_count = len(rows) if isinstance(rows, list) else int(lt.get("count", 0) or 0)
            except Exception:
                table_count = 0
            return {
                "db_path": self.db_path,
                "table_count": table_count,
            }
        except Exception:
            return {"db_path": self.db_path}

    def health_check(self) -> Dict[str, Any]:
        try:
            # Consider OK if we can issue a simple list_tables without raising
            st = self.status()
            status = "ok"
            return {"status": status, "details": st}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_metrics(self) -> Dict[str, Any]:
        try:
            st = self.status()
            return {"table_count": int(st.get("table_count", 0))}
        except Exception:
            return {}


# Global singleton accessor
_generic_db_service: Optional[GenericDBService] = None

def get_generic_db_service() -> GenericDBService:
    global _generic_db_service
    if _generic_db_service is None:
        _generic_db_service = GenericDBService()
    return _generic_db_service
