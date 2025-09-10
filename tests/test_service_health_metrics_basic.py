import os
import time
import types

import pytest

# Ensure testing env
os.environ.setdefault("APP_ENV", "testing")


class TestGenericDBService:
    def test_status_health_metrics_with_mocked_tables(self, monkeypatch):
        from services.core.generic_db_service import GenericDBService

        svc = GenericDBService(db_path=":memory:")

        # Monkeypatch list_tables to avoid tool dependency and file I/O
        def fake_list_tables():
            return {"tables": ["t1", "t2"]}

        monkeypatch.setattr(svc, "list_tables", fake_list_tables)

        st = svc.status()
        assert isinstance(st, dict)
        assert st.get("db_path") is not None
        assert st.get("table_count") == 2

        hc = svc.health_check()
        assert hc.get("status") in {"ok", "degraded", "error"}
        # With patched list_tables, we expect ok
        assert hc.get("status") == "ok"
        assert isinstance(hc.get("details"), dict)

        mx = svc.get_metrics()
        assert isinstance(mx, dict)
        assert mx.get("table_count") == 2


class TestPriceSnapshotService:
    def test_initial_health_is_degraded_then_ok_after_run(self):
        from services.data.price_snapshot_service import PriceSnapshotService

        svc = PriceSnapshotService()

        # Before any run, degraded
        hc0 = svc.health_check()
        assert hc0.get("status") in {"ok", "degraded", "error"}
        assert hc0.get("status") == "degraded"

        # Simulate a successful run without hitting external tools
        now_ts = int(time.time())
        fake_result = {
            "timestamp": now_ts,
            "rows": 5,
            "confidence": 0.8,
            "latency_ms": 123,
        }
        # Set internals directly to avoid network/db calls
        svc._last_result = fake_result  # type: ignore[attr-defined]
        svc._last_run_ts = now_ts       # type: ignore[attr-defined]

        st = svc.status()
        assert st.get("last_run_ts") == now_ts
        assert st.get("last_rows") == 5
        assert st.get("last_confidence") == pytest.approx(0.8)

        hc1 = svc.health_check()
        assert hc1.get("status") == "ok"

        mx = svc.get_metrics()
        assert mx.get("last_rows") == 5
        assert mx.get("last_latency_ms") in {0, 123}
        assert 0.0 <= float(mx.get("confidence", 0.0)) <= 1.0


class TestRebalanceExecutionService:
    def test_health_and_metrics_without_running_thread(self):
        from services.execution.rebalance_execution_service import RebalanceExecutionService

        svc = RebalanceExecutionService(interval_seconds=60)

        st = svc.status()
        assert isinstance(st, dict)
        assert st.get("running") is False
        assert st.get("interval_seconds") == 60
        assert isinstance(st.get("stats"), dict)

        hc = svc.health_check()
        # Not running -> degraded by design (service may be optional)
        assert hc.get("status") in {"ok", "degraded", "error"}
        assert hc.get("status") == "degraded"
        assert isinstance(hc.get("details"), dict)

        mx = svc.get_metrics()
        assert isinstance(mx, dict)
        # cycles starts at 0
        assert int(mx.get("cycles", 0)) >= 0
        # executed_last_cycle boolean present
        assert isinstance(mx.get("executed_last_cycle", False), bool)
