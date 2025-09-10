import os
import unittest
from unittest.mock import patch


class TestRebalanceExecutionService(unittest.TestCase):
    def setUp(self):
        os.environ['GENERIC_DB_PATH'] = 'data/test_rebalance_exec_service.db'

    def tearDown(self):
        try:
            if os.path.exists(os.environ['GENERIC_DB_PATH']):
                os.remove(os.environ['GENERIC_DB_PATH'])
        except Exception:
            pass

    def test_run_now_executes_when_drift_and_auto(self):
        from services.rebalance_execution_service import RebalanceExecutionService
        svc = RebalanceExecutionService(interval_seconds=300)
        # Patch list rules to avoid DB and force values
        with patch('agents.rebalance_agent.rebalance_status') as st, \
             patch('agents.rebalance_agent.rebalance_now') as rn, \
             patch.object(RebalanceExecutionService, '_load_rules', return_value={
                 'drift_threshold_pct': 5.0,
                 'execute_auto': True,
                 'dry_run': True,
             }):
            # Drift present, above threshold
            st.invoke = lambda params=None: {
                'success': True,
                'drifts': [
                    {'netuid': 10, 'current_pct': 70.0, 'target_pct': 50.0, 'drift_pct': 20.0}
                ]
            }
            rn.invoke = lambda params=None: {'success': True, 'executed': True}
            out = svc.run_now()
            self.assertTrue(out.get('success', False))
            self.assertTrue(out.get('needs_rebalance', False))
            self.assertTrue(out.get('executed', False))

    def test_run_now_skips_when_no_drift(self):
        from services.rebalance_execution_service import RebalanceExecutionService
        svc = RebalanceExecutionService(interval_seconds=300)
        with patch('agents.rebalance_agent.rebalance_status') as st, \
             patch.object(RebalanceExecutionService, '_load_rules', return_value={
                 'drift_threshold_pct': 5.0,
                 'execute_auto': True,
                 'dry_run': True,
             }):
            # No drift above threshold
            st.invoke = lambda params=None: {
                'success': True,
                'drifts': [
                    {'netuid': 10, 'current_pct': 50.0, 'target_pct': 50.0, 'drift_pct': 0.0}
                ]
            }
            out = svc.run_now()
            self.assertTrue(out.get('success', False))
            self.assertFalse(out.get('needs_rebalance', True))
            self.assertFalse(out.get('executed', True))


if __name__ == '__main__':
    unittest.main(verbosity=2)

