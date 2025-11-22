import json
from pathlib import Path
import os
import shutil

from tools.tools_stake_decisions import list_pending_stake_decisions


def test_list_pending_stake_decisions_finds_pending(monkeypatch, tmp_path: Path):
    # Arrange: switch working directory to temp to isolate filesystem side-effects
    monkeypatch.chdir(tmp_path)
    decisions_dir = tmp_path / "data" / "decisions"
    decisions_dir.mkdir(parents=True, exist_ok=True)

    decision = {
        "decision_id": "decision_123",
        "strategy_id": "strategy_abc",
        "created_at": "2025-01-01T12:00:00",
        "actions": [
            {"status": "pending", "execution_time": "immediate"},
            {"status": "executed", "execution_time": "immediate"},
            {"status": "pending", "execution_time": "scheduled"},
        ],
        "total_investment": 1.0,
    }
    fpath = decisions_dir / "decision_123.json"
    with open(fpath, "w") as f:
        json.dump(decision, f)

    # Act
    res = list_pending_stake_decisions()

    # Assert
    assert isinstance(res, dict)
    assert res.get("success") is True
    decisions = res.get("decisions") or []
    assert len(decisions) == 1
    item = decisions[0]
    assert item.get("decision_id") == "decision_123"
    assert item.get("pending_actions") == 2
    assert item.get("immediate_actions") == 1
