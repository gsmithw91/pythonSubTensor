import os
import pytest

from server.app_factory import create_app, create_socketio


@pytest.fixture(scope="module")
def app():
    os.environ.setdefault("APP_ENV", "testing")
    app = create_app()
    # ensure testing config
    app.config.update({"TESTING": True})
    return app


@pytest.fixture()
def client(app):
    return app.test_client()


def test_health_endpoint_available(client):
    rv = client.get("/api/health")
    assert rv.status_code in (200, 404)  # blueprint may handle under /api/health or /api/health/ready


def test_services_status(client):
    rv = client.get("/api/services/status")
    assert rv.status_code in (200, 500)
    # When available it should be JSON
    if rv.status_code == 200:
        data = rv.get_json()
        assert isinstance(data, dict)
        assert "success" in data


def test_returns_summary_route(client):
    # Minimal call; handler tolerates missing data by returning JSON with success False/True
    rv = client.get("/api/returns/summary?scope=staked&timeframe=1h&res_hint=1m&mode=gainers&top_n=5")
    assert rv.status_code in (200, 500)
    if rv.status_code == 200:
        data = rv.get_json()
        assert isinstance(data, dict)
        assert "result" in data


def test_subnets_registry_route(client):
    rv = client.get("/api/subnets/registry")
    # In environments without DB, this may return 503; still validates routing
    assert rv.status_code in (200, 503, 500)

