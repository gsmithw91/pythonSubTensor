#!/usr/bin/env python3
"""
Targeted unit tests for TAO vs alpha handling in staking workflows.

- Verifies prepare_batch_operations_from_execution_plan outputs TAO amounts
  for BUY/STAKE_ADD actions and scales by free_tao when applicable.
- Verifies SELL conversion produces alpha_amount and that orchestrator
  preparation ignores removal actions (they are handled by batch_stake_remove).

All external CLI/network interactions are mocked.
"""

import unittest
from types import SimpleNamespace


class TestPrepareBatchOperationsTAO(unittest.TestCase):
    def setUp(self):
        # Import lazily inside tests to ensure patches apply cleanly
        pass

    def test_prepare_batch_ops_invest_point5_tao(self):
        """Prepare a single BUY of 0.5 TAO and ensure TAO amounts are preserved."""
        # Mock wallet balance to have sufficient free TAO so no scaling occurs
        from tools import tools_btcli as btcli
        btcli.btcli_wallet_balance = SimpleNamespace(
            invoke=lambda params=None: {"totals": {"free_tao": 1.0, "total_tao": 2.0}}
        )

        # Robustly call orchestrator command whether it's a tool or function
        import tools.tools_orchestrator as orchestrator_module
        def _exec_agent(agent_name, command, parameters=None):
            obj = getattr(orchestrator_module, 'execute_agent_command')
            if hasattr(obj, 'invoke'):
                return obj.invoke({
                    "agent_name": agent_name,
                    "command": command,
                    "parameters": parameters or {}
                })
            # Plain function
            return obj(agent_name=agent_name, command=command, parameters=parameters or {})

        execution_plan = {
            "actions": [
                {
                    "action_type": "STAKE_ADD",
                    "subnet_id": "122",
                    "amount_tao": "0.5",
                }
            ]
        }

        res = _exec_agent(
            agent_name="orchestrator",
            command="prepare_batch_operations_from_execution_plan",
            parameters={"execution_plan": execution_plan},
        )
        raw = (res.get("data") or {}).get("raw_result") if isinstance(res, dict) else res
        self.assertTrue(raw.get("success", True), f"unexpected error: {res}")
        ops = raw.get("batch_operations", [])
        self.assertEqual(len(ops), 1, f"expected 1 op, got: {ops}")
        self.assertEqual(int(ops[0]["netuid"]), 122)
        self.assertAlmostEqual(float(ops[0]["amount"]), 0.5, places=6)
        # total_tao should reflect the sum of amounts
        self.assertAlmostEqual(float(raw.get("total_tao", 0.0)), 0.5, places=6)

    def test_prepare_batch_ops_scales_to_free_balance(self):
        """If requested TAO exceeds free_tao, ops are proportionally scaled down."""
        from tools import tools_btcli as btcli
        # free_tao = 0.3, requested = 0.5 -> scale = 0.6
        btcli.btcli_wallet_balance = SimpleNamespace(
            invoke=lambda params=None: {"totals": {"free_tao": 0.3, "total_tao": 1.0}}
        )

        import tools.tools_orchestrator as orchestrator_module
        def _exec_agent(agent_name, command, parameters=None):
            obj = getattr(orchestrator_module, 'execute_agent_command')
            if hasattr(obj, 'invoke'):
                return obj.invoke({
                    "agent_name": agent_name,
                    "command": command,
                    "parameters": parameters or {}
                })
            return obj(agent_name=agent_name, command=command, parameters=parameters or {})

        execution_plan = {
            "actions": [
                {
                    "action_type": "STAKE_ADD",
                    "subnet_id": "122",
                    "amount_tao": "0.5",
                }
            ]
        }

        res = _exec_agent(
            agent_name="orchestrator",
            command="prepare_batch_operations_from_execution_plan",
            parameters={"execution_plan": execution_plan},
        )
        raw = (res.get("data") or {}).get("raw_result") if isinstance(res, dict) else res
        self.assertTrue(raw.get("success", True), f"unexpected error: {res}")
        ops = raw.get("batch_operations", [])
        self.assertEqual(len(ops), 1)
        # Scaled amount should be ~0.3
        self.assertAlmostEqual(float(ops[0]["amount"]), 0.3, places=6)
        self.assertAlmostEqual(float(raw.get("total_tao", 0.0)), 0.3, places=6)


class TestSellConversionAlphaRouting(unittest.TestCase):
    def test_sell_conversion_produces_alpha_and_prepare_ignores(self):
        """
        SELL actions should convert to alpha_amount; orchestrator preparation should
        ignore removals (no TAO adds prepared from SELL).
        """
        # Mock stake list to provide tao_value and alpha_amount for subnet 122
        from tools import tools_btcli as btcli
        btcli.btcli_stake_list = SimpleNamespace(
            invoke=lambda params=None: {
                "stake_info": {
                    "5DU4...hotkey": [
                        {"netuid": 122, "value": 1.0, "stake_value": 520.0}
                    ]
                }
            }
        )

        # Also mock wallet balance to avoid any downstream calls scaling to zero
        btcli.btcli_wallet_balance = SimpleNamespace(
            invoke=lambda params=None: {"totals": {"free_tao": 10.0, "total_tao": 11.0}}
        )

        # Robust tool/function invocation helpers
        import tools.tools_decision as decision_module
        import tools.tools_orchestrator as orchestrator_module
        def _convert_actions(strategy):
            obj = getattr(decision_module, 'convert_strategy_to_staking_actions')
            if hasattr(obj, 'invoke'):
                return obj.invoke({"strategy": strategy})
            return obj(strategy=strategy)
        def _exec_agent(agent_name, command, parameters=None):
            obj = getattr(orchestrator_module, 'execute_agent_command')
            if hasattr(obj, 'invoke'):
                return obj.invoke({
                    "agent_name": agent_name,
                    "command": command,
                    "parameters": parameters or {}
                })
            return obj(agent_name=agent_name, command=command, parameters=parameters or {})

        # SELL 0.5 TAO on subnet 122; expect alpha removal ~260 given alpha 520 for TAO 1.0
        strategy = {
            "strategy_id": "test_sell",
            "recommendations": [
                {
                    "action": "SELL",
                    "amount": 0.5,
                    "target_subnets": [122],
                }
            ],
        }

        conv = _convert_actions(strategy)
        self.assertTrue(conv.get("success", True))
        actions = (conv.get("actions") or conv.get("staking_actions", {}).get("actions", []))
        if not actions:
            actions = conv.get("staking_actions", {}).get("actions", [])
        # Find the SELL conversion record
        sells = [a for a in actions if (a.get("action_type") == "STAKE_REMOVE")]
        self.assertTrue(sells, f"Expected STAKE_REMOVE action in conversion: {actions}")
        alpha_str = sells[0].get("alpha_amount")
        self.assertIsNotNone(alpha_str)
        self.assertAlmostEqual(float(alpha_str), 260.0, places=3)

        # Orchestrator should ignore SELL removals when preparing TAO add batch ops
        # Build an execution_plan with the SELL action only
        execution_plan = {"actions": sells}
        prep = _exec_agent(
            agent_name="orchestrator",
            command="prepare_batch_operations_from_execution_plan",
            parameters={"execution_plan": execution_plan},
        )
        raw = (prep.get("data") or {}).get("raw_result") if isinstance(prep, dict) else prep
        self.assertTrue(raw.get("success", True))
        self.assertEqual(raw.get("operation_count"), 0, f"Expected 0 add ops for SELL-only plan: {prep}")
        self.assertEqual(raw.get("batch_operations"), [], "SELL should not create TAO add ops")

    def test_batch_stake_remove_executes_sell_alpha(self):
        """End-to-end: SELL conversion to alpha then batch_stake_remove invokes btcli_stake_remove with alpha."""
        from tools import tools_btcli as btcli

        # Mock stake list for conversion math
        btcli.btcli_stake_list = SimpleNamespace(
            invoke=lambda params=None: {
                "stake_info": {"hk": [{"netuid": 122, "value": 1.0, "stake_value": 520.0}]}
            }
        )
        # Mock wallet balance not used here but keep consistent
        btcli.btcli_wallet_balance = SimpleNamespace(
            invoke=lambda params=None: {"totals": {"free_tao": 10.0, "total_tao": 11.0}}
        )

        # Capture calls to btcli_stake_remove (patch both tools_btcli and enhanced module reference)
        calls = []
        def _mock_remove_invoke(params=None):
            calls.append(params or {})
            return {"returncode": 0, "stdout": "MOCK_REMOVE", "stderr": ""}
        btcli.btcli_stake_remove = SimpleNamespace(invoke=_mock_remove_invoke)
        import tools.tools_stake_enhanced as stake_module
        stake_module.btcli_stake_remove = SimpleNamespace(invoke=_mock_remove_invoke)

        import tools.tools_decision as decision_module
        def _convert_actions(strategy):
            obj = getattr(decision_module, 'convert_strategy_to_staking_actions')
            if hasattr(obj, 'invoke'):
                return obj.invoke({"strategy": strategy})
            return obj(strategy=strategy)
        def _batch_remove(operations, wallet_name=None):
            obj = getattr(stake_module, 'batch_stake_remove')
            payload = {"operations": operations}
            if wallet_name:
                payload["wallet_name"] = wallet_name
            if hasattr(obj, 'invoke'):
                return obj.invoke(payload)
            return obj(**payload)

        # SELL 0.5 TAO → expect alpha ≈ 260 for subnet 122
        strategy = {
            "strategy_id": "test_sell_rm",
            "recommendations": [{"action": "SELL", "amount": 0.5, "target_subnets": [122]}],
        }
        conv = _convert_actions(strategy)
        self.assertTrue(conv.get("success", True))

        actions = (conv.get("actions") or conv.get("staking_actions", {}).get("actions", []))
        if not actions:
            actions = conv.get("staking_actions", {}).get("actions", [])
        sells = [a for a in actions if a.get("action_type") == "STAKE_REMOVE"]
        self.assertTrue(sells)
        alpha = float(sells[0].get("alpha_amount"))
        self.assertAlmostEqual(alpha, 260.0, places=3)

        # Execute batch remove using alpha
        res = _batch_remove([{"netuid": 122, "alpha": alpha}], wallet_name="UnitTestWallet")
        self.assertTrue(res.get("success", True))
        # Verify btcli_stake_remove was invoked with correct params
        self.assertTrue(calls, "btcli_stake_remove.invoke was not called")
        self.assertEqual(int(calls[0].get("netuid")), 122)
        self.assertAlmostEqual(float(calls[0].get("amount")), alpha, places=6)


if __name__ == "__main__":
    unittest.main(verbosity=2)
