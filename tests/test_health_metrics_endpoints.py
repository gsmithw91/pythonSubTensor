import os
import json
import types
import pytest

# Ensure APP_ENV is testing for stable behavior
os.environ.setdefault("APP_ENV", "testing")

@pytest.fixture(scope="module")
def flask_app():
    # Import without starting background services
    from server.app_enhanced import app
    return app

@pytest.fixture()
def client(flask_app):
    with flask_app.test_client() as c:
        yield c


def assert_json_response(resp):
    assert resp.status_code == 200, resp.data
    data = resp.get_json()
    assert isinstance(data, dict)
    return data


def test_health_endpoint_ok_structure(client):
    resp = client.get("/api/health")
    data = assert_json_response(resp)
    # Base shape
    assert data.get("success") is True
    assert "overall" in data
    assert "services" in data
    services = data["services"]
    assert isinstance(services, dict)

    # Overall fields
    overall = data["overall"]
    assert isinstance(overall, dict)
    assert overall.get("status") in {"ok", "degraded", "error"}
    assert "counts" in overall and isinstance(overall["counts"], dict)

    # Spot check at least one service-like entry exists (may be empty in CI)
    # When empty, aggregation should still be stable
    for key, val in services.items():
        assert isinstance(val, dict)
        assert val.get("status") in {"ok", "degraded", "error"}
        break


def test_metrics_endpoint_ok_structure(client):
    resp = client.get("/api/metrics")
    data = assert_json_response(resp)
    assert data.get("success") is True
    assert "services" in data
    services = data["services"]
    assert isinstance(services, dict)
    # Each service metrics map should be a dict
    for key, val in services.items():
        assert isinstance(val, dict)
        # metrics payloads can be empty but must be a dict
        break


def test_health_checklist_endpoint(client):
    resp = client.get("/api/health/checklist")
    data = assert_json_response(resp)
    assert data.get("success") is True
    assert "checks" in data
    assert isinstance(data["checks"], list)

    # Every check has name, ok, and details
    for chk in data["checks"]:
        assert isinstance(chk, dict)
        assert "name" in chk
        assert "ok" in chk
        assert "details" in chk


@pytest.mark.parametrize("url", [
    "/api/metrics/price-snapshot",
])
def test_optional_metrics_endpoints_do_not_500(client, url):
    # These endpoints may depend on local files/tools; they should still avoid 500 errors
    resp = client.get(url)
    assert resp.status_code in (200, 400, 404)
    # If 200, response json must have success key
    if resp.status_code == 200:
        data = resp.get_json()
        assert isinstance(data, dict)
        assert data.get("success") in (True, False)
