from __future__ import annotations

import os
import sqlite3
import pytest


@pytest.fixture()
def client_png(tmp_path, monkeypatch):
    sys_db = tmp_path / "system.db"
    mkt_db = tmp_path / "market.db"
    os.environ["APP_ENV"] = "testing"
    os.environ["GENERIC_DB_PATH"] = str(sys_db)
    os.environ["OHLC_DB_PATH"] = str(mkt_db)

    import services.paper_trading.paper_trading_service as pts
    import services.core.generic_db_service as gdb
    pts._paper_service_singleton = None
    gdb._generic_db_service = None

    # Prices
    monkeypatch.setattr(pts, "_get_latest_tao_usd", lambda: 10.0)
    # minimal ohlc for PNG plot
    conn = sqlite3.connect(str(mkt_db))
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS ohlc_1h (netuid INTEGER, timestamp_unix INTEGER, close REAL)")
    cur.execute("INSERT INTO ohlc_1h VALUES (?,?,?)", (83, 1000, 0.1))
    cur.execute("INSERT INTO ohlc_1h VALUES (?,?,?)", (83, 2000, 0.2))
    conn.commit()
    conn.close()

    from server.app_factory import create_app
    return create_app().test_client()


@pytest.mark.skipif(__import__("importlib").util.find_spec("matplotlib") is None, reason="matplotlib not available")
def test_simulate_png_export(client_png):
    # create a wallet
    r = client_png.post("/api/paper/wallets", json={"user_id": "png", "initial_tao": 10.0})
    assert r.status_code == 200
    wid = int(r.get_json().get("wallet_id"))

    # request a PNG
    r2 = client_png.post(
        "/api/paper/simulate?format=png",
        json={"wallet_id": wid, "netuids": [83], "start_unix": 1000, "end_unix": 2000},
    )
    assert r2.status_code == 200
    assert r2.headers.get("Content-Type", "").startswith("image/png")
    assert len(r2.data) > 0

