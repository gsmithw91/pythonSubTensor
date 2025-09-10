"""
Backtests DB Helpers

Table: backtests
Columns:
  id INTEGER PRIMARY KEY AUTOINCREMENT
  ts TEXT (ISO8601)
  strategy_name TEXT
  params_json TEXT
  metrics_json TEXT
  artifacts_paths TEXT
  status TEXT  -- success|failed
Indexes: (ts), (strategy_name)
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from datetime import datetime
import json

from services.core.generic_db_service import get_generic_db_service


def _ensure_tables() -> None:
    db = get_generic_db_service()
    db.create_table(
        table="backtests",
        schema={
            "id": "INTEGER PRIMARY KEY AUTOINCREMENT",
            "ts": "TEXT",
            "strategy_name": "TEXT",
            "params_json": "TEXT",
            "metrics_json": "TEXT",
            "artifacts_paths": "TEXT",
            "status": "TEXT",
        },
        if_not_exists=True,
    )
    db.create_index("backtests", ["ts"], if_not_exists=True)
    db.create_index("backtests", ["strategy_name"], if_not_exists=True)


def insert_backtest(*, strategy_name: str, params: Dict[str, Any], metrics: Dict[str, Any], artifacts: List[str], status: str = "success") -> Dict[str, Any]:
    _ensure_tables()
    db = get_generic_db_service()
    ts = datetime.utcnow().isoformat()
    row = {
        "ts": ts,
        "strategy_name": strategy_name,
        "params_json": json.dumps(params, ensure_ascii=False),
        "metrics_json": json.dumps(metrics, ensure_ascii=False),
        "artifacts_paths": json.dumps(artifacts, ensure_ascii=False),
        "status": status,
    }
    res = db.insert_rows("backtests", [row]) or {}
    return {"success": bool(res.get("success", True)), "row": row}


def list_recent_backtests(limit: int = 20) -> Dict[str, Any]:
    _ensure_tables()
    db = get_generic_db_service()
    sql = "SELECT * FROM backtests ORDER BY id DESC LIMIT ?"
    return db.query(sql, params=[int(limit)]) or {"success": False, "rows": []}


def get_backtest(backtest_id: int) -> Dict[str, Any]:
    _ensure_tables()
    db = get_generic_db_service()
    sql = "SELECT * FROM backtests WHERE id=?"
    return db.query(sql, params=[int(backtest_id)]) or {"success": False, "rows": []}

