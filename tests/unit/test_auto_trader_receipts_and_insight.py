import os
import json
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


def test_receipts_and_pnl_and_insight(client):
    # Create and run-now to generate receipts
    client.post("/api/auto-trader/instances", json={"service_id": "rcpt1", "config": {"strategies": ["balanced"], "dry_run": True}})
    client.post("/api/auto-trader/instances/rcpt1/run-now")

    # Receipts list
    rv = client.get("/api/auto-trader/instances/rcpt1/receipts?limit=10")
    assert rv.status_code == 200
    d = rv.get_json()
    assert d.get("success") is True
    assert isinstance(d.get("rows"), list)

    # Returns detailed (realized)
    rv2 = client.get("/api/auto-trader/instances/rcpt1/returns-detailed?mode=realized")
    assert rv2.status_code in (200, 400)

    # Insight (may fallback)
    rv3 = client.get("/api/auto-trader/instances/rcpt1/insight")
    assert rv3.status_code == 200
    d3 = rv3.get_json()
    assert d3.get("success") is True

