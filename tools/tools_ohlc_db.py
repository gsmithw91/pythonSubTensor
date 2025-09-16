"""
OHLC Database Tools

SQLite-backed helpers for structured OHLC storage with per-interval tables.
Intervals supported: 1m, 5m, 15m, 1h, 1d.
"""

from __future__ import annotations

import os
import re
import sqlite3
from typing import Dict, Any, List, Optional, Iterable

import pandas as pd

# Always keep these functions directly callable in tests and scripts.
def _lc_tool(func):
    return func

from config.logging_config import get_logger
from logs.logger import setup_logger
ohlc_db_tools_logger = get_logger("ohlc_db_tools", extra={"service":"ohlc"})

logger = setup_logger("ohlc_db", "logs/ohlc_db.log")


def _sanitize_interval(interval: str) -> str:
    m = str(interval or "").strip().lower()
    mapping = {
        "1m": "ohlc_1m",
        "5m": "ohlc_5m",
        "15m": "ohlc_15m",
        "1h": "ohlc_1h",
        "1hr": "ohlc_1h",
        "1d": "ohlc_1d",
        "1day": "ohlc_1d",
    }
    if m in mapping:
        return mapping[m]
    # fallback to safe
    return "ohlc_1m"


def _ensure_dir(path: str) -> None:
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
    except Exception:
        pass


def _parse_netuid_from_filename(name: str) -> Optional[int]:
    for rx in (r"subnet_(\d+)_", r"minute_subnet_(\d+)_", r"manual_subnet_(\d+)_"):
        m = re.search(rx, name)
        if m:
            try:
                return int(m.group(1))
            except Exception:
                return None
    return None


def _normalize_df_columns(df: pd.DataFrame) -> pd.DataFrame:
    # unify expected column names
    rename = {}
    cols = {c.lower(): c for c in df.columns}
    if "timestamp_unix" not in df.columns and "timestamp" in cols:
        rename[cols["timestamp"]] = "timestamp_unix"
    if "open" not in df.columns and "o" in cols:
        rename[cols["o"]] = "open"
    if "high" not in df.columns and "h" in cols:
        rename[cols["h"]] = "high"
    if "low" not in df.columns and "l" in cols:
        rename[cols["l"]] = "low"
    if "close" not in df.columns and "c" in cols:
        rename[cols["c"]] = "close"
    if "volume" not in df.columns and "v" in cols:
        rename[cols["v"]] = "volume"
    if rename:
        df = df.rename(columns=rename)
    return df


from tools.config_utils import load_cfg, get_str


def _default_ohlc_db() -> str:
    cfg = load_cfg()
    return get_str(cfg, "database.ohlc_db_path", env_name="OHLC_DB_PATH", default="data/market_data.db")


@_lc_tool
def ohlc_create_schema(db_path: Optional[str] = None, drop_existing: bool = False) -> Dict[str, Any]:
    """Create/upgrade per-interval OHLC tables, indexes, triggers, and views.

    Tables (per-interval): ohlc_1m, ohlc_5m, ohlc_15m, ohlc_1h, ohlc_1d
    Columns: netuid, timestamp_unix, open, high, low, close, volume (NULL), source (TEXT NULL), created_at (INTEGER), updated_at (INTEGER)
    PK: (netuid, timestamp_unix)

    Views:
      - v_latest_ohlc_<interval>: latest candle per subnet
      - v_ohlc_all: union of all interval tables with an 'interval' column
    """
    try:
        db_path = db_path or _default_ohlc_db()
        _ensure_dir(db_path)
        with sqlite3.connect(db_path) as conn:
            cur = conn.cursor()

            def _table_has_column(table: str, col: str) -> bool:
                cur.execute(f"PRAGMA table_info({table})")
                info = cur.fetchall()
                for _, name, *_ in info:
                    if str(name).lower() == col.lower():
                        return True
                return False

            def _ensure_table(table: str):
                if drop_existing:
                    cur.execute(f"DROP TABLE IF EXISTS {table}")
                # Base table
                cur.execute(
                    f"""
                    CREATE TABLE IF NOT EXISTS {table} (
                        netuid INTEGER NOT NULL,
                        timestamp_unix INTEGER NOT NULL,
                        open REAL NOT NULL,
                        high REAL NOT NULL,
                        low REAL NOT NULL,
                        close REAL NOT NULL,
                        volume REAL,
                        source TEXT,
                        created_at INTEGER,
                        updated_at INTEGER,
                        PRIMARY KEY (netuid, timestamp_unix)
                    )
                    """
                )
                # Add missing columns if upgrading existing schema
                for col, ddl in (
                    ("source", f"ALTER TABLE {table} ADD COLUMN source TEXT"),
                    ("created_at", f"ALTER TABLE {table} ADD COLUMN created_at INTEGER"),
                    ("updated_at", f"ALTER TABLE {table} ADD COLUMN updated_at INTEGER"),
                ):
                    try:
                        if not _table_has_column(table, col):
                            cur.execute(ddl)
                    except Exception:
                        pass

                # Indexes
                cur.execute(f"CREATE INDEX IF NOT EXISTS idx_{table}_netuid_ts ON {table} (netuid, timestamp_unix)")
                cur.execute(f"CREATE INDEX IF NOT EXISTS idx_{table}_ts ON {table} (timestamp_unix)")

                # Triggers to maintain created_at/updated_at
                cur.execute(
                    f"""
                    CREATE TRIGGER IF NOT EXISTS trg_{table}_insert
                    AFTER INSERT ON {table}
                    BEGIN
                        UPDATE {table}
                        SET created_at = COALESCE(created_at, strftime('%s','now')),
                            updated_at = strftime('%s','now')
                        WHERE netuid = NEW.netuid AND timestamp_unix = NEW.timestamp_unix;
                    END;
                    """
                )
                cur.execute(
                    f"""
                    CREATE TRIGGER IF NOT EXISTS trg_{table}_update
                    AFTER UPDATE ON {table}
                    BEGIN
                        UPDATE {table}
                        SET updated_at = strftime('%s','now')
                        WHERE netuid = NEW.netuid AND timestamp_unix = NEW.timestamp_unix;
                    END;
                    """
                )

            intervals = ("ohlc_1m","ohlc_5m","ohlc_15m","ohlc_1h","ohlc_1d")
            for t in intervals:
                _ensure_table(t)

            # Latest-per-subnet views
            for t in intervals:
                cur.execute(
                    f"""
                    CREATE VIEW IF NOT EXISTS v_latest_{t} AS
                    SELECT t.* FROM {t} t
                    JOIN (
                        SELECT netuid, MAX(timestamp_unix) AS max_ts
                        FROM {t}
                        GROUP BY netuid
                    ) m
                    ON t.netuid = m.netuid AND t.timestamp_unix = m.max_ts
                    """
                )

            # Union view across all intervals
            cur.execute(
                """
                CREATE VIEW IF NOT EXISTS v_ohlc_all AS
                SELECT '1m' AS interval, * FROM ohlc_1m
                UNION ALL SELECT '5m', * FROM ohlc_5m
                UNION ALL SELECT '15m', * FROM ohlc_15m
                UNION ALL SELECT '1h', * FROM ohlc_1h
                UNION ALL SELECT '1d', * FROM ohlc_1d
                """
            )

            conn.commit()

        logger.info(f"OHLC schema ready at {db_path}")
        return {
            "success": True,
            "database": db_path,
            "tables": list(intervals),
            "views": [f"v_latest_{t}" for t in intervals] + ["v_ohlc_all"],
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
def ohlc_upsert_rows(db_path: Optional[str], interval: str, rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Upsert OHLC rows for an interval. Rows must include netuid, timestamp_unix, open, high, low, close, volume?"""
    try:
        if not rows:
            return {"success": True, "inserted": 0}
        table = _sanitize_interval(interval)
        db_path = db_path or _default_ohlc_db()
        # Ensure schema exists (idempotent)
        try:
            ohlc_create_schema(db_path=db_path)
        except Exception:
            # Non-fatal; attempt insert and surface any real errors below
            pass
        _ensure_dir(db_path)
        with sqlite3.connect(db_path) as conn:
            cur = conn.cursor()
            sql = f"""
                INSERT OR REPLACE INTO {table}
                (netuid, timestamp_unix, open, high, low, close, volume)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """
            data = []
            for r in rows:
                try:
                    data.append((
                        int(r.get("netuid")),
                        int(r.get("timestamp_unix")),
                        float(r.get("open")),
                        float(r.get("high")),
                        float(r.get("low")),
                        float(r.get("close")),
                        None if r.get("volume") in (None, "",) else float(r.get("volume")),
                    ))
                except Exception:
                    continue
            if not data:
                return {"success": False, "error": "no_valid_rows"}
            try:
                cur.executemany(sql, data)
            except sqlite3.OperationalError as e:
                # If table is missing, try to create schema once and retry
                if "no such table" in str(e).lower():
                    ohlc_create_schema(db_path=db_path)
                    cur.executemany(sql, data)
                else:
                    raise
            conn.commit()
            return {"success": True, "inserted": len(data), "table": table}
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
def ohlc_import_csvs(db_path: Optional[str], interval: str, csv_files: List[str], infer_netuid_from_filename: bool = True) -> Dict[str, Any]:
    """Import CSV files to an interval table. Accepts normalized columns; attempts to infer netuid if missing."""
    try:
        table = _sanitize_interval(interval)
        db_path = db_path or _default_ohlc_db()
        # Ensure schema exists (idempotent)
        try:
            ohlc_create_schema(db_path=db_path)
        except Exception:
            pass
        _ensure_dir(db_path)
        total = 0
        with sqlite3.connect(db_path) as conn:
            cur = conn.cursor()
            sql = f"""
                INSERT OR REPLACE INTO {table}
                (netuid, timestamp_unix, open, high, low, close, volume)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """
            for fp in csv_files or []:
                if not os.path.exists(fp):
                    continue
                try:
                    df = pd.read_csv(fp)
                    if df.empty:
                        continue
                    df = _normalize_df_columns(df)
                    if "netuid" not in df.columns and infer_netuid_from_filename:
                        n = _parse_netuid_from_filename(os.path.basename(fp))
                        if n is not None:
                            df["netuid"] = n
                    req = {"netuid","timestamp_unix","open","high","low","close"}
                    if not req.issubset(set(df.columns)):
                        continue
                    df["volume"] = df["volume"] if "volume" in df.columns else None
                    tuples = [
                        (
                            int(r["netuid"]),
                            int(r["timestamp_unix"]),
                            float(r["open"]),
                            float(r["high"]),
                            float(r["low"]),
                            float(r["close"]),
                            None if pd.isna(r.get("volume")) else float(r.get("volume")),
                        )
                        for _, r in df.iterrows()
                    ]
                    if tuples:
                        cur.executemany(sql, tuples)
                        total += len(tuples)
                except Exception:
                    continue
            conn.commit()
        return {"success": True, "inserted": total, "table": table, "files": len(csv_files or [])}
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
def ohlc_query(
    db_path: Optional[str],
    interval: str,
    netuids: Optional[List[int]] = None,
    start_unix: Optional[int] = None,
    end_unix: Optional[int] = None,
    limit: Optional[int] = 1000,
) -> Dict[str, Any]:
    """Query OHLC rows by interval with optional filters."""
    try:
        table = _sanitize_interval(interval)
        db_path = db_path or _default_ohlc_db()
        clauses: List[str] = []
        params: List[Any] = []
        if netuids:
            q = ",".join(["?"] * len(netuids))
            clauses.append(f"netuid IN ({q})")
            params.extend([int(n) for n in netuids])
        if start_unix is not None:
            clauses.append("timestamp_unix >= ?")
            params.append(int(start_unix))
        if end_unix is not None:
            clauses.append("timestamp_unix <= ?")
            params.append(int(end_unix))
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        lim = f" LIMIT {int(limit)}" if isinstance(limit, int) and int(limit) > 0 else ""
        sql = f"SELECT netuid, timestamp_unix, open, high, low, close, volume FROM {table}{where} ORDER BY timestamp_unix ASC{lim}"
        with sqlite3.connect(db_path) as conn:
            cur = conn.cursor()
            cur.execute(sql, params)
            rows = cur.fetchall()
        out = [
            {
                "netuid": int(r[0]),
                "timestamp_unix": int(r[1]),
                "open": float(r[2]),
                "high": float(r[3]),
                "low": float(r[4]),
                "close": float(r[5]),
                **({"volume": float(r[6])} if r[6] is not None else {}),
            }
            for r in rows
        ]
        return {"success": True, "rows": out, "count": len(out), "table": table}
    except Exception as e:
        return {"success": False, "error": str(e)}
