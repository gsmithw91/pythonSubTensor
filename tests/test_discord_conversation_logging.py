import json
import os
import sys
from pathlib import Path


# Ensure project root on path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def test_discord_conversation_logging_file_created(tmp_path, monkeypatch):
    # Point discord conversation log to a temp file
    convo_log = tmp_path / "discord_conversation.log"
    monkeypatch.setenv("DISCORD_CONVO_LOG_FILE", str(convo_log))

    # Use console format for easier debug, but it shouldn't affect convo file
    monkeypatch.setenv("LOG_FORMAT", "json")

    from config.logging_config import setup_logging
    import logging

    setup_logging()

    # Emit a conversation log line via the dedicated logger namespace
    lg = logging.getLogger("discord_conversation.test")
    lg.info("hello world", extra={"extra": {"user_id": 123, "channel_id": 456}})

    # Ensure the file exists and contains JSON line with our message
    assert convo_log.exists()
    txt = convo_log.read_text(encoding="utf-8").strip().splitlines()
    assert len(txt) >= 1
    last = json.loads(txt[-1])
    assert last.get("message") == "hello world"
    # Our extras should have passed through
    assert last.get("user_id") == 123
    assert last.get("channel_id") == 456

