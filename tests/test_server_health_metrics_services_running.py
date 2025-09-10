import os
import time
import pytest

# Ensure test environment
os.environ.setdefault("APP_ENV", "testing")


def test_health_reflects_running_alerts_router(monkeypatch):
    from server.app_enhanced import app
    # Import module to get access to global service slot and class
    import server.app_enhanced as mod
    from services.alerts.alerts_router_service import AlertsRouterService

    # Ensure globals are clean
    mod.alerts_router_service = None

    # Patch DB helpers referenced by AlertsRouterService to be no-ops
    import services.alerts.alerts_router_service as router_mod
    monkeypatch.setattr(router_mod, "log_alert", lambda **kw: {"success": True})
    monkeypatch.setattr(router_mod, "update_delivery", lambda *a, **kw: {"success": True})

    # Start the service
    svc = AlertsRouterService(cooldown_seconds=1)
    started = svc.start()
    assert started is True
    mod.alerts_router_service = svc

    try:
        with app.test_client() as client:
            r = client.get("/api/health")
            assert r.status_code == 200
            data = r.get_json()
            assert data.get("success") is True
            services = data.get("services") or {}
            ar = services.get("alerts_router") or {}
            assert ar.get("status") in {"ok", "degraded", "error"}
            # When started, AlertsRouterService should report ok
            assert ar.get("status") == "ok"
    finally:
        # Teardown: stop thread and clear global
        try:
            svc.stop()
        except Exception:
            pass
        mod.alerts_router_service = None


def test_health_reflects_running_rebalance_exec():
    from server.app_enhanced import app
    import server.app_enhanced as mod
    from services.execution.rebalance_execution_service import RebalanceExecutionService

    # Ensure globals are clean
    mod.rebalance_exec_service = None

    svc = RebalanceExecutionService(interval_seconds=60)
    started = svc.start()
    assert started is True
    mod.rebalance_exec_service = svc

    try:
        with app.test_client() as client:
            r = client.get("/api/health")
            assert r.status_code == 200
            data = r.get_json()
            assert data.get("success") is True
            services = data.get("services") or {}
            reb = services.get("rebalance_exec") or {}
            assert reb.get("status") in {"ok", "degraded", "error"}
            assert reb.get("status") == "ok"
    finally:
        try:
            svc.stop()
        except Exception:
            pass
        mod.rebalance_exec_service = None


def test_health_reflects_stub_anomaly_detector_ok():
    from server.app_enhanced import app
    import server.app_enhanced as mod

    class StubAnomaly:
        def health_check(self):
            return {"status": "ok", "details": {"running": True}}

    # Inject stub
    prev = getattr(mod, "anomaly_detector_service", None)
    mod.anomaly_detector_service = StubAnomaly()
    try:
        with app.test_client() as client:
            r = client.get("/api/health")
            assert r.status_code == 200
            data = r.get_json()
            services = data.get("services") or {}
            ad = services.get("anomaly_detector") or {}
            assert ad.get("status") == "ok"
    finally:
        mod.anomaly_detector_service = prev


def test_health_reflects_stub_discord_bot_ok():
    from server.app_enhanced import app
    import server.app_enhanced as mod

    class StubDiscord:
        def health_check(self):
            return {"status": "ok", "details": {"running": True, "guild_count": 1}}

    prev = getattr(mod, "discord_service", None)
    mod.discord_service = StubDiscord()
    try:
        with app.test_client() as client:
            r = client.get("/api/health")
            assert r.status_code == 200
            data = r.get_json()
            services = data.get("services") or {}
            ds = services.get("discord_bot") or {}
            assert ds.get("status") == "ok"
    finally:
        mod.discord_service = prev


def test_metrics_updates_after_rebalance_exec_run_now():
    from server.app_enhanced import app
    import server.app_enhanced as mod
    from services.execution.rebalance_execution_service import RebalanceExecutionService

    # Ensure globals are clean
    mod.rebalance_exec_service = None

    svc = RebalanceExecutionService(interval_seconds=60)
    # Start the thread (not strictly required for run_now but keeps consistency)
    svc.start()
    mod.rebalance_exec_service = svc

    try:
        with app.test_client() as client:
            # Baseline metrics
            r1 = client.get("/api/metrics")
            assert r1.status_code == 200
            m1 = r1.get_json()
            base = (m1.get("services") or {}).get("rebalance_exec") or {}
            base_cycles = int(base.get("cycles", 0))

            # Trigger a manual cycle (dry run)
            svc.run_now(override_dry_run=True)

            r2 = client.get("/api/metrics")
            assert r2.status_code == 200
            m2 = r2.get_json()
            after = (m2.get("services") or {}).get("rebalance_exec") or {}
            after_cycles = int(after.get("cycles", 0))

            # Expect cycles to increase by at least 1
            assert after_cycles >= base_cycles + 1
            # executed_last_cycle should be present
            assert isinstance(after.get("executed_last_cycle", False), bool)
    finally:
        try:
            svc.stop()
        except Exception:
            pass
        mod.rebalance_exec_service = None
