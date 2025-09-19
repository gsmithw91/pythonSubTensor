from __future__ import annotations

import os
import sqlite3
import pytest


@pytest.fixture()
def client(tmp_path, monkeypatch):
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
    # Minimal OHLC to avoid None lookups in portfolio
    conn = sqlite3.connect(str(mkt_db))
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS ohlc_1m (netuid INTEGER, timestamp_unix INTEGER, close REAL)")
    conn.commit()
    conn.close()

    from server.app_factory import create_app
    return create_app().test_client()


def test_fund_wallet_usd_neutral_pnl(client):
    # create wallet 100 USD
    r = client.post("/api/paper/wallets", json={"user_id": "fund1", "initial_usd": 100.0})
    assert r.status_code == 200
    wid = int(r.get_json()["wallet_id"])
    # fund 50 USD
    r2 = client.post("/api/paper/wallets/fund", json={"wallet_id": wid, "usd_amount": 50.0})
    assert r2.status_code == 200
    j2 = r2.get_json()
    assert j2.get("success")
    w = j2.get("wallet") or {}
    assert abs(float(w.get("usd_balance") or 0.0) - 150.0) < 1e-6
    # PnL should remain ~0
    assert abs(float(j2.get("pnl_usd") or 0.0)) < 1e-6


def test_fund_wallet_tao_neutral_pnl(client):
    r = client.post("/api/paper/wallets", json={"user_id": "fund2", "initial_tao": 1.0})
    assert r.status_code == 200
    wid = int(r.get_json()["wallet_id"])
    # fund 2 TAO at TAO/USD 10 => value +20, initial_tao increases -> pnl stays ~0
    r2 = client.post("/api/paper/wallets/fund", json={"wallet_id": wid, "tao_amount": 2.0})
    assert r2.status_code == 200
    j2 = r2.get_json()
    assert j2.get("success")
    w = j2.get("wallet") or {}
    assert abs(float(w.get("tao_balance") or 0.0) - 3.0) < 1e-6
    assert abs(float(j2.get("pnl_usd") or 0.0)) < 1e-6

