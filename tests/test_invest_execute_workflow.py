import os
import unittest


class TestInvestExecuteWorkflow(unittest.TestCase):
    def setUp(self):
        # Ensure we don't hit real staking
        os.environ["MOCK_STAKE_EXEC"] = "1"

    def test_llm_prepare_and_execute_batch_mock(self):
        from tools.tools_orchestrator import execute_agent_command

        # 1) Create workflow
        create_res = execute_agent_command.invoke({
            "agent_name": "orchestrator",
            "command": "create_workflow_state_enhanced",
            "parameters": {
                "workflow_name": "llm_research_validate_only",
                "parameters": {
                    "investment_amount": 0.6,
                    "risk_tolerance": "moderate",
                    "target_timeframe": "24h",
                    "top_n": 3,
                },
                "output_format": "json",
                "enable_real_time_updates": False,
            },
        })

        wf_raw = (create_res.get("data") or {}).get("raw_result") if isinstance(create_res, dict) else None
        workflow_id = (wf_raw or {}).get("workflow_id")
        self.assertTrue(workflow_id, f"failed to create workflow: {create_res}")

        # 2) Execute steps 1..4 (strategy → decision → prepare ops → validate risk)
        for step in range(1, 5):
            _ = execute_agent_command.invoke({
                "agent_name": "orchestrator",
                "command": "execute_workflow_step_enhanced",
                "parameters": {"workflow_id": workflow_id, "step_number": step},
            })

        # 3) Get status and verify prepared ops exist
        status_wrapped = execute_agent_command.invoke({
            "agent_name": "orchestrator",
            "command": "get_workflow_status_enhanced",
            "parameters": {"workflow_id": workflow_id},
        })
        status = (status_wrapped.get("data") or {}).get("raw_result") if isinstance(status_wrapped, dict) else {}
        sc = (status or {}).get("shared_context", {}) or {}
        ops = sc.get("batch_operations") or sc.get("stake_operations") or []
        self.assertIsInstance(ops, list)
        self.assertGreater(len(ops), 0, f"no prepared ops found in shared_context: {sc}")

        # 4) Execute batch add (mocked)
        exec_res = execute_agent_command.invoke({
            "agent_name": "stake_agent",
            "command": "batch_stake_add",
            "parameters": {"operations": ops},
        })
        raw = (exec_res.get("data") or {}).get("raw_result") if isinstance(exec_res, dict) else {}
        # Success is ideal; risk-based early abort is also acceptable in test env
        if not raw.get("success", True):
            self.assertIn("Batch failed risk validation", raw.get("error", ""))
            self.assertIn("risk_issues", raw)
        else:
            summ = (raw.get("data") or {}).get("summary") if isinstance(raw, dict) else None
            if summ:
                self.assertEqual(int(summ.get("total_operations", 0)), len(ops))


if __name__ == "__main__":
    unittest.main()
