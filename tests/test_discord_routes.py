import os
from types import SimpleNamespace


def _make_client(monkeypatch):
    # Use lightweight TEST_MODE to avoid booting services
    monkeypatch.setenv("APP_ENV", "testing")
    import importlib
    mod = importlib.import_module("server.app_enhanced")
    importlib.reload(mod)
    return mod, mod.app.test_client()


def test_discord_send_file_happy_path(monkeypatch, tmp_path):
    mod, client = _make_client(monkeypatch)

    # Create a dummy file under data/
    data_dir = os.path.join(os.getcwd(), "data", "test")
    os.makedirs(data_dir, exist_ok=True)
    rel_path = os.path.join("test", "hello.txt")
    abs_path = os.path.join(os.getcwd(), "data", rel_path)
    with open(abs_path, "w", encoding="utf-8") as f:
        f.write("hi")

    calls = {}

    class DummyDiscord:
        def notify_file(self, path: str, channel_id=None):
            calls["path"] = path
            calls["channel_id"] = channel_id

    # Inject dummy service
    mod.discord_service = DummyDiscord()

    resp = client.post("/api/services/discord/send-file", json={"path": rel_path})
    assert resp.status_code == 200, resp.get_data(as_text=True)
    data = resp.get_json()
    assert data["success"] is True
    assert calls.get("path", "").endswith(rel_path)


def test_discord_send_file_missing_service(monkeypatch):
    mod, client = _make_client(monkeypatch)
    # Ensure service missing
    mod.discord_service = None
    resp = client.post("/api/services/discord/send-file", json={"path": "test/x.txt"})
    assert resp.status_code == 503
    data = resp.get_json()
    assert data["success"] is False


def test_discord_send_file_invalid_path(monkeypatch):
    mod, client = _make_client(monkeypatch)
    mod.discord_service = SimpleNamespace(notify_file=lambda *a, **k: None)
    resp = client.post("/api/services/discord/send-file", json={"path": "../secrets.txt"})
    assert resp.status_code == 400


def test_discord_send_file_not_found(monkeypatch):
    mod, client = _make_client(monkeypatch)
    mod.discord_service = SimpleNamespace(notify_file=lambda *a, **k: None)
    resp = client.post("/api/services/discord/send-file", json={"path": "missing/nope.csv"})
    assert resp.status_code == 404

