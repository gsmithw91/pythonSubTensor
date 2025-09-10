import os
import pytest

# Ensure test environment and disable optional background loops for determinism
os.environ.setdefault("APP_ENV", "testing")
os.environ.setdefault("ENABLE_PRICE_SNAPSHOT_SERVICE", "0")


def _assert_status_value(val):
    assert val in {"ok", "degraded", "error"}


def test_health_endpoint_smoke():
    # Import app after env is set
    from server.app_enhanced import app

    with app.test_client() as client:
        r = client.get("/api/health")
        assert r.status_code == 200
        data = r.get_json()
        assert isinstance(data, dict)
        assert data.get("success") is True
        # Top-level 'status' is overall status string
        _assert_status_value(data.get("status"))
        # Services dictionary should exist (can be empty)
        assert isinstance(data.get("services"), dict)
        # Note: server does not expose a 'counts' field; only status/services/env


def test_metrics_endpoint_smoke():
    from server.app_enhanced import app

    with app.test_client() as client:
        r = client.get("/api/metrics")
        assert r.status_code == 200
        data = r.get_json()
        assert isinstance(data, dict)
        assert data.get("success") is True
        # Services metrics dictionary should exist (can be empty)
        assert isinstance(data.get("services"), dict)


def test_health_checklist_endpoint_smoke():
    from server.app_enhanced import app

    with app.test_client() as client:
        r = client.get("/api/health/checklist")
        assert r.status_code == 200
        data = r.get_json()
        assert isinstance(data, dict)
        assert data.get("success") is True
        health = data.get("health")
        assert isinstance(health, dict)
        checks = health.get("checks")
        assert isinstance(checks, list)
        # Each check should have a name and ok flag
        for chk in checks:
            assert isinstance(chk, dict)
            assert "name" in chk
            assert "ok" in chk
