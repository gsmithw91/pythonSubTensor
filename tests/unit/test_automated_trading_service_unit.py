import os
import time
import types
from typing import Any, Dict

import pytest


# Helper: install lightweight stubs in sys.modules for tools the service imports
def _install_strategy_stubs(monkeypatch: pytest.MonkeyPatch, add_actions: int = 2, rem_actions: int = 1):
    import sys

    # Stub tools.tools_strategy.generate_investment_strategy
    mod_strategy = types.ModuleType("tools.tools_strategy")

    def generate_investment_strategy(**kwargs) -> Dict[str, Any]:
        # Minimal successful strategy payload
        return {
            "success": True,
            "strategy": {
                "name": f"test_{kwargs.get('strategy_type','balanced')}",
                "target_timeframe": kwargs.get("target_timeframe", "24h"),
            },
        }

    mod_strategy.generate_investment_strategy = generate_investment_strategy  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "tools.tools_strategy", mod_strategy)

    # Stub tools.tools_decision.convert_strategy_to_staking_actions + validate_execution_feasibility
    mod_decision = types.ModuleType("tools.tools_decision")

    def convert_strategy_to_staking_actions(**kwargs) -> Dict[str, Any]:
        actions = []
        # Add ops
        for i in range(add_actions):
            actions.append({
                "action_type": "stake_add",
                "subnet_id": 100 + i,
                "amount_tao": 0.01 * (i + 1),
            })
        # Remove ops
        for j in range(rem_actions):
            actions.append({
                "action_type": "stake_remove",
                "subnet_id": 200 + j,
                "alpha_amount": 0.02 * (j + 1),
            })
        return {"success": True, "execution_plan": {"actions": actions}}

    def validate_execution_feasibility(**kwargs) -> Dict[str, Any]:
        return {"success": True, "feasible": True}

    mod_decision.convert_strategy_to_staking_actions = convert_strategy_to_staking_actions  # type: ignore[attr-defined]
    mod_decision.validate_execution_feasibility = validate_execution_feasibility  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "tools.tools_decision", mod_decision)

    # Stub tools.tools_stake_enhanced batch ops (should not be called in dry_run)
    mod_stake = types.ModuleType("tools.tools_stake_enhanced")

    def batch_stake_operations(**kwargs) -> Dict[str, Any]:
        return {"success": True, "ops": kwargs.get("operations", [])}

    def batch_stake_remove(**kwargs) -> Dict[str, Any]:
        return {"success": True, "ops": kwargs.get("operations", [])}

    def get_portfolio_status(**kwargs) -> Dict[str, Any]:
        # Used by arbitrage path only; overridden in that test
        return {"data": {"stakes": {}}}

    mod_stake.batch_stake_operations = batch_stake_operations  # type: ignore[attr-defined]
    mod_stake.batch_stake_remove = batch_stake_remove  # type: ignore[attr-defined]
    mod_stake.get_portfolio_status = get_portfolio_status  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "tools.tools_stake_enhanced", mod_stake)

    # Stub services client used by _ensure_minimum_data
    mod_services_client = types.ModuleType("tools.tools_services_client")
    mod_services_client.trigger_ohlc_minute_run = lambda **_: {"success": True}
    mod_services_client.list_ohlc_backfill_presets = lambda **_: {"success": True, "presets": []}
    monkeypatch.setitem(sys.modules, "tools.tools_services_client", mod_services_client)


def _install_arbitrage_stubs(monkeypatch: pytest.MonkeyPatch, stakes: Dict[int, float]):
    import sys
    # get_portfolio_status override
    mod_stake = sys.modules.get("tools.tools_stake_enhanced") or types.ModuleType("tools.tools_stake_enhanced")

    def get_portfolio_status(**kwargs) -> Dict[str, Any]:
        return {"data": {"stakes": {str(k): {"alpha": v} for k, v in stakes.items()}}}

    mod_stake.get_portfolio_status = get_portfolio_status  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "tools.tools_stake_enhanced", mod_stake)

    # quick_returns_summary
    mod_returns = types.ModuleType("tools.tools_returns_quick")

    def quick_returns_summary(**kwargs) -> Dict[str, Any]:
        netuids = kwargs.get("netuids") or list(stakes.keys())
        rows = []
        # Assign deterministic return_pct: higher netuid -> higher return
        for i, n in enumerate(sorted(netuids)):
            rows.append({"netuid": int(n), "return_pct": -1.0 + i})
        return {"summary": {"rows": rows}}

    mod_returns.quick_returns_summary = quick_returns_summary  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "tools.tools_returns_quick", mod_returns)


def _install_rebalance_stub(monkeypatch: pytest.MonkeyPatch):
    import sys
    mod_agents = types.ModuleType("agents.rebalance_agent")

    def rebalance_now(**kwargs):
        return {"success": True, "mode": "dry" if kwargs.get("dry_run") else "live"}

    mod_agents.rebalance_now = rebalance_now  # type: ignore[attr-defined]
    monkeypatch.setitem(sys.modules, "agents.rebalance_agent", mod_agents)


def _set_env_defaults(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setenv("APP_ENV", "testing")
    monkeypatch.setenv("AUTO_TRADER_DRY_RUN", "1")
    monkeypatch.setenv("AUTO_TRADER_DEFAULT_STRATEGIES", "balanced")
    monkeypatch.setenv("AUTO_TRADER_INTERVAL_SECONDS", "5")
    monkeypatch.setenv("AUTO_TRADER_MAX_TAO_PER_CYCLE", "0.10")
    monkeypatch.setenv("ENABLE_AUTOMATED_TRADER_SERVICE", "1")


def test_run_now_balanced_strategy_dry(monkeypatch):
    from services.execution.automated_trading_service import AutomatedTradingService

    _set_env_defaults(monkeypatch)
    _install_strategy_stubs(monkeypatch)

    svc = AutomatedTradingService()
    out = svc.run_now()
    assert isinstance(out, dict)
    assert out.get("success") is True
    # one strategy (balanced) returns one result
    results = out.get("results") or []
    assert len(results) == 1
    r = results[0]
    assert r.get("success") is True
    assert r.get("dry_run") is True
    acts = r.get("actions") or {}
    assert acts.get("add") >= 1
    assert acts.get("remove") >= 1


def test_execute_strategy_rebalance(monkeypatch):
    from services.execution.automated_trading_service import AutomatedTradingService

    _set_env_defaults(monkeypatch)
    _install_strategy_stubs(monkeypatch)
    _install_rebalance_stub(monkeypatch)

    svc = AutomatedTradingService(strategies=["rebalance"])
    res = svc.run_now()
    assert res.get("success") is True
    rr = (res.get("results") or [])[0]
    assert rr.get("strategy") in {"rebalance", "rebalance_auto", "auto_rebalance"}
    assert (rr.get("result") or {}).get("success") is True


def test_arbitrage_path_proposes_rotation(monkeypatch):
    from services.execution.automated_trading_service import AutomatedTradingService

    _set_env_defaults(monkeypatch)
    # Ensure per-cycle cap aligns with test expectation
    monkeypatch.setenv("AUTO_TRADER_MAX_TAO_PER_CYCLE", "0.25")
    _install_strategy_stubs(monkeypatch)
    _install_arbitrage_stubs(monkeypatch, stakes={1: 10.0, 2: 5.0, 3: 2.0})

    svc = AutomatedTradingService(strategies=["arbitrage"], max_tao_per_cycle=0.25)
    out = svc.run_now()
    assert out.get("success") is True
    rr = (out.get("results") or [])[0]
    assert rr.get("strategy") == "arbitrage"
    assert rr.get("dry_run") is True
    prop = rr.get("proposed_op") or {}
    assert prop.get("amount") == pytest.approx(0.25)
    # Expect rotation to highest netuid by our stubbed return ordering
    assert prop.get("netuid") == 3


def test_cycle_lock(monkeypatch):
    from services.execution.automated_trading_service import AutomatedTradingService

    _set_env_defaults(monkeypatch)
    _install_strategy_stubs(monkeypatch)

    svc = AutomatedTradingService()
    assert svc._lock.acquire(blocking=False)
    try:
        res = svc._cycle()
        assert res.get("success") is False
        assert res.get("error") == "cycle_locked"
    finally:
        try:
            svc._lock.release()
        except Exception:
            pass


def test_update_config_changes_effective_values(monkeypatch):
    from services.execution.automated_trading_service import AutomatedTradingService

    _set_env_defaults(monkeypatch)
    _install_strategy_stubs(monkeypatch)

    svc = AutomatedTradingService()
    out = svc.update_config(
        strategies="momentum,arb",
        interval_seconds=42,
        dry_run=False,
        max_tao_per_cycle=0.33,
    )
    assert out.get("success") is True
    cfg = out.get("config") or {}
    assert cfg.get("strategies") == ["momentum", "arb"]
    assert cfg.get("interval_seconds") == 42
    assert cfg.get("dry_run") is False
    assert cfg.get("max_tao_per_cycle") == pytest.approx(0.33)


def test_start_stop_lifecycle(monkeypatch):
    from services.execution.automated_trading_service import AutomatedTradingService

    _set_env_defaults(monkeypatch)
    _install_strategy_stubs(monkeypatch)

    svc = AutomatedTradingService(interval_seconds=1, strategies=["arbitrage"])  # keep lightweight
    started = svc.start()
    assert started.get("success") is True
    assert svc.is_running() is True
    # Give the loop a moment to spin
    time.sleep(0.05)
    stopped = svc.stop()
    assert stopped.get("success") is True
    assert svc.is_running() is False
