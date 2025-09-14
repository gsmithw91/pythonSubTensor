from __future__ import annotations

import types
import json
import pytest
from flask import Flask

# Import blueprint under test
from server.routes.data import bp_data


@pytest.fixture()
def app():
    app = Flask(__name__)
    app.register_blueprint(bp_data)
    app.testing = True
    return app


def test_backfill_import_route_starts_background_job(app, monkeypatch):
    calls = {}

    def fake_all_import(**kwargs):
        calls["payload"] = kwargs
        return {"success": True, "task_id": "TASK123", "status": "started"}

    # Patch the underlying tools function since the route imports inside the view
    monkeypatch.setattr(
        "tools.tools_subnet.save_all_subnets_ohlc_data_and_import",
        fake_all_import,
        raising=False,
    )

    client = app.test_client()
    resp = client.post(
        "/api/data/ohlc/all-subnets/backfill_import",
        data=json.dumps({
            "hours_from_end": 6,
            "res": "5m",
            "max_subnet_id": 64,
            "db_path": "data/market_data.db",
        }),
        content_type="application/json",
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data.get("success") is True
    assert data.get("task_id") == "TASK123"
    # Validate payload forwarded to tool
    assert calls["payload"]["hours_from_end"] == 6
    assert calls["payload"]["res"] == "5m"
    assert calls["payload"]["max_subnet_id"] == 64
    assert calls["payload"]["db_path"] == "data/market_data.db"


def test_tao_history_export_route(app, monkeypatch):
    def fake_save_hist(**kwargs):
        return {"success": True, "file_path": "data/taoHistory/tao_hist.csv", "rows_written": 123}

    monkeypatch.setattr(
        "tools.tools_tao.save_tao_history_csv",
        fake_save_hist,
        raising=False,
    )

    client = app.test_client()
    resp = client.post(
        "/api/data/tao/history/export",
        data=json.dumps({
            "hours_from_end": 24,
            "limit": 100,
            "order": "asc"
        }),
        content_type="application/json",
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data.get("success") is True
    assert data.get("file_path").endswith("tao_hist.csv")
    assert data.get("rows_written") == 123


def test_tao_ohlc_export_route(app, monkeypatch):
    def fake_save_ohlc(**kwargs):
        return {"success": True, "file_path": "data/taoOHLC/tao_ohlc_1m.csv", "rows_written": 456}

    monkeypatch.setattr(
        "tools.tools_tao.save_tao_ohlc_csv",
        fake_save_ohlc,
        raising=False,
    )

    client = app.test_client()
    resp = client.post(
        "/api/data/tao/ohlc/export",
        data=json.dumps({
            "period": "1m",
            "hours_from_end": 12,
            "limit": 200
        }),
        content_type="application/json",
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data.get("success") is True
    assert data.get("file_path").endswith("tao_ohlc_1m.csv")
    assert data.get("rows_written") == 456
