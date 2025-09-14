"""
Generic Database Tools (SQLite)

Simple, reusable tools for creating tables, upserting rows, basic queries,
and table discovery. Designed for use across services/agents beyond OHLC.
"""

from __future__ import annotations

import os
import sqlite3
from typing import Dict, Any, List, Optional
from logs.logger import setup_logger

try:
    from langchain_core.tools import tool as _lc_tool
except Exception:  # optional dependency
    def _lc_tool(func):
        return func

from config.logging_config import get_logger
db_generic_logger = get_logger("db_generic_tools", extra={"service":"db"})

logger = setup_logger("db_generic", "logs/db_generic.log")


def _ensure_dir(path: str) -> None:
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
    except Exception:
        pass


def _sanitize_identifier(name: str) -> str:
    import re
    safe = re.sub(r"[^A-Za-z0-9_]", "_", str(name or "")).strip("_") or "obj"
    if safe[0].isdigit():
        safe = f"_{safe}"
    return safe[:64]


@_lc_tool
def db_create_table(
    db_path: str,
    table_name: str,
    table_schema: Dict[str, str] | None = None,
    primary_key: Optional[List[str]] = None,
    if_not_exists: bool = True,
    **kwargs,
) -> Dict[str, Any]:
    """Create a table with an optional composite primary key.

    table_schema example: {"id": "INTEGER", "name": "TEXT", "ts": "INTEGER"}
    primary_key: ["id","ts"]

    Notes:
        Backward-compat: also accepts a 'schema' kwarg which is mapped to 'table_schema'.
    """
    try:
        # Backward-compat alias
        if table_schema is None and 'schema' in kwargs and isinstance(kwargs.get('schema'), dict):
            table_schema = kwargs.get('schema')
        if not isinstance(table_schema, dict) or not table_schema:
            return {"success": False, "error": "table_schema required"}
        _ensure_dir(db_path)
        t = _sanitize_identifier(table_name)
        cols = []
        for k, v in table_schema.items():
            cols.append(f"{_sanitize_identifier(k)} {v}")
        pk = f", PRIMARY KEY ({', '.join(_sanitize_identifier(c) for c in primary_key)})" if primary_key else ""
        ine = "IF NOT EXISTS " if if_not_exists else ""
        with sqlite3.connect(db_path) as conn:
            conn.execute(f"CREATE TABLE {ine}{t} ({', '.join(cols)}{pk})")
        return {"success": True, "table": t, "database": db_path, "schema": table_schema}
    except Exception as e:
        return {"success": False, "error": str(e)}


# --- Plain-Python convenience wrappers (direct-call friendly) ---

def db_create_table_py(db_path: str, table_name: str, table_schema: Dict[str, Any], primary_key: Optional[List[str]] = None, if_not_exists: bool = True) -> Dict[str, Any]:
    try:
        payload = {
            "db_path": db_path,
            "table_name": table_name,
            "table_schema": table_schema,
            "primary_key": primary_key,
            "if_not_exists": if_not_exists,
        }
        inv = getattr(db_create_table, 'invoke', None)
        return inv(payload) if callable(inv) else db_create_table(payload)  # type: ignore[misc]
    except Exception as e:
        return {"success": False, "error": str(e)}


def db_upsert_rows_py(db_path: str, table_name: str, rows: List[Dict[str, Any]], key_columns: List[str]) -> Dict[str, Any]:
    try:
        payload = {"db_path": db_path, "table_name": table_name, "rows": rows, "key_columns": key_columns}
        inv = getattr(db_upsert_rows, 'invoke', None)
        return inv(payload) if callable(inv) else db_upsert_rows(payload)  # type: ignore[misc]
    except Exception as e:
        return {"success": False, "error": str(e)}


def db_insert_rows_py(db_path: str, table_name: str, rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    try:
        payload = {"db_path": db_path, "table_name": table_name, "rows": rows}
        inv = getattr(db_insert_rows, 'invoke', None)
        return inv(payload) if callable(inv) else db_insert_rows(payload)  # type: ignore[misc]
    except Exception as e:
        return {"success": False, "error": str(e)}


def db_query_py(db_path: str, sql: str, params: Optional[List[Any]] = None, limit: Optional[int] = None) -> Dict[str, Any]:
    try:
        payload = {"db_path": db_path, "sql": sql, "params": params, "limit": limit}
        inv = getattr(db_query, 'invoke', None)
        return inv(payload) if callable(inv) else db_query(payload)  # type: ignore[misc]
    except Exception as e:
        return {"success": False, "error": str(e)}


def db_list_tables_py(db_path: str) -> Dict[str, Any]:
    try:
        payload = {"db_path": db_path}
        inv = getattr(db_list_tables, 'invoke', None)
        return inv(payload) if callable(inv) else db_list_tables(payload)  # type: ignore[misc]
    except Exception as e:
        return {"success": False, "error": str(e)}


def db_describe_table_py(db_path: str, table_name: str) -> Dict[str, Any]:
    try:
        payload = {"db_path": db_path, "table_name": table_name}
        inv = getattr(db_describe_table, 'invoke', None)
        return inv(payload) if callable(inv) else db_describe_table(payload)  # type: ignore[misc]
    except Exception as e:
        return {"success": False, "error": str(e)}


def db_create_index_py(db_path: str, table_name: str, columns: List[str], unique: bool = False, index_name: Optional[str] = None, if_not_exists: bool = True) -> Dict[str, Any]:
    try:
        payload = {"db_path": db_path, "table_name": table_name, "columns": columns, "unique": unique, "index_name": index_name, "if_not_exists": if_not_exists}
        inv = getattr(db_create_index, 'invoke', None)
        return inv(payload) if callable(inv) else db_create_index(payload)  # type: ignore[misc]
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
def db_upsert_rows(db_path: str, table_name: str, rows: List[Dict[str, Any]], key_columns: List[str]) -> Dict[str, Any]:
    """Upsert rows using ON CONFLICT(key_columns) DO UPDATE. Creates a unique index on key_columns if needed."""
    try:
        if not rows:
            return {"success": True, "upserted": 0}
        t = _sanitize_identifier(table_name)
        keys = list(rows[0].keys())
        if not all(set(keys) == set(r.keys()) for r in rows):
            # normalize columns across rows (missing keys -> None)
            all_keys = set().union(*[set(r.keys()) for r in rows])
            norm = []
            for r in rows:
                norm.append({k: r.get(k) for k in all_keys})
            rows = norm
            keys = list(all_keys)
        key_cols = [k for k in key_columns if k in keys]
        if not key_cols:
            return {"success": False, "error": "key_columns must be present in rows"}
        col_list = ",".join(_sanitize_identifier(c) for c in keys)
        placeholders = ",".join(["?"] * len(keys))
        set_clause = ",".join([f"{_sanitize_identifier(c)}=excluded.{_sanitize_identifier(c)}" for c in keys if c not in key_cols])
        conflict = ",".join(_sanitize_identifier(c) for c in key_cols)
        _ensure_dir(db_path)
        with sqlite3.connect(db_path) as conn:
            # ensure unique index exists for conflict target
            try:
                idx = f"ux_{t}_{'_'.join(key_cols)}"[:60]
                conn.execute(f"CREATE UNIQUE INDEX IF NOT EXISTS {idx} ON {t} ({conflict})")
            except Exception:
                pass
            sql = f"INSERT INTO {t} ({col_list}) VALUES ({placeholders}) ON CONFLICT({conflict}) DO UPDATE SET {set_clause}"
            data = [tuple(r.get(k) for k in keys) for r in rows]
            conn.executemany(sql, data)
            conn.commit()
        return {"success": True, "upserted": len(rows), "table": t}
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
def db_insert_rows(db_path: str, table_name: str, rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Insert rows. Expects homogeneous row schema."""
    try:
        if not rows:
            return {"success": True, "inserted": 0}
        t = _sanitize_identifier(table_name)
        keys = list(rows[0].keys())
        cols = ",".join(_sanitize_identifier(k) for k in keys)
        placeholders = ",".join(["?"] * len(keys))
        data = [tuple(r.get(k) for k in keys) for r in rows]
        _ensure_dir(db_path)
        with sqlite3.connect(db_path) as conn:
            conn.executemany(f"INSERT INTO {t} ({cols}) VALUES ({placeholders})", data)
            conn.commit()
        return {"success": True, "inserted": len(rows), "table": t}
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
def db_query(db_path: str, sql: str, params: Optional[List[Any]] = None, limit: Optional[int] = None) -> Dict[str, Any]:
    """Run a SELECT query with optional params and limit. Rejects non-SELECT."""
    try:
        if not str(sql).strip().lower().startswith("select"):
            return {"success": False, "error": "Only SELECT queries are allowed"}
        q = sql.strip()
        if limit and " limit " not in q.lower():
            q += f" LIMIT {int(limit)}"
        with sqlite3.connect(db_path) as conn:
            cur = conn.cursor()
            cur.execute(q, params or [])
            cols = [d[0] for d in cur.description] if cur.description else []
            rows = cur.fetchall()
        out = [dict(zip(cols, r)) for r in rows]
        return {"success": True, "rows": out, "count": len(out)}
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
def db_list_tables(db_path: str) -> Dict[str, Any]:
    """List tables in the database."""
    try:
        with sqlite3.connect(db_path) as conn:
            cur = conn.cursor()
            cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
            names = [r[0] for r in cur.fetchall()]
        return {"success": True, "tables": names}
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
def db_describe_table(db_path: str, table_name: str) -> Dict[str, Any]:
    """Describe table columns and primary key information."""
    try:
        t = _sanitize_identifier(table_name)
        with sqlite3.connect(db_path) as conn:
            cur = conn.cursor()
            cur.execute(f"PRAGMA table_info({t})")
            cols = cur.fetchall()
            cur.execute(f"PRAGMA index_list({t})")
            idxs = cur.fetchall()
        columns = [
            {"cid": c[0], "name": c[1], "type": c[2], "notnull": c[3], "default": c[4], "pk": c[5]}
            for c in cols
        ]
        indexes = [
            {"name": i[1], "unique": bool(i[2])}
            for i in idxs
        ]
        return {"success": True, "table": t, "columns": columns, "indexes": indexes}
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
def db_create_index(db_path: str, table_name: str, columns: List[str], unique: bool = False, index_name: Optional[str] = None, if_not_exists: bool = True) -> Dict[str, Any]:
    """Create an index on a table. Returns created index name. Columns must exist."""
    try:
        if not columns:
            return {"success": False, "error": "columns required"}
        t = _sanitize_identifier(table_name)
        cols = ", ".join(_sanitize_identifier(c) for c in columns)
        idx = index_name or f"ix_{t}_{'_'.join(_sanitize_identifier(c) for c in columns)}"
        idx = idx[:60]
        ine = "IF NOT EXISTS " if if_not_exists else ""
        uq = "UNIQUE " if unique else ""
        with sqlite3.connect(db_path) as conn:
            conn.execute(f"CREATE {uq}INDEX {ine}{idx} ON {t} ({cols})")
        return {"success": True, "index": idx, "table": t}
    except Exception as e:
        return {"success": False, "error": str(e)}
