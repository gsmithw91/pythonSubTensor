"""
Validator Snapshots DB Helpers

Table: validator_snapshots
Columns:
  id INTEGER PRIMARY KEY AUTOINCREMENT
  ts TEXT
  netuid INTEGER
  uid INTEGER
  hotkey TEXT
  tao REAL
  alpha REAL
  stake_b REAL
  dividends REAL
  incentive REAL
  raw_json TEXT
Indexes: (ts), (netuid, uid)
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from datetime import datetime
import json

from services.core.generic_db_service import get_generic_db_service


def _ensure_tables() -> None:
    db = get_generic_db_service()
    db.create_table(
        table="validator_snapshots",
        schema={
            "id": "INTEGER PRIMARY KEY AUTOINCREMENT",
            "ts": "TEXT",
            "netuid": "INTEGER",
            "uid": "INTEGER",
            "hotkey": "TEXT",
            "tao": "REAL",
            "alpha": "REAL",
            "stake_b": "REAL",
            "dividends": "REAL",
            "incentive": "REAL",
            "raw_json": "TEXT",
        },
        if_not_exists=True,
    )
    db.create_index("validator_snapshots", ["ts"], if_not_exists=True)
    db.create_index("validator_snapshots", ["netuid", "uid"], if_not_exists=True)


def insert_validator_rows(netuid: int, rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    _ensure_tables()
    db = get_generic_db_service()
    ts = datetime.utcnow().isoformat()
    out_rows: List[Dict[str, Any]] = []
    for r in rows or []:
        try:
            uid = int(r.get("UID")) if r.get("UID") is not None else None
        except Exception:
            uid = None
        tao = r.get("Tao (τ)")
        alpha = r.get("Alpha (Ⲃ)")
        stake_b = r.get("Stake (Ⲃ)")
        dividends = r.get("Dividends")
        incentive = r.get("Incentive")
        hotkey = r.get("Hotkey") or None
        out_rows.append({
            "ts": ts,
            "netuid": int(netuid),
            "uid": uid,
            "hotkey": hotkey,
            "tao": float(tao) if tao is not None else None,
            "alpha": float(alpha) if alpha is not None else None,
            "stake_b": float(stake_b) if stake_b is not None else None,
            "dividends": float(dividends) if dividends is not None else None,
            "incentive": float(incentive) if incentive is not None else None,
            "raw_json": json.dumps(r, ensure_ascii=False),
        })
    if not out_rows:
        return {"success": True, "inserted": 0}
    res = db.insert_rows("validator_snapshots", out_rows) or {}
    return {"success": bool(res.get("success", True)), "inserted": len(out_rows)}


def list_recent_validator_rows(netuid: Optional[int] = None, limit: int = 100) -> Dict[str, Any]:
    _ensure_tables()
    db = get_generic_db_service()
    if netuid is not None:
        sql = "SELECT * FROM validator_snapshots WHERE netuid=? ORDER BY id DESC LIMIT ?"
        return db.query(sql, params=[int(netuid), int(limit)]) or {"success": False, "rows": []}
    sql = "SELECT * FROM validator_snapshots ORDER BY id DESC LIMIT ?"
    return db.query(sql, params=[int(limit)]) or {"success": False, "rows": []}

