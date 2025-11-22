import pytest

from server.app_factory import create_app
import tools.tools_orchestrator as orchestrator_tools
import tools.tool_invoke as invoke_mod


@pytest.fixture(scope="module")
def app():
    app = create_app()
    app.config.update({"TESTING": True})
    return app


@pytest.fixture()
def client(app):
    return app.test_client()


def test_workflow_run_route_success(client, monkeypatch):
    calls = {"create": 0, "execute": 0, "status": 0}

    def fake_create_workflow_state_enhanced(workflow_name: str, **kwargs):
        calls["create"] += 1
        assert workflow_name == "mock_workflow"
        return {"workflow_id": "wf-test", "workflow_state": {"total_steps": 2}}

    def fake_execute_workflow_step_enhanced(workflow_id: str, step_number=None):
        calls["execute"] += 1
        assert workflow_id == "wf-test"
        if calls["execute"] == 1:
            return {"workflow_status": "running", "next_step": 2}
        return {"workflow_status": "completed", "next_step": None}

    def fake_get_workflow_status_enhanced(workflow_id: str):
        calls["status"] += 1
        assert workflow_id == "wf-test"
        return {
            "status": "completed",
            "shared_context": {"execution_plan": {"actions": []}},
        }

    def fake_call_tool(func, payload):
        if func is fake_create_workflow_state_enhanced:
            return fake_create_workflow_state_enhanced(**payload)
        if func is fake_execute_workflow_step_enhanced:
            return fake_execute_workflow_step_enhanced(**payload)
        if func is fake_get_workflow_status_enhanced:
            return fake_get_workflow_status_enhanced(**payload)
        raise AssertionError(f"Unexpected function {func}")

    monkeypatch.setattr(
        orchestrator_tools, "create_workflow_state_enhanced", fake_create_workflow_state_enhanced
    )
    monkeypatch.setattr(
        orchestrator_tools, "execute_workflow_step_enhanced", fake_execute_workflow_step_enhanced
    )
    monkeypatch.setattr(
        orchestrator_tools, "get_workflow_status_enhanced", fake_get_workflow_status_enhanced
    )
    monkeypatch.setattr(invoke_mod, "call_tool", fake_call_tool)

    response = client.post(
        "/api/orchestrator/workflow/run",
        json={"workflow_name": "mock_workflow"},
    )
    assert response.status_code == 200
    data = response.get_json()
    assert data["success"] is True
    assert data["workflow_id"] == "wf-test"
    assert data["status"]["status"] == "completed"
    assert calls == {"create": 1, "execute": 2, "status": 1}


def test_workflow_run_route_creation_failure(client, monkeypatch):
    def fake_create_workflow_state_enhanced(**kwargs):
        return {"error": "boom"}

    def fake_call_tool(func, payload):
        assert func is fake_create_workflow_state_enhanced
        return fake_create_workflow_state_enhanced(**payload)

    monkeypatch.setattr(
        orchestrator_tools, "create_workflow_state_enhanced", fake_create_workflow_state_enhanced
    )
    monkeypatch.setattr(invoke_mod, "call_tool", fake_call_tool)

    response = client.post(
        "/api/orchestrator/workflow/run",
        json={"workflow_name": "mock_workflow"},
    )
    assert response.status_code == 400
    data = response.get_json()
    assert data["success"] is False
    assert "error" in data
