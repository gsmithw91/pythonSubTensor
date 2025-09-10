import os
import sys
from pathlib import Path
import json
import types
import pytest


# Ensure testing environment
os.environ.setdefault("APP_ENV", "testing")

# Ensure project root on sys.path for module imports when running tests selectively
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


@pytest.fixture(scope="module")
def flask_app():
    from server.app_enhanced import app
    return app


@pytest.fixture()
def client(flask_app):
    with flask_app.test_client() as c:
        yield c


def make_stub_returns(top_gainers=None, top_decliners=None):
    rows = []
    if top_gainers:
        rows.extend([{"netuid": n, "return_pct": pct, "rows_used": 50} for n, pct in top_gainers])
    if top_decliners:
        rows.extend([{"netuid": n, "return_pct": pct, "rows_used": 50} for n, pct in top_decliners])
    summary = {
        "rows": rows,
        "sections": {}
    }
    if top_gainers:
        summary["sections"]["top_gainers"] = [
            {"netuid": n, "return_pct": pct, "rows_used": 50} for n, pct in top_gainers
        ]
    if top_decliners:
        summary["sections"]["top_decliners"] = [
            {"netuid": n, "return_pct": pct, "rows_used": 50} for n, pct in top_decliners
        ]
    return {"success": True, "summary": summary, "message": "ok"}


def test_preroute_price_increase_7d(client, monkeypatch):
    # Monkeypatch quick_returns_summary to a deterministic stub
    import tools.tools_returns_quick as trq

    def _stub_quick_returns_summary(**kwargs):
        assert kwargs.get("timeframe") in ("7d", "24h", "12h", "48h", "1h")
        return make_stub_returns(top_gainers=[(83, 12.34), (62, 5.67)])

    monkeypatch.setattr(trq, "quick_returns_summary", _stub_quick_returns_summary, raising=True)

    payload = {"message": "What is the top subnet alpha token price increase over the past 7 days?"}
    resp = client.post("/api/chat", data=json.dumps(payload), content_type="application/json")
    assert resp.status_code == 200, resp.data
    data = resp.get_json()
    text = data.get("response", "")
    # Should contain a returns summary and not mention validators
    assert "%" in text
    assert "83" in text
    assert "validator" not in text.lower()


def test_preroute_top_decliners_24h(client, monkeypatch):
    import tools.tools_returns_quick as trq

    def _stub_quick_returns_summary(**kwargs):
        assert kwargs.get("timeframe") in ("24h", "7d", "12h", "48h", "1h")
        return make_stub_returns(top_decliners=[(71, -8.9), (36, -3.21)])

    monkeypatch.setattr(trq, "quick_returns_summary", _stub_quick_returns_summary, raising=True)

    payload = {"message": "Top 2 decliners last 24h"}
    resp = client.post("/api/chat", data=json.dumps(payload), content_type="application/json")
    assert resp.status_code == 200, resp.data
    data = resp.get_json()
    text = data.get("response", "")
    # Expect percentages and selected netuids, no validator language
    assert "%" in text
    assert "71" in text or "36" in text
    assert "validator" not in text.lower()
