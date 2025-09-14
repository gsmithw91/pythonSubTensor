from __future__ import annotations

import os
import sqlite3
import tempfile

from tools.tools_ohlc_db import ohlc_create_schema, ohlc_import_csvs


def test_ohlc_create_schema_creates_tables_and_views():
    # Use a temp sqlite file
    with tempfile.TemporaryDirectory() as td:
        db_path = os.path.join(td, "market_data.db")
        res = ohlc_create_schema(db_path=db_path, drop_existing=True)
        assert res.get("success") is True
        # Verify tables and views exist
        with sqlite3.connect(db_path) as conn:
            cur = conn.cursor()
            for t in ("ohlc_1m","ohlc_5m","ohlc_15m","ohlc_1h","ohlc_1d"):
                cur.execute(f"SELECT name FROM sqlite_master WHERE type='table' AND name=?", (t,))
                assert cur.fetchone() is not None, f"missing table {t}"
                # columns
                cur.execute(f"PRAGMA table_info({t})")
                cols = {r[1] for r in cur.fetchall()}
                for col in ("netuid","timestamp_unix","open","high","low","close","volume","source","created_at","updated_at"):
                    assert col in cols, f"missing column {col} in {t}"
            # views
            for v in ("v_latest_ohlc_1m","v_latest_ohlc_5m","v_latest_ohlc_15m","v_latest_ohlc_1h","v_latest_ohlc_1d","v_ohlc_all"):
                cur.execute("SELECT name FROM sqlite_master WHERE type='view' AND name=?", (v,))
                assert cur.fetchone() is not None, f"missing view {v}"


def test_ohlc_import_csvs_maps_interval_and_upserts(tmp_path):
    # Prepare DB and a small CSV
    db_path = tmp_path / "market_data.db"
    res_schema = ohlc_create_schema(db_path=str(db_path), drop_existing=True)
    assert res_schema.get("success")

    # Write a tiny CSV for subnet 83, 2 rows
    csv_path = tmp_path / "subnet_83_ohlc_1m_2rows.csv"
    csv_path.write_text("timestamp_unix,open,high,low,close,volume,netuid\n"
                        "1700000000,1.0,1.1,0.9,1.05,10,83\n"
                        "1700000060,1.05,1.2,1.0,1.1,12,83\n")

    res_import = ohlc_import_csvs(db_path=str(db_path), interval="1m", csv_files=[str(csv_path)])
    assert res_import.get("success")
    assert res_import.get("table") == "ohlc_1m"
    assert res_import.get("inserted") == 2

    # Import again with a modified close to test upsert (INSERT OR REPLACE)
    csv_path.write_text("timestamp_unix,open,high,low,close,volume,netuid\n"
                        "1700000000,1.0,1.1,0.9,1.07,10,83\n"
                        "1700000060,1.05,1.2,1.0,1.13,12,83\n")
    res_import2 = ohlc_import_csvs(db_path=str(db_path), interval="1m", csv_files=[str(csv_path)])
    assert res_import2.get("success")

    # Verify replaced values
    with sqlite3.connect(str(db_path)) as conn:
        cur = conn.cursor()
        cur.execute("SELECT close FROM ohlc_1m WHERE netuid=83 AND timestamp_unix=1700000000")
        v1 = cur.fetchone()[0]
        cur.execute("SELECT close FROM ohlc_1m WHERE netuid=83 AND timestamp_unix=1700000060")
        v2 = cur.fetchone()[0]
        assert abs(v1 - 1.07) < 1e-9
        assert abs(v2 - 1.13) < 1e-9
