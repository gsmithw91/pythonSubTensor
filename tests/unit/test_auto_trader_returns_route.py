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


def test_returns_summary_empty_then_after_run(client):
    # Create instance
    client.post("/api/auto-trader/instances", json={"service_id": "auto_ret", "config": {"strategies": ["balanced"], "dry_run": True}})

    # Initially, returns summary is empty
    rv0 = client.get("/api/auto-trader/instances/auto_ret/returns")
    assert rv0.status_code == 200
    d0 = rv0.get_json()
    assert d0.get("success") is True
    assert d0.get("summary", {}).get("cycles", 0) == 0

    # Run-now to generate an event
    client.post("/api/auto-trader/instances/auto_ret/run-now")

    # Returns should reflect at least one cycle (best-effort)
    rv1 = client.get("/api/auto-trader/instances/auto_ret/returns")
    assert rv1.status_code == 200
    d1 = rv1.get_json()
    assert d1.get("success") is True
    assert d1.get("summary", {}).get("cycles", 0) >= 1

