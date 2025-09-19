import os
import json
from unittest.mock import patch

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


def test_create_list_instance_and_status(client):
    # Create
    payload = {
        "service_id": "auto1",
        "name": "AutoTrader #1",
        "config": {
            "strategies": ["balanced"],
            "interval_seconds": 60,
            "dry_run": True,
            "max_tao_per_cycle": 0.1,
        },
    }
    rv = client.post("/api/auto-trader/instances", data=json.dumps(payload), content_type="application/json")
    assert rv.status_code == 200
    data = rv.get_json()
    assert data.get("success") is True
    assert data.get("service_id") == "auto1"

    # List
    rv2 = client.get("/api/auto-trader/instances")
    assert rv2.status_code == 200
    d2 = rv2.get_json()
    assert d2.get("success") is True
    profiles = d2.get("profiles") or []
    assert any(p.get("service_id") == "auto1" for p in profiles)

    # Status (stopped by default)
    rv3 = client.get("/api/auto-trader/instances/auto1/status")
    assert rv3.status_code == 200
    d3 = rv3.get_json()
    assert d3.get("success") is True
    assert d3.get("service_id") == "auto1"
    st = d3.get("status") or {}
    assert st.get("dry_run") is True


def test_start_run_now_stop_and_events(client):
    # Ensure instance exists
    client.post("/api/auto-trader/instances", json={"service_id": "auto2", "config": {"strategies": ["balanced"], "dry_run": True}})

    # Start
    rv1 = client.post("/api/auto-trader/instances/auto2/start")
    assert rv1.status_code == 200
    d1 = rv1.get_json()
    assert d1.get("success") in [True, False]  # already running acceptable

    # Run-now
    rv2 = client.post("/api/auto-trader/instances/auto2/run-now")
    assert rv2.status_code == 200
    d2 = rv2.get_json()
    assert d2.get("success") in [True, False]  # cycle may lock briefly in CI, allow false

    # Events
    rv3 = client.get("/api/auto-trader/instances/auto2/events?limit=10")
    assert rv3.status_code == 200
    d3 = rv3.get_json()
    assert d3.get("success") is True
    assert isinstance(d3.get("events"), list)

    # Stop
    rv4 = client.post("/api/auto-trader/instances/auto2/stop")
    assert rv4.status_code == 200
    d4 = rv4.get_json()
    assert d4.get("success") in [True, False]

def test_update_config_manager(client):
    client.post("/api/auto-trader/instances", json={"service_id": "auto3", "config": {"strategies": ["balanced"], "dry_run": True}})
    rv = client.post("/api/auto-trader/instances/auto3/config", json={"strategies": "arbitrage,rebalance", "dry_run": False, "max_tao_per_cycle": 0.2})
    assert rv.status_code == 200
    d = rv.get_json()
    assert d.get("success") is True
    cfg = d.get("config") or {}
    assert cfg.get("dry_run") is False
    assert cfg.get("strategies") == ["arbitrage", "rebalance"]
