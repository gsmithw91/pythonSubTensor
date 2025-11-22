from __future__ import annotations

from typing import Any, Dict


def _mock_portfolio(**_: Any) -> Dict[str, Any]:
    return {
        "success": True,
        "data": {
            "portfolio": {
                "portfolio_summary": {
                    "available_balance": 1.25,
                    "total_value": 4.2,
                }
                ,
                "positions": [
                    {"netuid": 6, "alpha_amount": 0.5, "tao_value": 0.9, "price_tao_per_alpha": 1.8},
                    {"netuid": 7, "alpha_amount": 0.4, "tao_value": 0.7, "price_tao_per_alpha": 1.7},
                    {"netuid": 8, "alpha_amount": 0.3, "tao_value": 0.6, "price_tao_per_alpha": 1.6},
                ],
            }
        }
    }


def test_plan_profit_harvest_no_candidates(monkeypatch):
    from tools import tools_stake_enhanced as tse

    monkeypatch.setattr(tse, "get_portfolio_status", _mock_portfolio)

    def _no_candidates(**_: Any) -> Dict[str, Any]:
        return {"success": True, "summary": {"total_candidates": 0, "total_tao_est": 0.0}}

    monkeypatch.setattr(tse, "plan_and_unstake", _no_candidates)

    result = _call_tool(tse.plan_profit_harvest, {"wallet_name": "demo_wallet"})

    assert result["success"] is True
    assert result["summary"]["redeploy_planned"] is False
    assert "No profit-taking" in result["message"]
    assert result.get("opportunity_plan", {}).get("summary", {}).get("total_candidates") == 0


def test_plan_profit_harvest_with_redeploy(monkeypatch):
    from tools import tools_stake_enhanced as tse

    monkeypatch.setattr(tse, "get_portfolio_status", _mock_portfolio)

    def _preview(**kwargs: Any) -> Dict[str, Any]:
        if kwargs.get("dry_run", True):
            return {
                "success": True,
                "summary": {"total_candidates": 2, "total_tao_est": 0.4},
                "candidates": [
                    {
                        "netuid": 6,
                        "alpha_suggested": 0.1,
                        "tao_estimate": 0.2,
                        "return_pct": 6.0,
                        "unrealized_pnl_pct": 18.0,
                        "price_tao_per_alpha": 1.82,
                        "priority": "high",
                        "reason": "profit take",
                    },
                    {
                        "netuid": 7,
                        "alpha_suggested": 0.1,
                        "tao_estimate": 0.2,
                        "return_pct": 4.5,
                        "unrealized_pnl_pct": 12.5,
                        "price_tao_per_alpha": 1.7,
                        "priority": "medium",
                    },
                ],
            }
        return {"success": True, "execution": {"operations": []}}

    monkeypatch.setattr(tse, "plan_and_unstake", _preview)

    def _alloc(**kwargs: Any) -> Dict[str, Any]:
        assert kwargs["amount"] == 0.4
        return {
            "success": True,
            "plan": {"actions": []},
            "summary": {"target_total_tao": kwargs["amount"]},
        }

    monkeypatch.setattr("tools.tools_allocation_planner.plan_staking_allocation", _alloc)

    result = _call_tool(
        tse.plan_profit_harvest,
        {"wallet_name": "demo_wallet", "redeploy_top_n": 4},
    )

    assert result["success"] is True
    assert result["summary"]["redeploy_planned"] is True
    assert result["redeploy_plan"]["success"] is True
    opportunities = result.get("opportunity_plan", {}).get("opportunities", [])
    assert opportunities, "Opportunities should be generated"
    assert opportunities[0]["action"] == "harvest_and_redeploy"


def test_plan_profit_harvest_execute(monkeypatch):
    from tools import tools_stake_enhanced as tse

    monkeypatch.setattr(tse, "get_portfolio_status", _mock_portfolio)

    def _plan(**kwargs: Any) -> Dict[str, Any]:
        if kwargs.get("dry_run", True):
            return {
                "success": True,
                "summary": {"total_candidates": 1, "total_tao_est": 0.3},
                "candidates": [
                    {
                        "netuid": 6,
                        "alpha_suggested": 0.1,
                        "tao_estimate": 0.3,
                        "return_pct": 5.5,
                        "unrealized_pnl_pct": 15.0,
                        "price_tao_per_alpha": 1.85,
                        "priority": "high",
                    }
                ],
            }
        return {"success": True, "execution": {"operations": [{"netuid": 6, "alpha": 0.05}]}}

    monkeypatch.setattr(tse, "plan_and_unstake", _plan)

    def _alloc_execute(**kwargs: Any) -> Dict[str, Any]:
        assert kwargs["execute"] is True
        return {
            "success": True,
            "execution": {"adds": [{"netuid": 8, "amount_tao": kwargs["amount"]}]},
        }

    monkeypatch.setattr("tools.tools_allocation_planner.plan_staking_allocation", _alloc_execute)

    result = _call_tool(
        tse.plan_profit_harvest,
        {"wallet_name": "demo_wallet", "dry_run": False, "execute": True},
    )

    assert result["success"] is True
    assert result["summary"]["executed"] is True
    assert result["unstake_execution"]["success"] is True
    assert result["redeploy_plan"]["success"] is True
    assert result.get("opportunity_plan", {}).get("summary", {}).get("total_candidates") == 1


def test_plan_profit_harvest_monitor_entry(monkeypatch):
    from tools import tools_stake_enhanced as tse

    monkeypatch.setattr(tse, "get_portfolio_status", _mock_portfolio)

    def _preview(**kwargs: Any) -> Dict[str, Any]:
        return {
            "success": True,
            "summary": {"total_candidates": 1, "total_tao_est": 0.25},
            "candidates": [
                {
                    "netuid": 42,
                    "alpha_suggested": 0.12,
                    "tao_estimate": 0.25,
                    "return_pct": -5.2,
                    "unrealized_pnl_pct": -12.0,
                    "price_tao_per_alpha": 1.55,
                    "priority": "medium",
                    "reason": "drawdown",
                }
            ],
        }

    monkeypatch.setattr(tse, "plan_and_unstake", _preview)

    result = _call_tool(
        tse.plan_profit_harvest,
        {"wallet_name": "demo_wallet", "redeploy": False, "opportunity_thresholds": {"profit_take_pct": 10.0}},
    )

    assert result["success"] is True
    opps = result.get("opportunity_plan", {}).get("opportunities", [])
    assert len(opps) == 1
    opp = opps[0]
    assert opp["action"] == "monitor_for_entry"
    assert "target_price_tao" in opp


def test_normalize_profit_harvest_request_thresholds():
    from server.routes.staking import _normalize_profit_harvest_request

    req = _normalize_profit_harvest_request({
        "wallet_name": "demo",
        "dry_run": True,
        "opportunity_thresholds": {
            "profit_take_pct": "15",
            "momentum_negative_pct": "-4.5",
        }
    })

    assert req["wallet_name"] == "demo"
    assert req["dry_run"] is True
    opp = req.get("opportunity_thresholds") or {}
    assert opp["profit_take_pct"] == 15.0
    assert opp["momentum_negative_pct"] == -4.5
    assert req["execute"] is False


def test_normalize_profit_harvest_request_force_execute():
    from server.routes.staking import _normalize_profit_harvest_request

    req = _normalize_profit_harvest_request({"dry_run": True, "execute": False}, force_execute=True)
    assert req["dry_run"] is False
    assert req["execute"] is True


def test_plan_profit_harvest_blocks_on_momentum(monkeypatch):
    from tools import tools_stake_enhanced as tse

    monkeypatch.setattr(tse, "get_portfolio_status", _mock_portfolio)

    def _preview(**kwargs: Any) -> Dict[str, Any]:
        if kwargs.get("dry_run", True):
            return {
                "success": True,
                "summary": {"total_candidates": 1, "total_tao_est": 0.5},
                "candidates": [
                    {
                        "netuid": 77,
                        "alpha_suggested": 0.2,
                        "tao_estimate": 0.5,
                        "return_pct": 12.0,
                        "unrealized_pnl_pct": 22.0,
                        "price_tao_per_alpha": 2.0,
                        "priority": "high",
                    }
                ],
            }
        return {"success": True, "execution": {"operations": [{"netuid": 77, "alpha": 0.2}]}}

    monkeypatch.setattr(tse, "plan_and_unstake", _preview)

    def _alloc(**kwargs: Any) -> Dict[str, Any]:
        return {"success": True, "plan": {"actions": []}, "summary": {"target_total_tao": kwargs["amount"]}}

    monkeypatch.setattr("tools.tools_allocation_planner.plan_staking_allocation", _alloc)

    result = _call_tool(
        tse.plan_profit_harvest,
        {"wallet_name": "demo_wallet", "dry_run": False, "execute": True},
    )

    assert result["dry_run"] is True
    summary = result["summary"]
    assert summary.get("execution_blocked") is True
    assert summary.get("momentum_hold_count") == 1
    assert summary.get("executed") is False
    warnings = result.get("warnings") or []
    assert any("momentum" in w.lower() for w in warnings)
    assert result.get("momentum_holds")


def _call_tool(fn, payload: Dict[str, Any]) -> Dict[str, Any]:
    inv = getattr(fn, "invoke", None)
    if callable(inv):
        return inv(payload)  # type: ignore[misc]
    return fn(**payload)
