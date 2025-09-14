import os
import sys
from pathlib import Path

import pytest


# Ensure testing environment and project root import path
os.environ.setdefault("APP_ENV", "testing")
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _call_orchestrator(message: str):
    import tools.tools_orchestrator as orchestrator_module
    exec_cmd = getattr(orchestrator_module, 'execute_agent_command')
    payload = {
        "agent_name": "orchestrator",
        "command": "",
        "parameters": {"message": message},
    }
    if hasattr(exec_cmd, 'invoke'):
        return exec_cmd.invoke(payload)
    return exec_cmd(**payload)


def test_orchestrator_stake_intent_monkeypatched(monkeypatch):
    # Monkeypatch btcli_stake_list so we don't depend on any external state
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

    res = _call_orchestrator("can you list what i have staked in my wallet?")

    # Unwrap
    assert isinstance(res, dict)
    assert res.get("success") is True
    msg = res.get("message", "")
    assert "You have" in msg
    # Expect percentage formatting, e.g., 82(60%), 94(40%)
    assert "82(60%)" in msg or "82(60%)" in (res.get("data", {}).get("raw_result", {}).get("summary", ""))
    assert "94(40%)" in msg or "94(40%)" in (res.get("data", {}).get("raw_result", {}).get("summary", ""))

