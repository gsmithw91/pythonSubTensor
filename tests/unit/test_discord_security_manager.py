import os
import json
from pathlib import Path
import importlib.util
import sys

import pytest

# Load the module directly from file to avoid package-level side effects in services/__init__.py
PROJECT_ROOT = Path(__file__).resolve().parents[2]
SECURITY_MANAGER_PATH = PROJECT_ROOT / "services" / "discord" / "discord_security_manager.py"

spec = importlib.util.spec_from_file_location(
    "discord_security_manager", str(SECURITY_MANAGER_PATH)
)
mod = importlib.util.module_from_spec(spec)
sys.modules["discord_security_manager"] = mod
assert spec and spec.loader
spec.loader.exec_module(mod)

DiscordSecurityManager = mod.DiscordSecurityManager
SecurityLevel = mod.SecurityLevel


@pytest.fixture()
def temp_security_config(tmp_path, monkeypatch):
    # Ensure a clean temp config file and set primary admin in env
    cfg_path = tmp_path / "discord_security.json"
    monkeypatch.setenv("DISCORD_ADMIN_USER_IDS", "711687371325964288")
    yield str(cfg_path)


def test_primary_admin_persisted_and_seeded(temp_security_config):
    mgr = DiscordSecurityManager(config_path=temp_security_config)

    # Config persisted with primary admin
    assert mgr.config.get("primary_admin_id") == "711687371325964288"
    assert "711687371325964288" in mgr.config.get("admin_users", [])


def test_only_primary_admin_can_grant_admin(temp_security_config):
    mgr = DiscordSecurityManager(config_path=temp_security_config)

    # Non-primary attempts to grant admin
    success, msg = mgr.register_user(
        user_id=12345,
        user_name="testuser",
        security_level=SecurityLevel.ADMIN,
        requester_id=999,  # not primary
    )
    assert success is False
    assert "Only the primary admin" in msg

    # Primary admin grants admin
    success, msg = mgr.register_user(
        user_id=12345,
        user_name="testuser",
        security_level=SecurityLevel.ADMIN,
        requester_id=711687371325964288,
    )
    assert success is True
    assert "Successfully registered" in msg
    assert "12345" in mgr.config.get("admin_users", [])


def test_is_primary_admin_helper(temp_security_config):
    mgr = DiscordSecurityManager(config_path=temp_security_config)
    assert mgr.is_primary_admin(711687371325964288) is True
    assert mgr.is_primary_admin(42) is False


def test_authenticated_registration_unrestricted(temp_security_config):
    mgr = DiscordSecurityManager(config_path=temp_security_config)
    success, msg = mgr.register_user(2222, "basic_user", SecurityLevel.AUTHENTICATED)
    assert success is True
    assert "2222" in mgr.config.get("authorized_users", [])
