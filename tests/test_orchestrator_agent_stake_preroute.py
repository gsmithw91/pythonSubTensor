import os
import sys
from pathlib import Path

# Ensure testing environment and import path
os.environ.setdefault("APP_ENV", "testing")
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def test_orchestrator_agent_stake_preroute_default(monkeypatch):
    # Monkeypatch btcli stake list to return a fixed portfolio
    import tools.tools_btcli as btcli

    def fake_stake_list(wallet_name=None):
        return {
            "stake_info": {
                "hx1": [
                    {"netuid": 82, "value": 0.6},
                    {"netuid": 94, "value": 0.4},
                ]
            }
        }

    monkeypatch.setattr(btcli, "btcli_stake_list", fake_stake_list, raising=True)

    from agents.orchestrator_agent import build_orchestrator_agent
    agent, config = build_orchestrator_agent()
    state = {
        "messages": [{"role": "user", "content": "can you list what i have staked?"}],
        "workflow_context": {},
        "agent_results": {},
        "execution_history": [],
        "active_workflow_id": None,
    }

    out = agent.invoke(state, config)
    assert out and out.get("messages")
    content = out["messages"][-1].content
    assert "You have" in content
    assert "82(60%)" in content or "94(40%)" in content


def test_orchestrator_agent_stake_preroute_entire_phrase(monkeypatch):
    import tools.tools_btcli as btcli

    def fake_stake_list(wallet_name=None):
        return {"stake_info": {"hx1": [{"netuid": 10, "value": 2.0}, {"netuid": 11, "value": 3.0}]}}

    monkeypatch.setattr(btcli, "btcli_stake_list", fake_stake_list, raising=True)

    from agents.orchestrator_agent import build_orchestrator_agent
    agent, config = build_orchestrator_agent()
    state = {
        "messages": [{"role": "user", "content": "Can you list my entire stake ?"}],
        "workflow_context": {},
        "agent_results": {},
        "execution_history": [],
        "active_workflow_id": None,
    }

    out = agent.invoke(state, config)
    content = out["messages"][-1].content
    assert "You have" in content


def test_orchestrator_agent_stake_preroute_with_wallet(monkeypatch):
    # Monkeypatch btcli to capture passed wallet name
    import tools.tools_btcli as btcli
    called = {"wallet": None}

    def fake_stake_list(wallet_name=None):
        called["wallet"] = wallet_name
        return {"stake_info": {"hx1": [{"netuid": 1, "value": 1.0}]}}

    monkeypatch.setattr(btcli, "btcli_stake_list", fake_stake_list, raising=True)

    from agents.orchestrator_agent import build_orchestrator_agent
    agent, config = build_orchestrator_agent()
    state = {
        "messages": [{"role": "user", "content": "what have i staked in STSCryptoVid"}],
        "workflow_context": {},
        "agent_results": {},
        "execution_history": [],
        "active_workflow_id": None,
    }

    out = agent.invoke(state, config)
    assert out and out.get("messages")
    # Ensure wallet parsed from message was passed through
    assert called["wallet"] == "STSCryptoVid"
