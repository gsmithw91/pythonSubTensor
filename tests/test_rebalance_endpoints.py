import os
import unittest
from unittest.mock import patch


class TestRebalanceEndpoints(unittest.TestCase):
    def setUp(self):
        os.environ['GENERIC_DB_PATH'] = 'data/test_rebalance_endpoints.db'
        from server import app_enhanced
        self.app = app_enhanced.app
        self.client = self.app.test_client()

    def tearDown(self):
        try:
            if os.path.exists(os.environ['GENERIC_DB_PATH']):
                os.remove(os.environ['GENERIC_DB_PATH'])
        except Exception:
            pass

    def test_rules_and_targets_crud(self):
        # Upsert rules
        r = self.client.post('/api/rebalance/rules', json={
            'wallet_name': 'TestWallet',
            'drift_threshold_pct': 4.0,
            'min_trade_tao': 0.05,
            'execute_auto': False,
            'dry_run': True,
            'snapshot_id': 'snapx'
        })
        if r.status_code not in (200, 207):
            print('rules resp:', r.get_json())
        self.assertIn(r.status_code, [200, 207])
        # Upsert two targets
        r = self.client.post('/api/rebalance/targets', json={
            'wallet_name': 'TestWallet',
            'snapshot_id': 'snapx',
            'targets': [
                {'netuid': 10, 'target_pct': 40.0},
                {'netuid': 11, 'target_pct': 60.0},
            ]
        })
        self.assertIn(r.status_code, [200, 207])
        # List targets
        r = self.client.get('/api/rebalance/targets', query_string={'wallet_name': 'TestWallet', 'snapshot_id': 'snapx'})
        self.assertEqual(r.status_code, 200)
        data = r.get_json()
        self.assertTrue(data.get('success', False))
        self.assertEqual(data.get('count'), 2)

    @patch('agents.rebalance_agent._portfolio_allocation', return_value={10: 30.0, 11: 70.0})
    @patch('agents.rebalance_agent._load_targets', return_value={10: 40.0, 11: 60.0})
    def test_status_and_run_now(self, *_mocks):
        # Status
        r = self.client.get('/api/rebalance/status')
        self.assertEqual(r.status_code, 200)
        status = r.get_json()
        self.assertTrue(status.get('success', False))
        self.assertGreaterEqual(len(status.get('drifts') or []), 1)
        # Run now (dry_run)
        with patch('agents.rebalance_agent.rebalance_now') as reb_now:
            reb_now.invoke = lambda params=None: {'success': True, 'dry_run': True}
            r2 = self.client.post('/api/rebalance/run-now', json={'dry_run': True})
            self.assertEqual(r2.status_code, 200)
            self.assertTrue(r2.get_json().get('success', False))

    def test_active_snapshot_set_get_and_status(self):
        # Seed targets for a specific snapshot
        r = self.client.post('/api/rebalance/targets', json={
            'wallet_name': 'STSCryptoVid',
            'snapshot_id': 'snapZ',
            'targets': [
                {'netuid': 21, 'target_pct': 50.0},
                {'netuid': 22, 'target_pct': 50.0},
            ]
        })
        self.assertIn(r.status_code, [200, 207])
        # Set active snapshot
        r2 = self.client.post('/api/rebalance/active-snapshot', json={'snapshot_id': 'snapZ'})
        self.assertEqual(r2.status_code, 200)
        self.assertTrue(r2.get_json().get('success', False))
        # Get active snapshot
        r3 = self.client.get('/api/rebalance/active-snapshot')
        self.assertEqual(r3.status_code, 200)
        self.assertEqual((r3.get_json() or {}).get('snapshot_id'), 'snapZ')
        # Status should now show targets (alloc may be empty)
        r4 = self.client.get('/api/rebalance/status')
        self.assertEqual(r4.status_code, 200)
        js = r4.get_json()
        self.assertTrue(js.get('success', False))
        self.assertTrue(isinstance(js.get('targets'), dict))
        # Contains at least our seeded netuids
        self.assertIn('21', list(map(str, (js.get('targets') or {}).keys())))


if __name__ == '__main__':
    unittest.main(verbosity=2)
