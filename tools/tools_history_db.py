#!/usr/bin/env python3
"""
History DB Tools

SQLite helpers for persisting and querying wallet and stake history.
Tables:
- wallet_history(address TEXT, network TEXT, ts INTEGER, block INTEGER,
  balance_free REAL, balance_staked REAL, balance_total REAL, source TEXT,
  created_at DATETIME)
- stake_history(coldkey TEXT, hotkey TEXT, netuid INTEGER, ts INTEGER,
  block INTEGER, balance REAL, balance_as_tao REAL, source TEXT,
  created_at DATETIME)

All write operations are idempotent via UNIQUE constraints.
"""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

from langchain_core.tools import tool as _lc_tool  # optional at runtime

from config.logging_config import get_logger

logger = get_logger("tools.history_db", extra={"service": "db.history"})


def _db_path(db_path: Optional[str] = None) -> str:
    path = db_path or os.getenv("GENERIC_DB_PATH") or "data/system.db"
    Path(os.path.dirname(path)).mkdir(parents=True, exist_ok=True)
    return path


@_lc_tool
def history_create_schema(db_path: Optional[str] = None) -> Dict[str, Any]:
    """Create wallet/stake history tables if missing.

    Args:
      db_path: Optional SQLite file path (defaults GENERIC_DB_PATH)
    """
    try:
        dbp = _db_path(db_path)
        with sqlite3.connect(dbp) as conn:
            c = conn.cursor()
            c.execute(
                """
                CREATE TABLE IF NOT EXISTS wallet_history (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  address TEXT NOT NULL,
                  network TEXT DEFAULT 'finney',
                  ts INTEGER NOT NULL,
                  block INTEGER,
                  balance_free REAL,
                  balance_staked REAL,
                  balance_total REAL,
                  source TEXT,
                  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                  UNIQUE(address, network, ts)
                )
                """
            )
            c.execute("CREATE INDEX IF NOT EXISTS idx_wallet_history_addr_ts ON wallet_history(address, ts)")
            c.execute(
                """
                CREATE TABLE IF NOT EXISTS stake_history (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  coldkey TEXT NOT NULL,
                  hotkey TEXT NOT NULL,
                  netuid INTEGER NOT NULL,
                  ts INTEGER NOT NULL,
                  block INTEGER,
                  balance REAL,
                  balance_as_tao REAL,
                  source TEXT,
                  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                  UNIQUE(coldkey, hotkey, netuid, ts)
                )
                """
            )
            c.execute(
                "CREATE INDEX IF NOT EXISTS idx_stake_hist_keys ON stake_history(coldkey, hotkey, netuid, ts)"
            )
            conn.commit()
        return {"success": True, "database": dbp}
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
def wallet_history_upsert_rows(
    rows: List[Dict[str, Any]], db_path: Optional[str] = None
) -> Dict[str, Any]:
    """Upsert wallet history rows.

    Each row: {address, network, ts, block, balance_free, balance_staked, balance_total, source}
    """
    try:
        if not rows:
            return {"success": True, "count": 0}
        dbp = _db_path(db_path)
        with sqlite3.connect(dbp) as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS wallet_history (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  address TEXT NOT NULL,
                  network TEXT DEFAULT 'finney',
                  ts INTEGER NOT NULL,
                  block INTEGER,
                  balance_free REAL,
                  balance_staked REAL,
                  balance_total REAL,
                  source TEXT,
                  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                  UNIQUE(address, network, ts)
                )
                """
            )
            sql = (
                """
                INSERT INTO wallet_history(address, network, ts, block, balance_free, balance_staked, balance_total, source)
                VALUES(?,?,?,?,?,?,?,?)
                ON CONFLICT(address, network, ts) DO UPDATE SET
                  block=excluded.block,
                  balance_free=excluded.balance_free,
                  balance_staked=excluded.balance_staked,
                  balance_total=excluded.balance_total,
                  source=excluded.source
                """
            )
            data = [
                (
                    r.get("address"),
                    r.get("network") or "finney",
                    int(r.get("ts")),
                    r.get("block"),
                    r.get("balance_free"),
                    r.get("balance_staked"),
                    r.get("balance_total"),
                    r.get("source") or "api",
                )
                for r in rows
                if r.get("address") and r.get("ts") is not None
            ]
            conn.executemany(sql, data)
            conn.commit()
        return {"success": True, "count": len(data)}
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
def stake_history_upsert_rows(
    rows: List[Dict[str, Any]], db_path: Optional[str] = None
) -> Dict[str, Any]:
    """Upsert stake history rows.

    Each row: {coldkey, hotkey, netuid, ts, block, balance, balance_as_tao, source}
    """
    try:
        if not rows:
            return {"success": True, "count": 0}
        dbp = _db_path(db_path)
        with sqlite3.connect(dbp) as conn:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS stake_history (
                  id INTEGER PRIMARY KEY AUTOINCREMENT,
                  coldkey TEXT NOT NULL,
                  hotkey TEXT NOT NULL,
                  netuid INTEGER NOT NULL,
                  ts INTEGER NOT NULL,
                  block INTEGER,
                  balance REAL,
                  balance_as_tao REAL,
                  source TEXT,
                  created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                  UNIQUE(coldkey, hotkey, netuid, ts)
                )
                """
            )
            sql = (
                """
                INSERT INTO stake_history(coldkey, hotkey, netuid, ts, block, balance, balance_as_tao, source)
                VALUES(?,?,?,?,?,?,?,?)
                ON CONFLICT(coldkey, hotkey, netuid, ts) DO UPDATE SET
                  block=excluded.block,
                  balance=excluded.balance,
                  balance_as_tao=excluded.balance_as_tao,
                  source=excluded.source
                """
            )
            data = [
                (
                    r.get("coldkey"),
                    r.get("hotkey"),
                    int(r.get("netuid")),
                    int(r.get("ts")),
                    r.get("block"),
                    r.get("balance"),
                    r.get("balance_as_tao"),
                    r.get("source") or "api",
                )
                for r in rows
                if r.get("coldkey") and r.get("hotkey") and r.get("netuid") is not None and r.get("ts") is not None
            ]
            conn.executemany(sql, data)
            conn.commit()
        return {"success": True, "count": len(data)}
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
def wallet_history_query(
    address: str,
    start_ts: Optional[int] = None,
    end_ts: Optional[int] = None,
    limit: int = 1000,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Query wallet history rows for an address within an optional time range."""
    try:
        dbp = _db_path(db_path)
        q = "SELECT address, network, ts, block, balance_free, balance_staked, balance_total, source FROM wallet_history WHERE address=?"
        params: List[Any] = [address]
        if start_ts is not None:
            q += " AND ts >= ?"
            params.append(int(start_ts))
        if end_ts is not None:
            q += " AND ts <= ?"
            params.append(int(end_ts))
        q += " ORDER BY ts ASC LIMIT ?"
        params.append(int(limit))
        with sqlite3.connect(dbp) as conn:
            cur = conn.execute(q, params)
            cols = [d[0] for d in cur.description]
            rows = [dict(zip(cols, r)) for r in cur.fetchall()]
        return {"success": True, "rows": rows, "count": len(rows)}
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
def stake_history_query(
    coldkey: str,
    hotkey: str,
    netuid: int,
    start_ts: Optional[int] = None,
    end_ts: Optional[int] = None,
    limit: int = 2000,
    db_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Query stake history rows for a specific (coldkey, hotkey, netuid)."""
    try:
        dbp = _db_path(db_path)
        q = "SELECT coldkey, hotkey, netuid, ts, block, balance, balance_as_tao, source FROM stake_history WHERE coldkey=? AND hotkey=? AND netuid=?"
        params: List[Any] = [coldkey, hotkey, int(netuid)]
        if start_ts is not None:
            q += " AND ts >= ?"
            params.append(int(start_ts))
        if end_ts is not None:
            q += " AND ts <= ?"
            params.append(int(end_ts))
        q += " ORDER BY ts ASC LIMIT ?"
        params.append(int(limit))
        with sqlite3.connect(dbp) as conn:
            cur = conn.execute(q, params)
            cols = [d[0] for d in cur.description]
            rows = [dict(zip(cols, r)) for r in cur.fetchall()]
        return {"success": True, "rows": rows, "count": len(rows)}
    except Exception as e:
        return {"success": False, "error": str(e)}

