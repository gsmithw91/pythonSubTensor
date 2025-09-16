import os
from types import SimpleNamespace


def _make_client(monkeypatch):
    # Use lightweight TEST_MODE to avoid booting services
    monkeypatch.setenv("APP_ENV", "testing")
    import importlib
    mod = importlib.import_module("server.app_enhanced")
    importlib.reload(mod)
    return mod, mod.app.test_client()


def test_discord_send_message_happy_path(monkeypatch):
    mod, client = _make_client(monkeypatch)

    calls = {}

    class DummyDiscord:
        def notify_message(self, content: str, channel_id=None):
            calls["content"] = content
            calls["channel_id"] = channel_id

    # Inject dummy service
    mod.discord_service = DummyDiscord()

    resp = client.post("/api/services/discord/send-message", json={"message": "hello world"})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    data = resp.get_json()
    assert data["success"] is True
    assert calls.get("content") == "hello world"


def test_discord_send_message_missing_service(monkeypatch):
    mod, client = _make_client(monkeypatch)
    mod.discord_service = None
    resp = client.post("/api/services/discord/send-message", json={"message": "hi"})
    assert resp.status_code == 503
    data = resp.get_json()
    assert data["success"] is False


def test_discord_send_message_missing_or_too_long(monkeypatch):
    mod, client = _make_client(monkeypatch)
    mod.discord_service = SimpleNamespace(notify_message=lambda *a, **k: None)

    # Missing message
    resp = client.post("/api/services/discord/send-message", json={})
    assert resp.status_code == 400

    # Too long message (enforce default 2000)
    long_msg = "x" * 2001
    resp = client.post("/api/services/discord/send-message", json={"message": long_msg})
    assert resp.status_code == 400

