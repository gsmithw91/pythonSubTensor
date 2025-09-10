#!/usr/bin/env python3
"""
Scaffold tests for orchestrator-driven rebalance planning.

Focus: Ensure the orchestrator can gather wallet/positions and produce a
rebalance plan over a time window and set of subnets (dry run).
"""

import unittest
from types import SimpleNamespace


class TestRebalancePlanning(unittest.TestCase):
    def setUp(self):
        # Mock portfolio status
        import tools.tools_stake_enhanced as tse
        self._orig_get_portfolio_status = getattr(tse, 'get_portfolio_status', None)
        def _mock_portfolio_status(params=None, **kwargs):
            # Provide both formatted and flat shapes to satisfy different tools
            portfolio = {
                "positions": [
                    {"netuid": 122, "tao_value": 0.4},
                    {"netuid": 93, "tao_value": 0.2},
                ],
                "allocation": {122: (0.4/1.2)*100, 93: (0.2/1.2)*100},
                "free_balance": 0.6,
                "total_balance": 1.2,
                "staked_amount": 0.6,
            }
            return {"success": True, "data": {"portfolio": portfolio}, **portfolio}
        tse.get_portfolio_status = SimpleNamespace(invoke=_mock_portfolio_status)

        # Mock quick returns (if used by rebalance when picking candidates)
        import tools.tools_returns_quick as rq
        self._orig_qr = getattr(rq, 'quick_returns_summary', None)
        rq.quick_returns_summary = SimpleNamespace(
            invoke=lambda params=None: {
                "summary": {"rows": [
                    {"netuid": 122, "return_pct": 1.0},
                    {"netuid": 93, "return_pct": 0.8},
                    {"netuid": 1, "return_pct": 0.7},
                ]}
            }
        )

        # Mock risk sizing to return a clean allocation
        import tools.tools_risk as tr
        self._orig_risk = getattr(tr, 'risk_dynamic_position_sizing', None)
        tr.risk_dynamic_position_sizing = SimpleNamespace(
            invoke=lambda params=None: {
                "success": True,
                "allocation": {"122": 0.6, "93": 0.3, "1": 0.3},
            }
        )

    def tearDown(self):
        # Restore patched functions to avoid cross-test interference
        try:
            import tools.tools_returns_quick as rq
            if self._orig_qr is not None:
                rq.quick_returns_summary = self._orig_qr
        except Exception:
            pass
        try:
            import tools.tools_risk as tr
            if self._orig_risk is not None:
                tr.risk_dynamic_position_sizing = self._orig_risk
        except Exception:
            pass
        try:
            import tools.tools_stake_enhanced as tse
            if self._orig_get_portfolio_status is not None:
                tse.get_portfolio_status = self._orig_get_portfolio_status
        except Exception:
            pass

    def test_rebalance_agent_dry_run(self):
        import tools.tools_orchestrator as orch
        # Ask rebalance_agent to build a plan for a timeframe and set of subnets
        obj = getattr(orch, 'execute_agent_command')
        if hasattr(obj, 'invoke'):
            res = obj.invoke({
                "agent_name": "rebalance_agent",
                "command": "rebalance",
                "parameters": {
                    "dry_run": True,
                    "timeframe": "24h",
                    "target_netuids": [122, 93, 1],
                    "invest_amount": 0.0,
                    "min_stake": 0.1,
                }
            })
        else:
            res = obj(agent_name="rebalance_agent", command="rebalance", parameters={
                "dry_run": True,
                "timeframe": "24h",
                "target_netuids": [122, 93, 1],
                "invest_amount": 0.0,
                "min_stake": 0.1,
            })
        # Expect a plan-like payload inside data.raw_result
        raw = (res.get("data") or {}).get("raw_result") if isinstance(res, dict) else res
        self.assertTrue(isinstance(raw, dict))
        self.assertTrue(raw.get("success", True))

    def test_stake_agent_auto_rebalance_dry_run(self):
        from tools.tools_stake_enhanced import auto_rebalance_portfolio
        # Use tool directly (orchestrator maps this command already)
        inv = getattr(auto_rebalance_portfolio, 'invoke', None)
        out = inv({"dry_run": True, "target_allocations": {122: 50.0, 93: 30.0, 1: 20.0}}) if callable(inv) else auto_rebalance_portfolio(target_allocations={122: 50.0, 93: 30.0, 1: 20.0}, dry_run=True)
        self.assertTrue(out.get("success", True))


if __name__ == "__main__":
    unittest.main(verbosity=2)
