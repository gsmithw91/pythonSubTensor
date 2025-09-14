"""
Subnet Docs DB Helpers

Persists subnet documentation metadata and snippets for quick UI tooltips and agent context.

Table: subnet_docs
Columns:
  netuid INTEGER PRIMARY KEY
  source_url TEXT
  title TEXT
  snippet TEXT
  content TEXT        -- optional, truncated if large
  etag TEXT           -- optional HTTP etag/validator
  status TEXT         -- fetched|pending|error
  last_fetched TEXT   -- ISO8601
Indexes: (last_fetched)
"""

from __future__ import annotations

from typing import Any, Dict, Optional
from datetime import datetime

try:
    from services.core.generic_db_service import get_generic_db_service
except Exception:
    # Ensure repo root is on sys.path and retry import
    try:
        import sys
        from pathlib import Path
        root = str(Path(__file__).resolve().parents[1])
        if root not in sys.path:
            sys.path.insert(0, root)
        modname = 'services.core.generic_db_service'
        if modname in sys.modules:
            del sys.modules[modname]
        from services.core.generic_db_service import get_generic_db_service  # type: ignore
    except Exception as _e:  # pragma: no cover
        raise


def _ensure_tables() -> None:
    db = get_generic_db_service()
    db.create_table(
        table="subnet_docs",
        schema={
            "netuid": "INTEGER",
            "source_url": "TEXT",
            "title": "TEXT",
            "snippet": "TEXT",
            "content": "TEXT",
            "etag": "TEXT",
            "status": "TEXT",
            "last_fetched": "TEXT",
        },
        primary_key=["netuid"],
        if_not_exists=True,
    )
    db.create_index("subnet_docs", ["last_fetched"], if_not_exists=True)


def upsert_subnet_doc(
    *,
    netuid: int,
    source_url: Optional[str] = None,
    title: Optional[str] = None,
    snippet: Optional[str] = None,
    content: Optional[str] = None,
    etag: Optional[str] = None,
    status: str = "fetched",
) -> Dict[str, Any]:
    _ensure_tables()
    db = get_generic_db_service()
    ts = datetime.utcnow().isoformat()
    row = {
        "netuid": int(netuid),
        "source_url": source_url,
        "title": title,
        "snippet": (snippet or "")[:2000],
        "content": (content or "")[:20000],
        "etag": etag,
        "status": status,
        "last_fetched": ts,
    }
    res = db.upsert_rows("subnet_docs", [row], key_columns=["netuid"]) or {}
    return {"success": bool(res.get("success", True)), "row": row}


def get_subnet_doc(netuid: int) -> Dict[str, Any]:
    _ensure_tables()
    db = get_generic_db_service()
    sql = "SELECT * FROM subnet_docs WHERE netuid=?"
    return db.query(sql, params=[int(netuid)]) or {"success": False, "rows": []}


def list_recent_subnet_docs(limit: int = 50) -> Dict[str, Any]:
    _ensure_tables()
    db = get_generic_db_service()
    sql = "SELECT * FROM subnet_docs ORDER BY last_fetched DESC LIMIT ?"
    return db.query(sql, params=[int(limit)]) or {"success": False, "rows": []}


def list_missing_subnet_docs(limit: int = 100) -> Dict[str, Any]:
    """Return netuids from subnet_registry with no fetched doc entry (status != 'fetched')."""
    _ensure_tables()
    db = get_generic_db_service()
    sql = (
        "SELECT r.netuid, r.name FROM subnet_registry r "
        "LEFT JOIN subnet_docs d ON d.netuid = r.netuid "
        "WHERE d.status IS NULL OR d.status != 'fetched' "
        "ORDER BY r.netuid LIMIT ?"
    )
    return db.query(sql, params=[int(limit)]) or {"success": False, "rows": []}


def get_subnet_doc_content(netuid: int) -> Dict[str, Any]:
    """Return content field for a single subnet doc (may be large)."""
    _ensure_tables()
    db = get_generic_db_service()
    sql = "SELECT netuid, title, source_url, content, last_fetched, status FROM subnet_docs WHERE netuid=?"
    return db.query(sql, params=[int(netuid)]) or {"success": False, "rows": []}
