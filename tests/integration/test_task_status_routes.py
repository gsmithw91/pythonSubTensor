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


def test_task_status_ok(app, monkeypatch):
    def fake_get_status(task_id: str):
        return {"task_id": task_id, "status": "running", "progress": 42}

    monkeypatch.setattr(
        "server.routes.data._get_status",  # will not exist; patch underlying module used inside route
        fake_get_status,
        raising=False,
    )
    # Patch the actual background manager function the route imports
    monkeypatch.setattr(
        "tools.background_task_manager.get_task_status",
        fake_get_status,
        raising=False,
    )

    client = app.test_client()
    resp = client.get("/api/data/tasks/status", query_string={"task_id": "ABC123"})
    assert resp.status_code == 200
    data = resp.get_json()
    assert data.get("success") is True
    assert data["task"]["task_id"] == "ABC123"
    assert data["task"]["status"] == "running"


def test_task_status_missing_id(app):
    client = app.test_client()
    resp = client.get("/api/data/tasks/status")
    assert resp.status_code == 400
    data = resp.get_json()
    assert data.get("success") is False
    assert "task_id is required" in data.get("error", "")


def test_task_status_not_found(app, monkeypatch):
    def fake_get_status(task_id: str):
        return None

    monkeypatch.setattr(
        "tools.background_task_manager.get_task_status",
        fake_get_status,
        raising=False,
    )

    client = app.test_client()
    resp = client.get("/api/data/tasks/status", query_string={"task_id": "ZZZ"})
    assert resp.status_code == 404
    data = resp.get_json()
    assert data.get("success") is False
    assert data.get("task_id") == "ZZZ"


essential_active = {"T1": {"task_id": "T1", "status": "running"}}

essential_recent = {"T0": {"task_id": "T0", "status": "completed"}}


def test_tasks_active(app, monkeypatch):
    monkeypatch.setattr(
        "tools.background_task_manager.list_active_tasks",
        lambda: essential_active,
        raising=False,
    )
    client = app.test_client()
    resp = client.get("/api/data/tasks/active")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data.get("success") is True
    assert data.get("active") == essential_active


def test_tasks_recent(app, monkeypatch):
    monkeypatch.setattr(
        "tools.background_task_manager.list_recent_tasks",
        lambda limit=10: essential_recent,
        raising=False,
    )
    client = app.test_client()
    resp = client.get("/api/data/tasks/recent", query_string={"limit": 5})
    assert resp.status_code == 200
    data = resp.get_json()
    assert data.get("success") is True
    assert data.get("recent") == essential_recent
    assert data.get("limit") == 5
