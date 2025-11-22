from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

import pytest

from services.monitoring.high_risk_subnet_service import HighRiskSubnetService


@pytest.fixture()
def high_risk_service(tmp_path: Path) -> HighRiskSubnetService:
    cache_file = tmp_path / "high_risk_cache.json"
    return HighRiskSubnetService(
        interval_seconds=900,
        max_age_hours=48,
        min_candles=2,
        db_path="/tmp/market.db",
        cache_path=str(cache_file),
        watchlist_size=5,
    )


def test_high_risk_service_detects_momentum(monkeypatch: pytest.MonkeyPatch, high_risk_service: HighRiskSubnetService) -> None:
    end_unix = 1_000_000
    hourly_rows = [
        {"netuid": 115, "timestamp_unix": end_unix - 7200, "open": 0.01, "high": 0.02, "low": 0.009, "close": 0.012},
        {"netuid": 115, "timestamp_unix": end_unix - 3600, "open": 0.012, "high": 0.04, "low": 0.011, "close": 0.035},
        {"netuid": 115, "timestamp_unix": end_unix, "open": 0.035, "high": 0.08, "low": 0.03, "close": 0.07},
    ]
    minute_rows = [
        {"netuid": 115, "timestamp_unix": end_unix - 1800 + i * 60, "volume": 1.5} for i in range(30)
    ] + [
        {"netuid": 115, "timestamp_unix": end_unix - 3600 - i * 60, "volume": 0.1} for i in range(30)
    ]
    live_rows = [{"netuid": 115, "tao_reserve": 0.6, "alpha_reserve": 10.0, "price_tao_per_alpha": 0.07}]

    def fake_call_tool_noargs(fn):  # noqa: ANN001
        return live_rows

    def fake_call_tool(fn, payload: Dict[str, Any]):  # noqa: ANN001
        interval = payload.get("interval")
        if interval == "1h":
            return {"rows": hourly_rows}
        if interval == "1m":
            return {"rows": minute_rows}
        return {"rows": []}

    monkeypatch.setattr("services.monitoring.high_risk_subnet_service.call_tool_noargs", fake_call_tool_noargs)
    monkeypatch.setattr("services.monitoring.high_risk_subnet_service.call_tool", fake_call_tool)

    result = high_risk_service.run_now(end_unix=end_unix)
    assert result["success"] is True
    watchlist = result["watchlist"]
    assert watchlist, "Expected momentum candidate"
    candidate = watchlist[0]
    assert candidate["netuid"] == 115
    assert candidate["score"] > 0
    # Persist cache for inspection
    high_risk_service._persist_cache()
    assert Path(high_risk_service.cache_path).exists()


def test_high_risk_service_handles_missing_live(monkeypatch: pytest.MonkeyPatch, high_risk_service: HighRiskSubnetService) -> None:
    monkeypatch.setattr(
        "services.monitoring.high_risk_subnet_service.call_tool_noargs",
        lambda fn: [],
    )
    result = high_risk_service.run_now()
    assert result["success"] is False
    assert result.get("error") == "no_live_data"


def test_high_risk_watchlist_tool(monkeypatch: pytest.MonkeyPatch, high_risk_service: HighRiskSubnetService) -> None:
    high_risk_service.watchlist = [{"netuid": 5, "score": 50, "label": "momentum_watch"}]
    high_risk_service.stats["watchlist_count"] = 1

    from tools import tools_high_risk

    monkeypatch.setattr(tools_high_risk, "_get_service", lambda: high_risk_service)
    res = tools_high_risk.get_high_risk_subnet_watchlist.invoke({})
    assert res["success"] is True
    assert res["watchlist"][0]["netuid"] == 5
