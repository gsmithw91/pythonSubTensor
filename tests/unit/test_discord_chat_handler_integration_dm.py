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
        import importlib.util as importlib_util
        chat_path = os.path.join(PROJECT_ROOT, "services", "discord", "discord_chat_handler.py")
        spec = importlib_util.spec_from_file_location(MODULE_PATH, chat_path)
        mod = importlib_util.module_from_spec(spec)
        assert spec and spec.loader
        spec.loader.exec_module(mod)  # type: ignore[attr-defined]
        return mod

class DummyUser:
    def __init__(self, uid, bot=False):
        self.id = uid
        self.bot = bot
        self.display_name = f"user-{uid}"

class DummyChannel:
    def __init__(self, guild=None):
        self.guild = guild
        self.sent = []
    async def send(self, content=None, embed=None, view=None):
        # Store a tuple for assertions
        self.sent.append({"content": content, "embed": embed, "view": view})
        return SimpleNamespace()  # mimic Message

class DummyTypingCtx:
    async def __aenter__(self):
        return None
    async def __aexit__(self, exc_type, exc, tb):
        return False

class DummyThreadMgr:
    def __init__(self, channel):
        self._channel = channel
        self.session_manager = SimpleNamespace(get_session_id=lambda cid: f"sess-{cid}")
    async def create_thread_if_needed(self, message, bot_user):
        return self._channel
    async def send_typing_indicator(self, channel):
        return DummyTypingCtx()
    def get_effective_channel_id(self, channel):
        return 999

class DummyConfig:
    def __init__(self):
        self.backend_base_url = "http://127.0.0.1:5001"
        self.chat_timeout_seconds = 5
        self.interim_status_enabled = False  # simplify status message path
        self.verbose_tool_calls = False
        # permission settings
        self.admin_user_ids = [111]
        self.stake_write_admin_ids = [111]

# Force AnyIO to use asyncio backend to avoid requiring trio
@pytest.fixture(scope="module")
def anyio_backend():
    return "asyncio"

@pytest.fixture(autouse=True)
def set_timeout_env(monkeypatch):
    monkeypatch.setenv("DISCORD_CHAT_READ_TIMEOUT_BUFFER", "1")
    yield


def _mock_post(monkeypatch):
    sent = {}
    class DummyResp:
        def raise_for_status(self):
            return None
        def json(self):
            return {"response": "Simulated reply", "orchestrator_result": {"ok": True}}
    def fake_post(url, json=None, timeout=None):
        sent["url"] = url
        sent["json"] = json
        sent["timeout"] = timeout
        return DummyResp()
    import requests
    monkeypatch.setattr(requests, "post", fake_post, raising=True)
    return sent

@pytest.mark.anyio
async def test_handle_chat_message_dm_flow(monkeypatch):
    sent = _mock_post(monkeypatch)
    mod = _import_chat_handler_module()

    # Arrange message representing a DM
    user = DummyUser(111)
    channel = DummyChannel(guild=None)
    message = SimpleNamespace(
        content="Can you help me rebalance my portfolio?",
        guild=None,
        author=user,
        channel=channel,
    )

    cfg = DummyConfig()
    thread_mgr = DummyThreadMgr(channel)
    metrics = {"commands": 0, "errors": 0}

    ch = mod.ChatHandler(cfg, thread_mgr, metrics)

    # Act
    await ch.handle_chat_message(message, bot_user=None)

    # Assert: ensure POST hit /api/chat with capabilities
    assert sent["url"].endswith("/api/chat")
    payload = sent["json"]
    assert payload["message"] == message.content
    assert payload["session_id"].startswith("sess-")
    assert payload["context"]["source"] == "discord"
    caps = payload["context"]["capabilities"]
    assert caps.get("dm") is True
    assert caps.get("is_admin") is True
    assert caps.get("can_execute_stake") is True

    # And the reply was sent to the DM channel
    texts = [m["content"] for m in channel.sent if m["content"]]
    assert any("Simulated reply" in t for t in texts)

    # Metrics updated
    assert metrics["commands"] == 1


@pytest.mark.anyio
async def test_handle_chat_message_dm_admin_but_not_stake_writer(monkeypatch):
    sent = _mock_post(monkeypatch)
    mod = _import_chat_handler_module()

    # Arrange DM message from admin 222 who is not a stake-write admin
    user = DummyUser(222)
    channel = DummyChannel(guild=None)
    message = SimpleNamespace(
        content="Let's plan a rebalance (no execute)",
        guild=None,
        author=user,
        channel=channel,
    )

    cfg = DummyConfig()
    cfg.admin_user_ids = [222]           # admin
    cfg.stake_write_admin_ids = [111]    # not included -> cannot execute stake

    thread_mgr = DummyThreadMgr(channel)
    metrics = {"commands": 0, "errors": 0}

    ch = mod.ChatHandler(cfg, thread_mgr, metrics)

    # Act
    await ch.handle_chat_message(message, bot_user=None)

    # Assert
    assert sent["url"].endswith("/api/chat")
    payload = sent["json"]
    caps = payload["context"]["capabilities"]
    assert caps.get("dm") is True
    assert caps.get("is_admin") is True
    assert caps.get("can_execute_stake") is False
    # message still replies
    texts = [m["content"] for m in channel.sent if m["content"]]
    assert any("Simulated reply" in t for t in texts)
    assert metrics["commands"] == 1
