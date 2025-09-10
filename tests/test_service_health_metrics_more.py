import os
import time
import types
import pytest

os.environ.setdefault("APP_ENV", "testing")


class TestAlertsRouterService:
    def test_status_health_metrics_and_emit_with_patches(self, monkeypatch):
        import services.alerts.alerts_router_service as mod
        from services.alerts.alerts_router_service import AlertsRouterService

        # Patch DB functions to avoid external deps
        monkeypatch.setattr(mod, "log_alert", lambda **kw: {"success": True})
        monkeypatch.setattr(mod, "update_delivery", lambda *a, **kw: {"success": True})

        svc = AlertsRouterService(cooldown_seconds=1)

        st0 = svc.status()
        assert isinstance(st0, dict)
        assert st0.get("cooldown_seconds") == 1

        hc0 = svc.health_check()
        assert hc0.get("status") in {"ok", "degraded", "error"}
        # Not started -> degraded by design
        assert hc0.get("status") == "degraded"

        mx0 = svc.get_metrics()
        assert isinstance(mx0, dict)
        assert int(mx0.get("sources_tracked", 0)) >= 0

        # Emit once should succeed (no real channels configured)
        res1 = svc.emit_alert(source="unit_test", severity="info", message="hello world")
        assert res1.get("success") is True

        # Immediately emit same -> should be skipped due to cooldown
        res2 = svc.emit_alert(source="unit_test", severity="info", message="hello world")
        assert res2.get("success") is True
        assert res2.get("skipped") is True

        # After cooldown window, allowed again
        time.sleep(1.05)
        res3 = svc.emit_alert(source="unit_test", severity="info", message="hello world")
        assert res3.get("success") is True


class TestOHLCDBService:
    def test_status_health_metrics_monkeypatched_query(self, monkeypatch):
        from services.data.ohlc_db_service import OHLCDBService

        svc = OHLCDBService(db_path=":memory:")

        # Patch query to avoid calling tools and to simulate available interval
        def fake_query(interval: str, **kwargs):
            return {"rows": [{"netuid": 1, "p": 0.1}]}

        monkeypatch.setattr(svc, "query", fake_query)

        st = svc.status()
        assert isinstance(st, dict)
        assert st.get("db_path") is not None
        assert isinstance(st.get("available_intervals"), list)

        hc = svc.health_check()
        assert hc.get("status") in {"ok", "degraded", "error"}
        assert hc.get("status") == "ok"

        mx = svc.get_metrics()
        assert int(mx.get("available_intervals_count", 0)) >= 0


class TestSubnetDocsService:
    def test_health_is_degraded_by_default_then_status_shape(self):
        from services.data.subnet_docs_service import SubnetDocsService

        svc = SubnetDocsService()
        st = svc.status()
        assert isinstance(st, dict)
        assert "last_updated" in st

        hc = svc.health_check()
        # Default running False -> degraded per current semantics
        assert hc.get("status") in {"ok", "degraded", "error"}
        assert hc.get("status") == "degraded"

        mx = svc.get_metrics()
        assert mx.get("heartbeat") == 1


class TestRetryProcessor:
    def test_status_health_metrics_with_patched_rate_manager(self, monkeypatch):
        import services.execution.retry_processor as mod
        from services.execution.retry_processor import RetryProcessor

        # Patch rate_manager methods to avoid external state
        class FakeRM:
            @staticmethod
            def get_retry_requests():
                return [
                    {"id": "a", "retry_count": 0, "created_at": "2024-01-01T00:00:00", "next_retry_time": "2099-01-01T00:00:00"}
                ]

            @staticmethod
            def get_api_stats(hours: int = 1):
                return {"calls": 3, "success": 2, "fail": 1}

        monkeypatch.setattr(mod, "rate_manager", FakeRM)

        svc = RetryProcessor(processing_interval=1, max_retry_attempts=2, cleanup_interval=60)

        st = svc.status()
        assert isinstance(st, dict)
        assert st.get("processing_interval") == 1
        assert st.get("pending_retries") == 1

        hc = svc.health_check()
        assert hc.get("status") in {"ok", "degraded", "error"}
        # Not running by default
        assert hc.get("status") == "degraded"

        mx = svc.get_metrics()
        assert set(["total_processed", "successful_retries", "failed_retries", "expired_requests", "pending_retries"]).issubset(mx.keys())
