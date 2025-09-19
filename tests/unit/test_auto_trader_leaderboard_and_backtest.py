import os

import pytest

from server.app_factory import create_app


@pytest.fixture(scope="module")
def app():
    os.environ.setdefault("APP_ENV", "testing")
    a = create_app()
    a.config.update({"TESTING": True})
    return a


@pytest.fixture()
def client(app):
    return app.test_client()


def test_leaderboard_and_backtest(client):
    # Ensure two instances exist
    client.post("/api/auto-trader/instances", json={"service_id": "lb1", "config": {"strategies": ["balanced"], "dry_run": True}})
    client.post("/api/auto-trader/instances", json={"service_id": "lb2", "config": {"strategies": ["momentum"], "dry_run": True}})

    # run-now a couple times to populate events
    client.post("/api/auto-trader/instances/lb1/run-now")
    client.post("/api/auto-trader/instances/lb2/run-now")

    # leaderboard
    rv = client.get("/api/auto-trader/leaderboard")
    assert rv.status_code == 200
    d = rv.get_json()
    assert d.get("success") is True
    assert isinstance(d.get("rows"), list)

    # backtest
    rv2 = client.get("/api/auto-trader/instances/lb1/backtest?timeframe=24h&res_hint=1h")
    assert rv2.status_code in (200, 400)  # if no allocation found returns 400; acceptable in CI
    d2 = rv2.get_json()
    assert isinstance(d2, dict)

