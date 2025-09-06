import unittest
from tools.tools_strategy import generate_investment_strategy, list_available_strategies, evaluate_strategy_performance
from tools.tools_strategy_enhanced import compare_strategies


class TestStrategyFrontendPayloads(unittest.TestCase):
    def test_strategy_summary_payload(self):
        insights = {"key_metrics": {"price_tao_per_alpha": {"Mean": 1.0, "Std": 0.1, "Min": 0.8, "Max": 1.2}}}
        res = generate_investment_strategy.invoke({
            "analysis_insights": insights,
            "strategy_type": "balanced",
            "risk_tolerance": "moderate",
            "investment_amount": 100.0
        })
        self.assertTrue(res["success"])
        self.assertIn("frontend", res)
        self.assertEqual(res["frontend"]["output_type"], "strategy_summary")

    def test_strategy_list_payload(self):
        res = list_available_strategies.invoke({})
        self.assertTrue(res["success"])  # payload present even if list empty
        self.assertIn("frontend", res)
        self.assertEqual(res["frontend"]["output_type"], "strategy_list")

    def test_strategy_compare_payload(self):
        res = compare_strategies.invoke({"strategy_ids": []})
        self.assertIn("frontend", res)
        self.assertEqual(res["frontend"]["output_type"], "strategy_comparison")


if __name__ == "__main__":
    unittest.main()

