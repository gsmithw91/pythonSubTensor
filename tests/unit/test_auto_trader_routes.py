import os
import json
from unittest.mock import patch

import pytest

from server.app_factory import create_app


@pytest.fixture(scope="module")
def app():
    os.environ.setdefault("APP_ENV", "testing")
    app = create_app()
    app.config.update({"TESTING": True})
    return app


@pytest.fixture()
def client(app):
    return app.test_client()


class StubAutoTrader:
    def __init__(self):
        self._running = False

    # service API
    def status(self):
        return {"running": self._running, "interval_seconds": 60, "strategies": ["balanced"], "dry_run": True, "max_tao_per_cycle": 0.1}

    def get_metrics(self):
        return {"cycles": 1, "success": 1, "failed": 0, "running": self._running}

    def health_check(self):
        return {"status": "ok" if self._running else "degraded"}

    def start(self):
        self._running = True
        return {"success": True}

    def stop(self):
        self._running = False
        return {"success": True}

    def run_now(self):
        return {"success": True, "results": [{"strategy": "balanced", "success": True}]}


@patch("server.routes.services._resolve_service_instance", autospec=True)
def test_status_route_returns_payload(mock_resolve, client):
    mock_resolve.return_value = StubAutoTrader()
    rv = client.get("/api/services/automated_trading_service/status")
    assert rv.status_code == 200
    data = rv.get_json()
    assert data.get("success") is True
    assert data.get("name") == "automated_trading_service"
    assert data.get("available") is True
    assert isinstance(data.get("status"), dict)


@patch("server.routes.services._resolve_service_instance", autospec=True)
def test_run_now_route_executes(mock_resolve, client):
    mock_resolve.return_value = StubAutoTrader()
    rv = client.post("/api/services/automated_trading_service/run-now")
    assert rv.status_code == 200
    data = rv.get_json()
    assert data.get("success") is True
    assert data.get("service") == "automated_trading_service"


@patch("server.routes.services._resolve_service_instance", autospec=True)
def test_start_stop_routes(mock_resolve, client):
    stub = StubAutoTrader()
    mock_resolve.return_value = stub

    rv1 = client.post("/api/services/automated_trading_service/start")
    assert rv1.status_code == 200
    d1 = rv1.get_json()
    assert d1.get("success") is True

    rv2 = client.post("/api/services/automated_trading_service/stop")
    assert rv2.status_code == 200
    d2 = rv2.get_json()
    assert d2.get("success") is True


@patch("server.routes.services._resolve_service_instance", autospec=True)
def test_registry_contains_auto_trader(mock_resolve, client):
    # Registry endpoint does not require the instance, but we provide a stub to populate capabilities
    mock_resolve.return_value = StubAutoTrader()
    rv = client.get("/api/services/registry")
    assert rv.status_code == 200
    data = rv.get_json()
    assert data.get("success") is True
    services = (data.get("services") or {})
    assert "automated_trading_service" in services
    supports = services["automated_trading_service"].get("supports") or {}
    assert supports.get("run_now") is True
    assert supports.get("config_get") is True
    assert supports.get("config_update") is True

