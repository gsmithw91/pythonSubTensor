from __future__ import annotations

import os
import sqlite3
import pytest


@pytest.fixture()
def client_lb(tmp_path, monkeypatch):
    # Isolated DBs
    sys_db = tmp_path / "system.db"
    mkt_db = tmp_path / "market.db"
    os.environ["APP_ENV"] = "testing"
    os.environ["GENERIC_DB_PATH"] = str(sys_db)
    os.environ["OHLC_DB_PATH"] = str(mkt_db)

    # Reset singletons
    import services.paper_trading.paper_trading_service as pts
    import services.core.generic_db_service as gdb
    pts._paper_service_singleton = None
    gdb._generic_db_service = None

    # Patch TAO price constant
    monkeypatch.setattr(pts, "_get_latest_tao_usd", lambda: 10.0)
    # Default alpha price at trade time
    monkeypatch.setattr(pts, "_get_latest_alpha_price_tao", lambda netuid: 0.1)

    from server.app_factory import create_app
    app = create_app()
    return app.test_client()


def _create_wallet(client, user_id: str, initial_usd: float = 0.0, initial_tao: float = 0.0) -> int:
    r = client.post(
        "/api/paper/wallets",
        json={"user_id": user_id, "name": f"W-{user_id}", "initial_usd": initial_usd, "initial_tao": initial_tao},
    )
    assert r.status_code == 200, r.data
    return int(r.get_json().get("wallet_id"))


def test_leaderboard_ranks_by_pnl(client_lb, monkeypatch):
    # Create two wallets
    w_a = _create_wallet(client_lb, "A", initial_usd=0.0, initial_tao=10.0)
    w_b = _create_wallet(client_lb, "B", initial_usd=0.0, initial_tao=10.0)

    # Wallet A buys alpha at 0.1 TAO
    r = client_lb.post(
        "/api/paper/trade",
        json={"wallet_id": w_a, "asset_type": "SUBNET", "side": "buy", "asset_id": 83, "qty": 10.0},
    )
    assert r.status_code == 200, r.data

    # Price doubles to 0.2 TAO for valuation
    import services.paper_trading.paper_trading_service as pts
    monkeypatch.setattr(pts, "_get_latest_alpha_price_tao", lambda netuid: 0.2)

    lb = client_lb.get("/api/paper/leaderboard")
    assert lb.status_code == 200
    data = lb.get_json()
    assert data.get("success")
    rows = data.get("leaderboard") or []
    assert len(rows) >= 2
    top = rows[0]
    assert int(top.get("wallet_id")) == w_a
    assert float(top.get("pnl_usd") or 0.0) > 0.0


def test_leaderboard_csv_export(client_lb):
    # Create a wallet to ensure non-empty CSV
    w = _create_wallet(client_lb, "CSV", initial_usd=100.0)
    r = client_lb.get("/api/paper/leaderboard?format=csv")
    assert r.status_code == 200
    assert r.headers.get("Content-Type", "").startswith("text/csv")
    body = r.get_data(as_text=True)
    assert body.splitlines()[0].startswith("wallet_id,name,total_value_usd,pnl_usd")
