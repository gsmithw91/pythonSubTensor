import os
import sys
from pathlib import Path
import time

import pytest

# Ensure project root on path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def test_ohlc_schema_default_path(tmp_path, monkeypatch):
    # Override YAML/env default to a temp file
    db_path = tmp_path / "market_data.db"
    monkeypatch.setenv("OHLC_DB_PATH", str(db_path))

    from tools.tools_ohlc_db import ohlc_create_schema

    res = ohlc_create_schema(db_path=None, drop_existing=True)
    assert res["success"] is True
    assert Path(res["database"]).exists()
    assert set(res["tables"]) >= {"ohlc_1m", "ohlc_1h"}


def test_ohlc_upsert_and_query_default(tmp_path, monkeypatch):
    # Use temp DB via env default path
    db_path = tmp_path / "market_data.db"
    monkeypatch.setenv("OHLC_DB_PATH", str(db_path))

    from tools.tools_ohlc_db import ohlc_create_schema, ohlc_upsert_rows, ohlc_query

    ohlc_create_schema(db_path=None, drop_existing=True)

    now = int(time.time())
    rows = [
        {"netuid": 83, "timestamp_unix": now - 60, "open": 1.0, "high": 1.2, "low": 0.9, "close": 1.1, "volume": 10},
        {"netuid": 83, "timestamp_unix": now, "open": 1.1, "high": 1.3, "low": 1.0, "close": 1.25, "volume": 12},
    ]
    up = ohlc_upsert_rows(db_path=None, interval="1m", rows=rows)
    assert up["success"] is True
    assert up["inserted"] == 2

    q = ohlc_query(db_path=None, interval="1m", netuids=[83], start_unix=now-120, end_unix=now+60)
    assert q["success"] is True
    assert q["count"] == 2
    assert all(r["netuid"] == 83 for r in q["rows"])


def test_ohlc_import_csvs_infer_netuid(tmp_path, monkeypatch):
    # Point DB to temp file
    db_path = tmp_path / "market_data.db"
    monkeypatch.setenv("OHLC_DB_PATH", str(db_path))

    from tools.tools_ohlc_db import ohlc_create_schema, ohlc_import_csvs, ohlc_query
    import pandas as pd

    ohlc_create_schema(db_path=None, drop_existing=True)

    # Write a small CSV lacking netuid but with subnet id in filename
    csv_path = tmp_path / "minute_subnet_83_sample.csv"
    df = pd.DataFrame([
        {"timestamp_unix": 1000, "open": 1.0, "high": 1.1, "low": 0.9, "close": 1.05, "volume": 5},
        {"timestamp_unix": 1060, "open": 1.05, "high": 1.2, "low": 1.0, "close": 1.15, "volume": 6},
    ])
    df.to_csv(csv_path, index=False)

    imp = ohlc_import_csvs(db_path=None, interval="1m", csv_files=[str(csv_path)], infer_netuid_from_filename=True)
    assert imp["success"] is True
    assert imp["inserted"] == 2

    q = ohlc_query(db_path=None, interval="1m", netuids=[83])
    assert q["success"] is True and q["count"] == 2

