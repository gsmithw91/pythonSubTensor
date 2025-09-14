from __future__ import annotations

import json
import pytest
from flask import Flask

from server.routes.data import bp_data


@pytest.fixture()
def app():
    app = Flask(__name__)
    app.register_blueprint(bp_data)
    app.testing = True
    return app


def test_task_cancel_success(app, monkeypatch):
    def fake_cancel(task_id: str) -> bool:
        return True

    monkeypatch.setattr(
        "tools.background_task_manager.cancel_task",
        fake_cancel,
        raising=False,
    )

    client = app.test_client()
    resp = client.post(
        "/api/data/tasks/cancel",
        data=json.dumps({"task_id": "ABC123"}),
        content_type="application/json",
    )
    assert resp.status_code == 200
    data = resp.get_json()
    assert data.get("success") is True
    assert data.get("task_id") == "ABC123"


def test_task_cancel_missing_id(app):
    client = app.test_client()
    resp = client.post(
        "/api/data/tasks/cancel",
        data=json.dumps({}),
        content_type="application/json",
    )
    assert resp.status_code == 400
    data = resp.get_json()
    assert data.get("success") is False
    assert "task_id is required" in data.get("error", "")


def test_task_cancel_not_found(app, monkeypatch):
    def fake_cancel(task_id: str) -> bool:
        return False

    monkeypatch.setattr(
        "tools.background_task_manager.cancel_task",
        fake_cancel,
        raising=False,
    )

    client = app.test_client()
    resp = client.post(
        "/api/data/tasks/cancel",
        data=json.dumps({"task_id": "BAD"}),
        content_type="application/json",
    )
    assert resp.status_code == 404
    data = resp.get_json()
    assert data.get("success") is False
    assert data.get("task_id") == "BAD"
