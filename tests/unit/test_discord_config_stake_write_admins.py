import os
import importlib
import os
import sys
import pytest

MODULE_PATH = "services.discord.discord_bot_config"

# Ensure project root on sys.path for MCP/CI environments
PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

def _import_bot_config_module():
    try:
        return importlib.import_module(MODULE_PATH)
    except ModuleNotFoundError:
        import importlib.util as importlib_util
        cfg_path = os.path.join(PROJECT_ROOT, "services", "discord", "discord_bot_config.py")
        spec = importlib_util.spec_from_file_location(MODULE_PATH, cfg_path)
        mod = importlib_util.module_from_spec(spec)
        assert spec and spec.loader
        spec.loader.exec_module(mod)  # type: ignore[attr-defined]
        return mod

@pytest.fixture(autouse=True)
def clear_env(monkeypatch):
    # Clear relevant env before each test
    keys = [
        "DISCORD_STAKE_WRITE_ADMIN_USER_IDS",
        "DISCORD_ADMIN_USER_IDS",
        "DISCORD_BOT_TOKEN",
    ]
    for k in keys:
        monkeypatch.delenv(k, raising=False)
    # Minimal token to allow config init
    monkeypatch.setenv("DISCORD_BOT_TOKEN", "dummy")
    yield


def _patch_loader_funcs(monkeypatch, mod, top_level_ids=None, access_ids=None, admin_ids=None):
    """Patch helper functions on the module to simulate YAML values without reloading."""
    def fake_parse_int_list_from_env_or_config(config_path, env_var, default=""):
        # If env var is set, honor it (the code under test prioritizes env first)
        ev = os.getenv(env_var) if env_var else None
        if ev:
            return [int(x.strip()) for x in ev.split(",") if x.strip()]
        # Simulate YAML keys by their config_path
        if config_path == "discord.stake_write_admin_user_ids" and top_level_ids is not None:
            return list(top_level_ids)
        if config_path == "discord.access.stake_write_admin_user_ids" and access_ids is not None:
            return list(access_ids)
        if config_path == "discord.access.admin_user_ids" and admin_ids is not None:
            return list(admin_ids)
        return []

    monkeypatch.setattr(mod, "parse_int_list_from_env_or_config", fake_parse_int_list_from_env_or_config, raising=True)
    monkeypatch.setattr(mod, "get_services_config", lambda *a, **kw: kw.get("default", "http://127.0.0.1:5001"), raising=False)
    monkeypatch.setattr(mod, "get_services_config_bool", lambda *a, **kw: kw.get("default", False), raising=False)
    monkeypatch.setattr(mod, "get_services_config_int", lambda *a, **kw: kw.get("default", 60), raising=False)
    return mod


def test_stake_write_admins_precedence_env_overrides(monkeypatch):
    # Env should win even if YAML would provide other IDs
    monkeypatch.setenv("DISCORD_STAKE_WRITE_ADMIN_USER_IDS", "1,2,3")
    mod = _import_bot_config_module()
    _patch_loader_funcs(monkeypatch, mod, top_level_ids=[4,5], access_ids=[6], admin_ids=[7])

    cfg = mod.DiscordBotConfig.from_environment()
    assert cfg.stake_write_admin_ids == [1,2,3]


def test_stake_write_admins_precedence_access_key(monkeypatch):
    # No env; use legacy YAML key discord.access.stake_write_admin_user_ids
    mod = _import_bot_config_module()
    _patch_loader_funcs(monkeypatch, mod, top_level_ids=[4,5], access_ids=[6,7], admin_ids=[8,9])

    cfg = mod.DiscordBotConfig.from_environment()
    assert cfg.stake_write_admin_ids == [6,7]


def test_stake_write_admins_precedence_top_level_key(monkeypatch):
    # No env, no access legacy; use top-level YAML discord.stake_write_admin_user_ids
    mod = _import_bot_config_module()
    _patch_loader_funcs(monkeypatch, mod, top_level_ids=[42, 99], access_ids=[], admin_ids=[7])

    cfg = mod.DiscordBotConfig.from_environment()
    assert cfg.stake_write_admin_ids == [42, 99]


def test_stake_write_admins_fallback_to_admin_user_ids(monkeypatch):
    # No env, no YAML keys; fallback to admin_user_ids
    mod = _import_bot_config_module()
    _patch_loader_funcs(monkeypatch, mod, top_level_ids=[], access_ids=[], admin_ids=[711687371325964288, 208658382272462849])

    cfg = mod.DiscordBotConfig.from_environment()
    assert cfg.stake_write_admin_ids == [711687371325964288, 208658382272462849]
