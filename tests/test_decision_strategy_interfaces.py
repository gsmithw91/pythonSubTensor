import os
import json
from pathlib import Path


def test_strategy_generate_and_convert_with_mocks(tmp_path, monkeypatch):
    # Isolate strategy dir
    from tools import tools_strategy as strategy
    strategy.STRATEGY_DIR = tmp_path / "strategies"
    strategy.STRATEGY_DIR.mkdir(parents=True, exist_ok=True)

    # Trigger fallback generation path (no LLM, no analysis needed)
    monkeypatch.setenv("MOCK_STAKE_EXEC", "1")

    res = strategy.generate_investment_strategy.invoke({
        "strategy_type": "balanced",
        "risk_tolerance": "moderate",
        "investment_amount": 1.2,
        "netuids": [82, 94],
        "top_n": 2,
    })
    assert res["success"] is True
    strat = res["strategy"] if "strategy" in res else res
    assert strat.get("investment_amount") == 1.2
    assert set(strat.get("allocation", {}).keys()) == {"82", "94"}

    # Convert to staking actions (no wallet needed)
    from tools import tools_decision as decision
    conv = decision.convert_strategy_to_staking_actions.invoke({
        "strategy": strat,
        "available_subnets": [82, 94],
        "current_wallet_balance": 5.0,
        "diversification_mode": "equal_weight",
    })
    assert conv["success"] is True
    actions = conv["staking_actions"]["actions"]
    assert len(actions) >= 2
    assert all(a.get("action_type") in ("STAKE_ADD", "STAKE_ADD_SCHEDULED") for a in actions)

    # Basic decision validation
    val = decision.validate_decision_criteria.invoke({
        "strategy_or_actions": {"actions": actions},
        "max_positions": 10,
        "min_per_position_tao": 0.000001,
    })
    assert val["success"] is True
    assert val["validation"]["is_valid"] is True

    # Execute (dry run)
    exe = decision.execute_investment_decision.invoke({
        "staking_actions": conv["staking_actions"],
        "dry_run": True,
    })
    assert exe["success"] is True
    assert exe["execution_result"]["dry_run"] is True


def test_strategy_save_load_list(tmp_path, monkeypatch):
    from tools import tools_strategy as strategy
    strategy.STRATEGY_DIR = tmp_path / "strategies"
    strategy.STRATEGY_DIR.mkdir(parents=True, exist_ok=True)

    sample = {
        "strategy_id": "strategy_test",
        "strategy_type": "balanced",
        "risk_tolerance": "moderate",
        "investment_amount": 2.5,
        "recommendations": [],
    }
    save = strategy.save_strategy.invoke({"strategy": sample, "filename": "strategy_test.json"})
    assert save["success"] is True
    path = save["file_path"]

    load = strategy.load_strategy.invoke({"strategy_file_path": path})
    assert load["success"] is True
    assert load["strategy"]["strategy_id"] == "strategy_test"

    lst = strategy.list_available_strategies.invoke({})
    assert lst["success"] is True
    assert lst["count"] >= 1


def test_decision_load_strategy_for_execution(tmp_path):
    # Create minimal strategy file
    strat_path = tmp_path / "exec_strategy.json"
    with open(strat_path, "w") as f:
        json.dump({"strategy_id": "s1", "investment_amount": 1.0, "recommendations": []}, f)

    from tools import tools_decision as decision
    res = decision.load_strategy_for_execution.invoke({"strategy_file_path": str(strat_path)})
    assert res["success"] is True


def test_decision_rebalance_and_strategy_eval_and_update():
    # Minimal target strategy and current portfolio
    target = {"strategy_id": "sA", "investment_amount": 5.0}
    current = {"total_staked_tao": 3.0}

    from tools import tools_decision as decision
    reb = decision.calculate_rebalancing_needs.invoke({
        "target_strategy": target,
        "current_portfolio": current,
    })
    assert reb["success"] is True
    plan = reb["rebalancing_plan"]
    assert plan["summary"]["stakes_to_add"] == 1
    assert plan["summary"]["net_tao_change"] == 2.0

    # Evaluate a tiny strategy
    from tools import tools_strategy as strategy
    tiny = {
        "strategy_id": "sEval",
        "strategy_type": "balanced",
        "risk_tolerance": "moderate",
        "investment_amount": 1.0,
        "recommendations": [],
        "allocation": {}
    }
    ev = strategy.evaluate_strategy_performance.invoke({"strategy": tiny})
    assert ev["success"] is True
    assert "evaluation" in ev and "scores" in ev["evaluation"]

    # Update parameters
    upd = strategy.update_strategy_params.invoke({
        "strategy": tiny,
        "risk_tolerance": "high",
        "investment_amount": 2.0,
        "allocation_adjustments": {"BUY": 1.0},
    })
    assert upd["success"] is True
    assert upd["strategy"]["risk_tolerance"] == "high"
    assert upd["strategy"]["investment_amount"] == 2.0


def test_integration_generate_convert_validate_save_load(tmp_path, monkeypatch):
    # Strategy dir isolation
    from tools import tools_strategy as strategy
    strategy.STRATEGY_DIR = tmp_path / "strategies"
    strategy.STRATEGY_DIR.mkdir(parents=True, exist_ok=True)

    # Generate
    monkeypatch.setenv("MOCK_STAKE_EXEC", "1")
    gen = strategy.generate_investment_strategy.invoke({
        "investment_amount": 1.5,
        "netuids": [82, 94],
        "top_n": 2,
    })
    assert gen["success"] is True
    strat = gen.get("strategy") or gen

    # Convert
    from tools import tools_decision as decision
    conv = decision.convert_strategy_to_staking_actions.invoke({"strategy": strat, "available_subnets": [82, 94]})
    assert conv["success"] is True
    sa = conv["staking_actions"]

    # Validate
    feas = decision.validate_execution_feasibility.invoke({
        "staking_actions": sa,
        "wallet_balance": 10.0,
        "min_stake_amount": 0.000001,
    })
    assert feas["success"] is True
    assert feas["validation"]["is_feasible"] is True

    # Save strategy and load again
    saved = strategy.save_strategy.invoke({"strategy": strat, "filename": "flow.json"})
    assert saved["success"] is True
    loaded = strategy.load_strategy.invoke({"strategy_file_path": saved["file_path"]})
    assert loaded["success"] is True
