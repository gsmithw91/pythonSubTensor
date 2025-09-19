from __future__ import annotations

import os
import sqlite3
import time
from typing import Dict, Any

import pytest


@pytest.fixture()
def client(tmp_path, monkeypatch):
    # Isolated DBs per test session
    sys_db = tmp_path / "system.db"
    mkt_db = tmp_path / "market.db"
    os.environ["APP_ENV"] = "testing"
    os.environ["GENERIC_DB_PATH"] = str(sys_db)
    os.environ["OHLC_DB_PATH"] = str(mkt_db)

    # Reset singletons so services pick up new env paths
    import services.paper_trading.paper_trading_service as pts
    import services.core.generic_db_service as gdb
    pts._paper_service_singleton = None
    gdb._generic_db_service = None

    # Patch price sources to avoid network/external deps
    monkeypatch.setattr(pts, "_get_latest_tao_usd", lambda: 10.0)
    monkeypatch.setattr(pts, "_get_latest_alpha_price_tao", lambda netuid: 0.1)

    # Minimal market data for simulate()
    conn = sqlite3.connect(str(mkt_db))
    cur = conn.cursor()
    cur.execute("CREATE TABLE IF NOT EXISTS ohlc_1h (netuid INTEGER, timestamp_unix INTEGER, close REAL)")
    # Start, mid, and end prices for netuid=83
    cur.execute("INSERT INTO ohlc_1h VALUES (?,?,?)", (83, 1000, 0.1))
    cur.execute("INSERT INTO ohlc_1h VALUES (?,?,?)", (83, 1500, 0.15))
    cur.execute("INSERT INTO ohlc_1h VALUES (?,?,?)", (83, 2000, 0.2))
    conn.commit()
    conn.close()

    from server.app_factory import create_app
    app = create_app()
    return app.test_client()


def _create_wallet(client, user_id: str, initial_usd: float = 0.0, initial_tao: float = 0.0) -> int:
    r = client.post(
        "/api/paper/wallets",
        json={"user_id": user_id, "name": f"W-{user_id}", "initial_usd": initial_usd, "initial_tao": initial_tao},
    )
    assert r.status_code == 200, r.data
    data = r.get_json()
    assert data.get("success")
    return int(data.get("wallet_id"))


def test_create_wallet_and_get_by_user(client):
    wid = _create_wallet(client, "u1", initial_usd=100.0)
    r2 = client.get(f"/api/paper/wallets/by-user/u1")
    assert r2.status_code == 200
    j2 = r2.get_json()
    assert j2.get("success")
    assert int((j2.get("wallet") or {}).get("id")) == wid


def test_portfolio_initial(client):
    wid = _create_wallet(client, "u2", initial_usd=100.0, initial_tao=0.0)
    r = client.get(f"/api/paper/wallets/{wid}")
    assert r.status_code == 200
    j = r.get_json()
    assert j.get("success")
    assert abs(float(j.get("total_value_usd") or 0.0) - 100.0) < 1e-6
    assert abs(float(j.get("pnl_usd") or 0.0) - 0.0) < 1e-6


def test_trade_tao_buy_with_usd(client):
    wid = _create_wallet(client, "u3", initial_usd=100.0, initial_tao=0.0)
    r = client.post(
        "/api/paper/trade",
        json={"wallet_id": wid, "asset_type": "TAO", "side": "buy", "usd_amount": 50.0},
    )
    assert r.status_code == 200, r.data
    j = r.get_json()
    assert j.get("success")
    w = j.get("wallet") or {}
    # TAO/USD patched at 10.0 → buys 5 TAO; USD left 50
    assert abs(float(w.get("usd_balance") or 0.0) - 50.0) < 1e-6
    assert abs(float(w.get("tao_balance") or 0.0) - 5.0) < 1e-6


def test_trade_subnet_buy_qty(client):
    wid = _create_wallet(client, "u4", initial_usd=0.0, initial_tao=10.0)
    r = client.post(
        "/api/paper/trade",
        json={"wallet_id": wid, "asset_type": "SUBNET", "side": "buy", "asset_id": 83, "qty": 10.0},
    )
    assert r.status_code == 200, r.data
    j = r.get_json()
    assert j.get("success")
    w = j.get("wallet") or {}
    # Alpha price patched 0.1 TAO → cost 1.0 TAO; tao_balance should reduce to 9.0
    assert abs(float(w.get("tao_balance") or 0.0) - 9.0) < 1e-6


def test_simulate_buy_hold(client):
    wid = _create_wallet(client, "u5", initial_usd=0.0, initial_tao=10.0)
    r = client.post(
        "/api/paper/simulate",
        json={"wallet_id": wid, "netuids": [83], "start_unix": 1000, "end_unix": 2000},
    )
    assert r.status_code == 200, r.data
    j = r.get_json()
    assert j.get("success")
    # With 10 TAO, start close=0.1, end close=0.2 → end_tao=20
    assert abs(float(j.get("start_tao") or 0.0) - 10.0) < 1e-6
    assert abs(float(j.get("end_tao") or 0.0) - 20.0) < 1e-6
    # TAO/USD patched at 10.0 → USD values 100 and 200
    assert abs(float(j.get("start_usd") or 0.0) - 100.0) < 1e-6
    assert abs(float(j.get("end_usd") or 0.0) - 200.0) < 1e-6


def test_simulate_with_fees_and_slippage(client):
    # Start: 10 TAO; prices: start 0.1, end 0.2
    wid = _create_wallet(client, "u6", initial_usd=0.0, initial_tao=10.0)
    r = client.post(
        "/api/paper/simulate",
        json={
            "wallet_id": wid,
            "netuids": [83],
            "start_unix": 1000,
            "end_unix": 2000,
            "fee_pct": 0.01,
            "slippage_pct": 0.0,
        },
    )
    assert r.status_code == 200, r.data
    j = r.get_json()
    assert j.get("success")
    # Expected end_tao ≈ 19.602 as explained in design
    assert abs(float(j.get("end_tao") or 0.0) - 19.602) < 1e-3
    assert float(j.get("fees_tao_total") or 0.0) > 0.0


def test_simulate_timeline_and_per_subnet_params(client):
    wid = _create_wallet(client, "u7", initial_usd=0.0, initial_tao=10.0)
    r = client.post(
        "/api/paper/simulate",
        json={
            "wallet_id": wid,
            "netuids": [83],
            "start_unix": 1000,
            "end_unix": 2000,
            "checkpoints": [1000, 1500, 2000],
            "fee_pct": [0.005],
            "slippage_pct": [0.002],
        },
    )
    assert r.status_code == 200, r.data
    j = r.get_json()
    assert j.get("success")
    tl = j.get("timeline") or []
    assert len(tl) == 3
    # Final liquidation value equals end_usd
    assert abs(float(tl[-1]["liquidation_usd"]) - float(j.get("end_usd"))) < 1e-6
    # CSV export format
    r2 = client.post(
        f"/api/paper/simulate?format=csv",
        json={
            "wallet_id": wid,
            "netuids": [83],
            "start_unix": 1000,
            "end_unix": 2000,
            "checkpoints": [1000, 1500, 2000],
        },
    )
    assert r2.status_code == 200
    assert r2.headers.get("Content-Type", "").startswith("text/csv")
    body = r2.get_data(as_text=True)
    header = body.splitlines()[0]
    # Ensure extended columns present
    assert header.startswith("ts,mtm_usd,liquidation_usd,realized_pnl_usd,unrealized_pnl_usd")


def test_simulate_rows_contain_pnl_fields(client):
    wid = _create_wallet(client, "u8", initial_usd=0.0, initial_tao=10.0)
    r = client.post(
        "/api/paper/simulate",
        json={"wallet_id": wid, "netuids": [83], "start_unix": 1000, "end_unix": 2000},
    )
    assert r.status_code == 200
    j = r.get_json()
    assert j.get("success")
    rows = j.get("rows") or []
    assert rows, "expected per-netuid rows"
    one = rows[0]
    # New PnL fields
    for k in ("realized_pnl_tao", "unrealized_pnl_tao", "realized_pnl_usd", "unrealized_pnl_usd", "mtm_end_usd"):
        assert k in one
