"""
Anomalies DB Helpers

Table: anomalies
Columns:
  id INTEGER PRIMARY KEY AUTOINCREMENT
  ts TEXT
  netuid INTEGER
  type TEXT  -- return_z
  score REAL
  window TEXT  -- e.g., '1h'
  details_json TEXT
Indexes: (ts), (netuid, type)
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from datetime import datetime
import json

from services.core.generic_db_service import get_generic_db_service


def _ensure_tables() -> None:
    db = get_generic_db_service()
    db.create_table(
        table="anomalies",
        schema={
            "id": "INTEGER PRIMARY KEY AUTOINCREMENT",
            "ts": "TEXT",
            "netuid": "INTEGER",
            "type": "TEXT",
            "score": "REAL",
            "window": "TEXT",
            "details_json": "TEXT",
        },
        if_not_exists=True,
    )
    db.create_index("anomalies", ["ts"], if_not_exists=True)
    db.create_index("anomalies", ["netuid", "type"], if_not_exists=True)


def insert_anomaly(*, netuid: int, type: str, score: float, window: str, details: Dict[str, Any]) -> Dict[str, Any]:
    _ensure_tables()
    db = get_generic_db_service()
    row = {
        "ts": datetime.utcnow().isoformat(),
        "netuid": int(netuid),
        "type": type,
        "score": float(score),
        "window": window,
        "details_json": json.dumps(details, ensure_ascii=False),
    }
    res = db.insert_rows("anomalies", [row]) or {}
    return {"success": bool(res.get("success", True)), "row": row}


def list_recent_anomalies(limit: int = 50) -> Dict[str, Any]:
    _ensure_tables()
    db = get_generic_db_service()
    sql = "SELECT * FROM anomalies ORDER BY id DESC LIMIT ?"
    return db.query(sql, params=[int(limit)]) or {"success": False, "rows": []}

