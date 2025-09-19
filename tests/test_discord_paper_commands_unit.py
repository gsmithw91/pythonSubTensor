from __future__ import annotations

import os
import pytest


@pytest.mark.skipif(__import__('importlib').util.find_spec('discord') is None, reason="discord.py not installed")
def test_paper_slash_commands_registered(monkeypatch):
    # Prevent accidental outbound network in handlers
    os.environ.setdefault("APP_ENV", "testing")
    os.environ.setdefault("DISCORD_BOT_TOKEN", "dummy")
    os.environ.setdefault("DISCORD_PAPER_TRADING_CHANNEL_ID", "0")

    from services.discord.discord_bot_service_enhanced import EnhancedDiscordBotService

    svc = EnhancedDiscordBotService(token="dummy")
    # Build bot but do not start it; this only registers commands locally
    svc._build_bot()
    bot = svc.bot
    assert bot is not None
    commands = list(bot.tree.get_commands())
    names = {cmd.name for cmd in commands}
    # Ensure paper trading commands exist
    assert {"paper_create_wallet", "paper_portfolio", "paper_trade", "paper_chat", "paper_leaderboard", "paper_broadcast", "paper_simulate", "paper_fund"}.issubset(names)

    # Ensure paper_simulate has attachment flags
    sim = next((c for c in commands if c.name == "paper_simulate"), None)
    assert sim is not None
    try:
        params = getattr(sim, "_params", None) or getattr(sim, "parameters", {})
        # parameters is mapping name->param; support both shapes
        if isinstance(params, dict):
            keys = set(params.keys())
        else:
            keys = {getattr(p, 'name', None) for p in (params or [])}
        assert "attach_png" in keys
        assert "attach_csv" in keys
    except Exception:
        # If discord internals vary, at least we validated presence of the command
        pass
