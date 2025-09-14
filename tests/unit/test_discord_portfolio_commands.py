import asyncio
from datetime import datetime
from pathlib import Path
import importlib.util
import sys

import pytest

# Prepare isolated module loading without executing services/__init__.py
PROJECT_ROOT = Path(__file__).resolve().parents[2]

PORTFOLIO_COMMANDS_PATH = PROJECT_ROOT / "services" / "discord" / "discord_portfolio_commands.py"
SECURITY_MANAGER_PATH = PROJECT_ROOT / "services" / "discord" / "discord_security_manager.py"

from types import ModuleType

def ensure_pkg(name: str):
    if name not in sys.modules:
        pkg = ModuleType(name)
        pkg.__path__ = []  # mark as package
        sys.modules[name] = pkg
    return sys.modules[name]

# Create stub packages so relative imports resolve
ensure_pkg("services")
ensure_pkg("services.discord")

def load_as_pkg(module_name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(module_name, str(file_path))
    mod = importlib.util.module_from_spec(spec)
    parent = module_name.rsplit(".", 1)[0]
    mod.__package__ = parent
    sys.modules[module_name] = mod
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod

mod_sec = load_as_pkg("services.discord.discord_security_manager", SECURITY_MANAGER_PATH)
mod_port = load_as_pkg("services.discord.discord_portfolio_commands", PORTFOLIO_COMMANDS_PATH)

PortfolioRebalanceCommands = mod_port.PortfolioRebalanceCommands
DiscordSecurityManager = mod_sec.DiscordSecurityManager
SecurityLevel = mod_sec.SecurityLevel


class FakeUser:
    def __init__(self, user_id: int, display_name: str):
        self.id = user_id
        self.display_name = display_name
        self.mention = f"<@{user_id}>"


class FakeResponse:
    def __init__(self):
        self.sent = []
        self.deferred = False

    async def send_message(self, content=None, embed=None, ephemeral=False):
        self.sent.append({"content": content, "embed": embed, "ephemeral": ephemeral})

    async def defer(self, thinking=False):
        self.deferred = True


class FakeFollowup:
    def __init__(self, response: FakeResponse):
        self.response = response

    async def send(self, content=None, embed=None, ephemeral=False):
        await self.response.send_message(content=content, embed=embed, ephemeral=ephemeral)


class FakeInteraction:
    def __init__(self, user: FakeUser):
        self.user = user
        self.response = FakeResponse()
        self.followup = FakeFollowup(self.response)


class FakeBot:
    pass


class DummyOrchestrator:
    def __init__(self, message: str = "OK"):
        self.message = message
        self.last_state = None
        self.invocations = 0

    def invoke(self, state, config):
        self.invocations += 1
        self.last_state = state
        # Mimic LangChain-style state messages
        class Msg:
            def __init__(self, content):
                self.content = content
        return {"messages": [Msg(self.message)]}


@pytest.fixture()
def portfolio_cog(tmp_path, monkeypatch):
    # Ensure isolated security config and set primary admin
    cfg_path = tmp_path / "discord_security.json"
    monkeypatch.setenv("DISCORD_ADMIN_USER_IDS", "711687371325964288")

    # Create cog with injected orchestrator and security manager
    sec_mgr = DiscordSecurityManager(config_path=str(cfg_path))
    orch = DummyOrchestrator(message="Portfolio OK")

    cog = PortfolioRebalanceCommands(bot=FakeBot(), orchestrator_agent=orch, orchestrator_config={})
    # Replace the security manager with our isolated one
    cog.security_manager = sec_mgr
    return cog, sec_mgr


def test_request_rebalance_generates_session_and_calls_orchestrator(portfolio_cog):
    cog, sec_mgr = portfolio_cog

    # Register user (AUTH level)
    user = FakeUser(1001, "TraderAuth")
    sec_mgr.register_user(user.id, user.display_name, SecurityLevel.AUTHENTICATED)

    interaction = FakeInteraction(user=user)

    asyncio.run(cog.request_rebalance.callback(
        cog,
        interaction,
        strategy_type="balanced",
        risk_level="medium",
        target_amount=0.0,
    ))

    # Should have deferred and then sent an embed with session info
    assert interaction.response.deferred is True
    sent = interaction.response.sent
    assert len(sent) >= 1
    assert sent[-1]["embed"] is not None
    # Verify a session was created
    assert any(sid.startswith("rebalance_") for sid in cog.active_rebalances.keys())


def test_execute_rebalance_requires_trading_auth_and_valid_session(portfolio_cog):
    cog, sec_mgr = portfolio_cog

    # Seed user as AUTH + TRADING
    user = FakeUser(2002, "TraderPriv")
    sec_mgr.register_user(user.id, user.display_name, SecurityLevel.AUTHENTICATED)
    sec_mgr.config.setdefault("trading_users", []).append(str(user.id))
    sec_mgr._save_security_config(sec_mgr.config)

    # Prepare a generated strategy/session
    session_id = "rebalance_2002_1234567890"
    cog.active_rebalances[session_id] = {
        "user_id": user.id,
        "strategy_type": "balanced",
        "risk_level": "medium",
        "target_amount": 0.0,
        "generated_at": datetime.now(),
        "orchestrator_state": {"agent_results": {}},
        "status": "strategy_generated",
    }

    # Execute
    interaction = FakeInteraction(user=user)
    asyncio.run(cog.execute_rebalance.callback(cog, interaction, session_id=session_id))

    # Should have deferred and then sent an embed with execution results
    assert interaction.response.deferred is True
    sent = interaction.response.sent
    assert len(sent) >= 1
    assert sent[-1]["embed"] is not None
    # Session should be marked executed
    assert cog.active_rebalances[session_id]["status"] == "executed"
