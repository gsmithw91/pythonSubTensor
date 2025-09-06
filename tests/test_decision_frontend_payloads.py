import unittest
from tools.tools_decision import convert_strategy_to_staking_actions, validate_execution_feasibility


class TestDecisionFrontendPayloads(unittest.TestCase):
    def test_decision_plan_payload(self):
        strategy = {
            "strategy_id": "s1",
            "investment_amount": 10.0,
            "recommendations": [{"action": "BUY", "allocation": 1.0, "amount": 10.0, "reasoning": "test"}],
        }
        res = convert_strategy_to_staking_actions.invoke({
            "strategy": strategy,
            "available_subnets": [82]
        })
        self.assertTrue(res["success"])
        self.assertIn("frontend", res)
        self.assertEqual(res["frontend"]["output_type"], "decision_plan")

    def test_validation_payload(self):
        dummy_actions = {
            "execution_summary": {"total_tao_to_stake": 1.0},
            "actions": []
        }
        res = validate_execution_feasibility.invoke({
            "staking_actions": dummy_actions,
            "wallet_balance": 2.0
        })
        self.assertTrue(res["success"])
        self.assertIn("frontend", res)
        self.assertEqual(res["frontend"]["output_type"], "execution_validation")


if __name__ == "__main__":
    unittest.main()

