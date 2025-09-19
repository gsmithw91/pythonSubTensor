import json
import types
import importlib

import pytest


class _FakeMsg:
    def __init__(self, content: str, tool_calls=None):
        self.content = content
        self.tool_calls = tool_calls or []


class _FakeAgent:
    def invoke(self, state, cfg=None):
        # Append a simple assistant response
        state.setdefault('messages', []).append(_FakeMsg("fake-agent: ok"))
        return state


@pytest.fixture
def app(monkeypatch):
    # Monkeypatch importlib.import_module to return a fake module for our agent
    real_import_module = importlib.import_module

    def _fake_import(name, package=None):
        if name == 'fake_agent_mod':
            mod = types.SimpleNamespace()
            def build_fake():
                return _FakeAgent(), {}
            mod.build_fake = build_fake
            return mod
        return real_import_module(name, package)

    monkeypatch.setattr(importlib, 'import_module', _fake_import)

    # Add a fake agent to the orchestrator registry
    import tools.tools_orchestrator as orch_tools
    reg = dict(orch_tools.AGENT_REGISTRY)
    reg['fake_agent'] = {
        'module': 'fake_agent_mod',
        'build_function': 'build_fake',
        'capabilities': ['fake'],
        'input_types': ['text'],
        'output_types': ['text'],
        'description': 'Fake test agent'
    }
    monkeypatch.setattr(orch_tools, 'AGENT_REGISTRY', reg, raising=True)

    # Build app via factory so orchestrator blueprint is registered
    from server.app_factory import create_app
    app = create_app()
    app.testing = True
    return app


def test_agent_chat_start_and_message(app):
    client = app.test_client()

    # Start fake agent chat
    rv = client.post('/api/orchestrator/agent/chat/start', json={
        'agent_name': 'fake_agent'
    })
    assert rv.status_code == 200
    data = rv.get_json()
    assert data.get('success') is True
    sid = data.get('session_id')
    assert sid

    # Send a message
    rv2 = client.post('/api/orchestrator/agent/chat/message', json={
        'session_id': sid,
        'message': 'hello'
    })
    assert rv2.status_code == 200
    res2 = rv2.get_json()
    assert res2.get('success') is True
    assert isinstance(res2.get('response', ''), str)


def test_orchestrator_chat_force_agent(app):
    client = app.test_client()

    # Start orchestrator chat
    rv = client.post('/api/orchestrator/chat/start')
    assert rv.status_code == 200
    sess = rv.get_json()
    assert sess.get('success') is True
    sid = sess.get('session_id')
    assert sid

    # Force-route to fake_agent deterministically
    rv2 = client.post('/api/orchestrator/chat/message', json={
        'session_id': sid,
        'message': 'do something',
        'force_agent': 'fake_agent'
    })
    assert rv2.status_code == 200
    res2 = rv2.get_json()
    assert res2.get('success') is True
    assert isinstance(res2.get('response', ''), str)


def test_forced_route_paper_agent_includes_user_id(app, monkeypatch):
    """Ensure that forced routing to paper_trading_agent passes user_id to execute_agent_command."""
    # Patch execute_agent_command to capture parameters
    import tools.tools_orchestrator as orch
    captured = {}

    class _DummyExec:
        def invoke(self, payload):
            # payload: {agent_name, command, parameters, timeout}
            nonlocal captured
            captured.update(payload)
            # Return result with a response field
            return {
                "success": True,
                "message": "ok",
                "data": {"raw_result": {"response": "ok", "echo": payload}}
            }

    monkeypatch.setattr(orch, 'execute_agent_command', _DummyExec())

    client = app.test_client()
    # Start orchestrator chat
    rv = client.post('/api/orchestrator/chat/start')
    assert rv.status_code == 200
    sess = rv.get_json()
    assert sess.get('success') is True
    sid = sess.get('session_id')
    assert sid

    # Force-route to paper_trading_agent with explicit user_id
    user_id = '1234567890'
    rv2 = client.post('/api/orchestrator/chat/message', json={
        'session_id': sid,
        'message': 'show my paper wallet',
        'force_agent': 'paper_trading_agent',
        'user_id': user_id,
    })
    assert rv2.status_code == 200
    res2 = rv2.get_json()
    assert res2.get('success') is True
    # Validate captured payload
    assert captured.get('agent_name') == 'paper_trading_agent'
    assert isinstance(captured.get('parameters'), dict)
    assert str(captured['parameters'].get('user_id')) == user_id
