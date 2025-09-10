import os
import unittest
from unittest.mock import patch


class TestRebalanceAlertService(unittest.TestCase):
    def setUp(self):
        os.environ['GENERIC_DB_PATH'] = 'data/test_rebalance_service.db'

    def tearDown(self):
        try:
            if os.path.exists(os.environ['GENERIC_DB_PATH']):
                os.remove(os.environ['GENERIC_DB_PATH'])
        except Exception:
            pass

    def test_cycle_generates_alert_when_drift(self):
        from services.alerts.rebalance_alert_service import RebalanceAlertService
        svc = RebalanceAlertService(interval_seconds=1800, discord_service=None)
        # Patch agent status to return a drift
        with patch('agents.rebalance_agent.rebalance_status') as st, \
             patch('agents.rebalance_agent.rebalance_now') as rn:
            st.invoke = lambda params=None: {
                'success': True,
                'drifts': [
                    {'netuid': 42, 'current_pct': 70.0, 'target_pct': 50.0, 'drift_pct': 20.0}
                ]
            }
            rn.invoke = lambda params=None: {'success': True}
            out = svc._cycle()
            self.assertTrue(out.get('success', False))
            self.assertGreaterEqual(len(out.get('drifts') or []), 1)


if __name__ == '__main__':
    unittest.main(verbosity=2)

