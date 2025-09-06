import unittest
from tools.tools_orchestrator import execute_agent_command


class TestOrchestratorFormatting(unittest.TestCase):
    def test_execute_agent_command_wrapped(self):
        res = execute_agent_command.invoke({
            "agent_name": "unknown_agent",
            "command": "noop",
            "parameters": {"workflow_id": "wf_test"}
        })
        # Should be formatted response
        self.assertIn("agent_name", res)
        self.assertEqual(res["agent_name"], "orchestrator_agent")
        self.assertIn("data", res)
        self.assertIn("raw_result", res["data"])  # wrapped original
        self.assertEqual(res["data"]["workflow_id"], "wf_test")


if __name__ == "__main__":
    unittest.main()
