import os
import unittest
from unittest.mock import patch
from pathlib import Path
import pandas as pd


class TestReturnsLiveAdjustment(unittest.TestCase):
    def setUp(self):
        # Ensure data directory exists
        self.data_dir = Path('data/subnetOHLC')
        self.data_dir.mkdir(parents=True, exist_ok=True)
        # Create a simple OHLC CSV for netuid 123 with two rows
        df = pd.DataFrame([
            {"timestamp_unix": 1000, "open": 100.0, "close": 100.0},
            {"timestamp_unix": 1060, "open": 100.0, "close": 100.0},
        ])
        self.csv_path = self.data_dir / 'subnet_123_ohlc_1m_test.csv'
        df.to_csv(self.csv_path, index=False)

    def tearDown(self):
        try:
            if self.csv_path.exists():
                self.csv_path.unlink()
        except Exception:
            pass

    @patch('tools.tools_subnet.fetch_subnets_live')
    def test_quick_returns_uses_live_price_when_available(self, mock_live):
        # Mock live snapshot to report price 110 for netuid 123
        mock_live.invoke = None  # ensure direct call path
        mock_live.return_value = [{"netuid": 123, "price_tao_per_alpha": 110.0}]

        from tools.tools_returns_quick import quick_returns_summary
        res = quick_returns_summary(netuids=[123], timeframe='1h', res_hint='1m', mode='gainers', use_live_price_latest=True)
        self.assertTrue(res.get('success'))
        rows = res.get('summary', {}).get('rows', [])
        self.assertTrue(rows, 'Expected at least one result row')
        rpct = rows[0].get('return_pct')
        # 100 -> 110 should be ~10%
        self.assertIsNotNone(rpct)
        self.assertAlmostEqual(float(rpct), 10.0, delta=0.01)


if __name__ == '__main__':
    unittest.main(verbosity=2)

