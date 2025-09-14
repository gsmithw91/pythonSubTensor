import os
import importlib
import os
import sys
import pytest
from types import SimpleNamespace

# Ensure project root on sys.path for MCP/CI environments
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

MODULE_PATH = "services.discord.discord_chat_handler"

def _import_chat_handler_module():
    try:
        return importlib.import_module(MODULE_PATH)
    except ModuleNotFoundError:
        # Fallback: import by file path
        import importlib.util as importlib_util
        chat_path = os.path.join(PROJECT_ROOT, "services", "discord", "discord_chat_handler.py")
        spec = importlib_util.spec_from_file_location(MODULE_PATH, chat_path)
        mod = importlib_util.module_from_spec(spec)
        assert spec and spec.loader
        spec.loader.exec_module(mod)  # type: ignore[attr-defined]
        return mod

class DummyConfig:
    def __init__(self, backend_base_url="http://127.0.0.1:5001", chat_timeout_seconds=5):
        self.backend_base_url = backend_base_url
        self.chat_timeout_seconds = chat_timeout_seconds


@pytest.fixture(scope="module")
def anyio_backend():
    # Force AnyIO to use asyncio (avoid trio dependency)
    return "asyncio"


@pytest.fixture(autouse=True)
def ensure_timeout_env(monkeypatch):
    monkeypatch.setenv("DISCORD_CHAT_READ_TIMEOUT_BUFFER", "1")
    yield


def _mock_post(monkeypatch):
    sent = {}
    class DummyResp:
        def __init__(self, payload):
            self._payload = payload
        def raise_for_status(self):
            return None
        def json(self):
            return {"ok": True, "echo": self._payload}

    def fake_post(url, json=None, timeout=None):
        sent["url"] = url
        sent["json"] = json
        sent["timeout"] = timeout
        return DummyResp(json)

    import requests
    monkeypatch.setattr(requests, "post", fake_post, raising=True)
    return sent

@pytest.mark.anyio
async def test_send_orchestrator_request_payload(monkeypatch):
    sent = _mock_post(monkeypatch)
    mod = _import_chat_handler_module()

    cfg = DummyConfig()
    thread_mgr = SimpleNamespace()
    metrics = {}
    ch = mod.ChatHandler(cfg, thread_mgr, metrics)

    caps = {"is_admin": True, "can_execute_stake": False, "dm": True}
    resp = await ch.send_orchestrator_request("rebalance my portfolio", "session-xyz", caps)

    # Validate URL and structure
    assert sent["url"].endswith("/api/chat")
    payload = sent["json"]
    assert payload["message"] == "rebalance my portfolio"
    assert payload["session_id"] == "session-xyz"
    assert "context" in payload
    assert payload["context"].get("source") == "discord"
    assert payload["context"].get("capabilities") == caps


@pytest.mark.anyio
async def test_send_orchestrator_request_default_capabilities(monkeypatch):
    sent = _mock_post(monkeypatch)
    mod = _import_chat_handler_module()

    cfg = DummyConfig()
    thread_mgr = SimpleNamespace()
    metrics = {}
    ch = mod.ChatHandler(cfg, thread_mgr, metrics)

    # No caps -> defaults should be present
    resp = await ch.send_orchestrator_request("ping", "s-2")
    payload = sent["json"]
    caps = payload["context"].get("capabilities")
    assert isinstance(caps, dict)
    # default flags present (values not strictly enforced beyond keys existing)
    assert "can_execute_stake" in caps

@pytest.mark.anyio
async def test_send_orchestrator_request_capabilities_override(monkeypatch):
    sent = _mock_post(monkeypatch)
    mod = _import_chat_handler_module()

    cfg = DummyConfig()
    thread_mgr = SimpleNamespace()
    metrics = {}
    ch = mod.ChatHandler(cfg, thread_mgr, metrics)

    caps = {"is_admin": True, "can_execute_stake": True, "dm": True}
    await ch.send_orchestrator_request("hello", "sess-1", caps)
    payload = sent["json"]
    assert payload["context"]["capabilities"] == caps
