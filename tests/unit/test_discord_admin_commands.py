import asyncio
from datetime import datetime
from pathlib import Path
import importlib.util
import sys

import pytest

# Prepare isolated module loading without executing services/__init__.py
PROJECT_ROOT = Path(__file__).resolve().parents[2]

ADMIN_COMMANDS_PATH = PROJECT_ROOT / "services" / "discord" / "discord_admin_commands.py"
SECURITY_MANAGER_PATH = PROJECT_ROOT / "services" / "discord" / "discord_security_manager.py"

from types import ModuleType

def ensure_pkg(name: str):
    if name not in sys.modules:
        pkg = ModuleType(name)
        pkg.__path__ = []  # mark as package
        sys.modules[name] = pkg
    return sys.modules[name]

# Create stub packages so relative imports like '.discord_security_manager' resolve
ensure_pkg("services")
ensure_pkg("services.discord")

def load_as_pkg(module_name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(module_name, str(file_path))
    mod = importlib.util.module_from_spec(spec)
    # Set package for relative imports
    parent = module_name.rsplit(".", 1)[0]
    mod.__package__ = parent
    sys.modules[module_name] = mod
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod

mod_sec = load_as_pkg("services.discord.discord_security_manager", SECURITY_MANAGER_PATH)
mod_admin = load_as_pkg("services.discord.discord_admin_commands", ADMIN_COMMANDS_PATH)

AdminManagementCommands = mod_admin.AdminManagementCommands
DiscordSecurityManager = mod_sec.DiscordSecurityManager
SecurityLevel = mod_sec.SecurityLevel


class FakeUser:
    def __init__(self, user_id: int, display_name: str):
        self.id = user_id
        self.display_name = display_name
        self.mention = f"<@{user_id}>"


class FakeResponse:
    def __init__(self):
        self.last_message = None
        self.last_embed = None
        self.kwargs = None

    async def send_message(self, content=None, embed=None, ephemeral=False):
        self.last_message = content
        self.last_embed = embed
        self.kwargs = {"ephemeral": ephemeral}


class FakeInteraction:
    def __init__(self, user: FakeUser):
        self.user = user
        self.response = FakeResponse()


class FakeBot:
    def __init__(self):
        self._users = {}

    def add_user(self, user: FakeUser):
        self._users[user.id] = user

    async def fetch_user(self, user_id: int):
        return self._users.get(user_id, FakeUser(user_id, f"User{user_id}"))


@pytest.fixture()
def security_cog(tmp_path, monkeypatch):
    # Point security manager to a temp config and seed primary admin via env
    cfg_path = tmp_path / "discord_security.json"
    monkeypatch.setenv("DISCORD_ADMIN_USER_IDS", "711687371325964288")

    # Build bot and cog with injected security manager
    bot = FakeBot()
    primary = FakeUser(711687371325964288, "PrimaryAdmin")
    bot.add_user(primary)

    sec_mgr = DiscordSecurityManager(config_path=str(cfg_path))
    cog = AdminManagementCommands(bot, security_manager=sec_mgr)
    return cog, bot, sec_mgr


def test_primary_admin_can_grant_admin(security_cog):
    cog, bot, sec_mgr = security_cog

    target = FakeUser(12345, "TargetUser")
    bot.add_user(target)

    interaction = FakeInteraction(user=FakeUser(711687371325964288, "PrimaryAdmin"))

    asyncio.run(cog.admin_register_user.callback(cog, interaction, user=target, security_level="admin"))

    # Expect success embed and target in admin list
    assert interaction.response.last_embed is not None
    assert "User Registered" in interaction.response.last_embed.title
    assert str(target.id) in sec_mgr.config.get("admin_users", [])


def test_non_primary_admin_cannot_grant_admin(security_cog):
    cog, bot, sec_mgr = security_cog

    non_primary_admin = FakeUser(9999, "SomeAdmin")
    bot.add_user(non_primary_admin)

    # Simulate that user is already an admin (but not primary)
    sec_mgr.config.setdefault("admin_users", []).append(str(non_primary_admin.id))
    sec_mgr._save_security_config(sec_mgr.config)

    target = FakeUser(2222, "TargetUser2")
    bot.add_user(target)

    interaction = FakeInteraction(user=non_primary_admin)

    asyncio.run(cog.admin_register_user.callback(cog, interaction, user=target, security_level="admin"))

    # Expect denial message
    assert interaction.response.last_message is not None
    assert "Only the primary admin" in interaction.response.last_message
    assert str(target.id) not in sec_mgr.config.get("admin_users", [])
