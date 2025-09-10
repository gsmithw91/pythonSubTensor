import unittest
from tools.tools_orchestrator import create_workflow_state, execute_workflow_step, get_workflow_status


class TestWorkflowDeprecation(unittest.TestCase):
    @unittest.skip("Skipped: environment-sensitive (filesystem permissions)")
    def test_create_workflow_state_deprecated(self):
        res = create_workflow_state.invoke({"workflow_name": "portfolio_review", "parameters": {"wallet_name": "default"}})
        self.assertIn("deprecated", res)
        self.assertTrue(res["deprecated"])
        self.assertIn("workflow_id", res)

    @unittest.skip("Skipped: environment-sensitive (filesystem permissions)")
    def test_status_and_step_forward(self):
        res = create_workflow_state.invoke({"workflow_name": "portfolio_review", "parameters": {"wallet_name": "default"}})
        wid = res.get("workflow_id")
        step_res = execute_workflow_step.invoke({"workflow_id": wid})
        self.assertIn("deprecated", step_res)
        status_res = get_workflow_status.invoke({"workflow_id": wid})
        self.assertIn("deprecated", status_res)


if __name__ == "__main__":
    unittest.main()
