"""
Alerts Router DB Helpers

Table: alerts
Columns:
  id INTEGER PRIMARY KEY AUTOINCREMENT
  ts TEXT (ISO8601)
  source TEXT
  severity TEXT  -- info|warning|error|critical
  message TEXT
  payload_json TEXT  -- serialized JSON for context
  delivered_channels TEXT  -- comma-separated channels delivered
  status TEXT  -- pending|delivered|failed
Indexes: (ts), (source, severity)
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from datetime import datetime
import json

from services.core.generic_db_service import get_generic_db_service


def _ensure_tables() -> None:
    db = get_generic_db_service()
    db.create_table(
        table="alerts",
        schema={
            "id": "INTEGER PRIMARY KEY AUTOINCREMENT",
            "ts": "TEXT",
            "source": "TEXT",
            "severity": "TEXT",
            "message": "TEXT",
            "payload_json": "TEXT",
            "delivered_channels": "TEXT",
            "status": "TEXT",
        },
        if_not_exists=True,
    )
    db.create_index("alerts", ["ts"], if_not_exists=True)
    db.create_index("alerts", ["source", "severity"], if_not_exists=True)


def log_alert(*, source: str, severity: str, message: str, payload: Optional[Dict[str, Any]] = None, status: str = "pending") -> Dict[str, Any]:
    _ensure_tables()
    db = get_generic_db_service()
    ts = datetime.utcnow().isoformat()
    row = {
        "ts": ts,
        "source": source,
        "severity": severity,
        "message": message,
        "payload_json": json.dumps(payload or {}, ensure_ascii=False),
        "delivered_channels": None,
        "status": status,
    }
    res = db.insert_rows("alerts", [row]) or {}
    return {"success": bool(res.get("success", True)), "row": row}


def update_delivery(alert_id: int, *, channels: Optional[List[str]] = None, status: Optional[str] = None) -> Dict[str, Any]:
    _ensure_tables()
    db = get_generic_db_service()
    ch = ",".join(channels) if channels else None
    sql = "UPDATE alerts SET delivered_channels=COALESCE(?, delivered_channels), status=COALESCE(?, status) WHERE id=?"
    return db.query(sql, params=[ch, status, int(alert_id)]) or {"success": False}


def list_recent_alerts(limit: int = 50, source: Optional[str] = None, severity: Optional[str] = None) -> Dict[str, Any]:
    _ensure_tables()
    db = get_generic_db_service()
    sql = "SELECT * FROM alerts"
    params: List[Any] = []
    where = []
    if source:
        where.append("source=?")
        params.append(source)
    if severity:
        where.append("severity=?")
        params.append(severity)
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY id DESC LIMIT ?"
    params.append(int(limit))
    return db.query(sql, params=params) or {"success": False, "rows": []}

