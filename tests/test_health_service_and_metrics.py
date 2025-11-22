from __future__ import annotations

from server.app_factory import create_app


class _DummyService:
    def __init__(self) -> None:
        self._running = True

    def is_running(self) -> bool:
        return True

    def health_check(self):
        return {"status": "ok", "details": {"running": True}}

    def get_metrics(self):
        return {"cycles": 5, "errors": 0}


def test_per_service_health_and_prometheus_metrics():
    app = create_app()
    client = app.test_client()

    # Register a dummy service in the hub
    from server.service_hub import set_service
    set_service("test_service", _DummyService())

    # Per-service health endpoint
    r = client.get("/api/health/test_service")
    assert r.status_code == 200
    data = r.get_json()
    assert data and data.get("success") is True
    assert data.get("service") == "test_service"
    assert (data.get("health") or {}).get("status") in ("ok", "healthy")

    # Prometheus metrics exposition
    m = client.get("/metrics")
    assert m.status_code == 200
    assert m.mimetype.startswith("text/plain")
    body = m.data.decode("utf-8")
    assert "# TYPE service_metric gauge" in body
