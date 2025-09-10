"""
Backtest DB Helper

Tables:
- backtest_jobs: id TEXT PRIMARY KEY, type TEXT, params_json TEXT, status TEXT,
                 progress REAL, artifacts_path TEXT, created_at TEXT, updated_at TEXT
- backtest_runs (optional): id TEXT PRIMARY KEY, job_id TEXT, started_at TEXT,
                 finished_at TEXT, status TEXT, metrics_json TEXT

SQLite via services/generic_db_service.py
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from datetime import datetime
import json
import uuid
from pathlib import Path

from services.core.generic_db_service import get_generic_db_service


def _ensure_tables() -> None:
    db = get_generic_db_service()
    db.create_table(
        table="backtest_jobs",
        schema={
            "id": "TEXT PRIMARY KEY",
            "type": "TEXT",
            "params_json": "TEXT",
            "status": "TEXT",
            "progress": "REAL",
            "artifacts_path": "TEXT",
            "created_at": "TEXT",
            "updated_at": "TEXT",
        },
        if_not_exists=True,
    )
    db.create_index("backtest_jobs", ["status", "created_at"], if_not_exists=True)
    db.create_table(
        table="backtest_runs",
        schema={
            "id": "TEXT PRIMARY KEY",
            "job_id": "TEXT",
            "started_at": "TEXT",
            "finished_at": "TEXT",
            "status": "TEXT",
            "metrics_json": "TEXT",
        },
        if_not_exists=True,
    )
    db.create_index("backtest_runs", ["job_id", "started_at"], if_not_exists=True)


def create_job(job_type: str, params: Dict[str, Any], *, artifacts_root: str = "data/backtests") -> Dict[str, Any]:
    _ensure_tables()
    db = get_generic_db_service()
    job_id = str(uuid.uuid4())
    ts = datetime.utcnow().isoformat()
    art_dir = Path(artifacts_root) / job_id
    art_dir.mkdir(parents=True, exist_ok=True)
    row = {
        "id": job_id,
        "type": job_type,
        "params_json": json.dumps(params, ensure_ascii=False),
        "status": "queued",
        "progress": 0.0,
        "artifacts_path": str(art_dir),
        "created_at": ts,
        "updated_at": ts,
    }
    res = db.insert_rows("backtest_jobs", [row])
    ok = bool(res.get("success", True))
    return {"success": ok, "job": row}


def update_job(job_id: str, **fields: Any) -> Dict[str, Any]:
    _ensure_tables()
    db = get_generic_db_service()
    if not fields:
        return {"success": False, "error": "no fields"}
    fields["updated_at"] = datetime.utcnow().isoformat()
    cols = list(fields.keys())
    sql = f"UPDATE backtest_jobs SET {', '.join([c + '=?' for c in cols])} WHERE id=?"
    params = [fields[c] for c in cols] + [job_id]
    return db.query(sql, params=params) or {"success": False}


def list_jobs(limit: int = 50, status: Optional[str] = None) -> Dict[str, Any]:
    _ensure_tables()
    db = get_generic_db_service()
    sql = "SELECT * FROM backtest_jobs"
    params: List[Any] = []
    if status:
        sql += " WHERE status=?"
        params.append(status)
    sql += " ORDER BY created_at DESC LIMIT ?"
    params.append(int(limit))
    return db.query(sql, params=params) or {"success": False, "rows": []}


def get_job(job_id: str) -> Dict[str, Any]:
    _ensure_tables()
    db = get_generic_db_service()
    sql = "SELECT * FROM backtest_jobs WHERE id=?"
    return db.query(sql, params=[job_id]) or {"success": False}

