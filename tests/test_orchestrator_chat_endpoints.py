import json
import types

import pytest


class _FakeMsg:
    def __init__(self, content: str, tool_calls=None):
        self.content = content
        self.tool_calls = tool_calls or []


class _FakeAgent:
    def __init__(self):
        pass

    def invoke(self, state, config):
        # Simulate a tool call and append to execution_history
        tc = {"name": "list_available_agents", "args": {}}
        state.setdefault("messages", []).append(_FakeMsg("Here are the agents:", [tc]))
        state.setdefault("execution_history", []).append({
            "timestamp": "2025-01-01T00:00:00Z",
            "tool": tc["name"],
            "args": tc["args"],
            "workflow_id": state.get("active_workflow_id")
        })
        return state


@pytest.fixture
def app(monkeypatch):
    # Monkeypatch the orchestrator builder used by the chat endpoints
    import agents.orchestrator_agent as orch_mod
    monkeypatch.setattr(orch_mod, "build_orchestrator_agent", lambda: (_FakeAgent(), {"recursion_limit": 50}))

    # Build a Flask app with orchestrator blueprint via factory
    from server.app_factory import create_app
    app = create_app()
    app.testing = True
    return app


def test_chat_start_and_message_and_session_inspect(app):
    client = app.test_client()

    # Start a chat session
    rv = client.post('/api/orchestrator/chat/start')
    assert rv.status_code == 200
    data = rv.get_json()
    assert data and data.get('success') is True
    session_id = data.get('session_id')
    assert session_id

    # Send a message
    rv2 = client.post('/api/orchestrator/chat/message', data=json.dumps({
        "session_id": session_id,
        "message": "List available agents"
    }), content_type='application/json')
    assert rv2.status_code == 200
    res2 = rv2.get_json()
    assert res2 and res2.get('success') is True
    assert isinstance(res2.get('response', ''), str)
    # Our fake agent should produce one tool call
    assert isinstance(res2.get('tool_calls'), list)
    assert len(res2['tool_calls']) >= 1
    assert res2['tool_calls'][0]['name'] == 'list_available_agents'

    # Inspect session
    rv3 = client.get(f'/api/orchestrator/chat/session/{session_id}')
    assert rv3.status_code == 200
    res3 = rv3.get_json()
    assert res3 and res3.get('success') is True
    summary = res3.get('summary') or {}
    tail = summary.get('execution_history_tail') or []
    assert isinstance(tail, list)
    assert any(row.get('tool') == 'list_available_agents' for row in tail)
