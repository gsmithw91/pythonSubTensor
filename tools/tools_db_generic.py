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
def db_create_table(db_path: str, table_name: str, schema: Dict[str, str], primary_key: Optional[List[str]] = None, if_not_exists: bool = True) -> Dict[str, Any]:
    """Create a table with an optional composite primary key.

    schema example: {"id": "INTEGER", "name": "TEXT", "ts": "INTEGER"}
    primary_key: ["id","ts"]
    """
    try:
        _ensure_dir(db_path)
        t = _sanitize_identifier(table_name)
        cols = []
        for k, v in schema.items():
            cols.append(f"{_sanitize_identifier(k)} {v}")
        pk = f", PRIMARY KEY ({', '.join(_sanitize_identifier(c) for c in primary_key)})" if primary_key else ""
        ine = "IF NOT EXISTS " if if_not_exists else ""
        with sqlite3.connect(db_path) as conn:
            conn.execute(f"CREATE TABLE {ine}{t} ({', '.join(cols)}{pk})")
        return {"success": True, "table": t, "database": db_path}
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
