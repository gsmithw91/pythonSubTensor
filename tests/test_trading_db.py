import os
import sqlite3
import unittest
from typing import Dict


class TestTradingDB(unittest.TestCase):
    def setUp(self):
        # Use a temporary database under data/ for isolation
        self.tmp_db = os.path.join('data', 'test_system_trading.db')
        try:
            os.makedirs('data', exist_ok=True)
        except Exception:
            pass
        # Point generic db path to temp file
        os.environ['GENERIC_DB_PATH'] = self.tmp_db

    def tearDown(self):
        try:
            if os.path.exists(self.tmp_db):
                os.remove(self.tmp_db)
        except Exception:
            pass

    def _table_exists(self, name: str) -> bool:
        with sqlite3.connect(self.tmp_db) as conn:
            cur = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (name,))
            return cur.fetchone() is not None

    def test_schema_and_targets_round_trip(self):
        from tools.tools_database import init_trading_schema, upsert_profit_target, list_profit_targets

        # Initialize schema
        # Tool call via invoke payload
        res = init_trading_schema.invoke({"db_path": self.tmp_db}) if hasattr(init_trading_schema, 'invoke') else init_trading_schema(db_path=self.tmp_db)
        self.assertTrue(res.get('success', False))
        # Tables exist
        for t in ['trade_ledger', 'profit_targets', 'wallet_snapshots', 'alert_settings']:
            self.assertTrue(self._table_exists(t), f"missing table {t}")

        # Upsert and list targets
        up_payload = {
            "wallet_name": 'TestWallet',
            "netuid": 42,
            "take_profit_pct": 12.5,
            "reentry_pullback_pct": 5.0,
            "alert_enabled": True,
            "snapshot_id": 'snap1',
            "db_path": self.tmp_db,
        }
        up = upsert_profit_target.invoke(up_payload) if hasattr(upsert_profit_target, 'invoke') else upsert_profit_target(**up_payload)
        self.assertTrue(up.get('success', False))
        list_payload = {"wallet_name": 'TestWallet', "snapshot_id": 'snap1', "db_path": self.tmp_db}
        listing = list_profit_targets.invoke(list_payload) if hasattr(list_profit_targets, 'invoke') else list_profit_targets(**list_payload)
        self.assertTrue(listing.get('success', False))
        self.assertEqual(listing.get('count'), 1)
        target = listing['targets'][0]
        self.assertEqual(target['netuid'], 42)
        self.assertAlmostEqual(target['take_profit_pct'], 12.5)
        self.assertAlmostEqual(target['reentry_pullback_pct'], 5.0)

    def test_trade_ledger_and_cost_basis(self):
        from tools.tools_database import init_trading_schema, record_trade_ledger_entry
        from services.alerts.price_alert_service import PriceAlertService

        _ = init_trading_schema.invoke({"db_path": self.tmp_db}) if hasattr(init_trading_schema, 'invoke') else init_trading_schema(db_path=self.tmp_db)

        wallet = 'TestWallet'
        os.environ['COLDKEY_WALLET_NAME'] = wallet  # used by get_default_wallet_name

        # Simulate: buy 1.0 TAO at 0.5 TAO/alpha (alpha_added = 2.0)
        add1 = {
            "wallet_name": wallet,
            "wallet_hotkey": 'hk',
            "netuid": 7,
            "action": 'stake_add',
            "tao_amount": 1.0,
            "alpha_amount": None,
            "price_tao_per_alpha": 0.5,
            "db_path": self.tmp_db,
        }
        _ = record_trade_ledger_entry.invoke(add1) if hasattr(record_trade_ledger_entry, 'invoke') else record_trade_ledger_entry(**add1)
        # Then buy 1.0 TAO at 1.0 TAO/alpha (alpha_added = 1.0)
        add2 = {
            "wallet_name": wallet,
            "wallet_hotkey": 'hk',
            "netuid": 7,
            "action": 'stake_add',
            "tao_amount": 1.0,
            "alpha_amount": None,
            "price_tao_per_alpha": 1.0,
            "db_path": self.tmp_db,
        }
        _ = record_trade_ledger_entry.invoke(add2) if hasattr(record_trade_ledger_entry, 'invoke') else record_trade_ledger_entry(**add2)
        # Now remove 1.0 alpha
        rm = {
            "wallet_name": wallet,
            "wallet_hotkey": 'hk',
            "netuid": 7,
            "action": 'stake_remove',
            "tao_amount": None,
            "alpha_amount": 1.0,
            "price_tao_per_alpha": None,
            "db_path": self.tmp_db,
        }
        _ = record_trade_ledger_entry.invoke(rm) if hasattr(record_trade_ledger_entry, 'invoke') else record_trade_ledger_entry(**rm)

        # Expected cost basis after operations:
        # After adds: cost_tao=2.0, alpha=3.0 -> avg=0.6666...
        # After remove 1 alpha: cost_tao reduced by 1/3 => 2.0*(2/3)=1.3333..., alpha=2.0 -> avg=0.6666...
        svc = PriceAlertService(interval_seconds=900, discord_service=None)
        positions_map: Dict[int, Dict[str, float]] = {7: {"tao_value": 0.0, "alpha_amount": 2.0}}
        os.environ['GENERIC_DB_PATH'] = self.tmp_db
        cb_map = svc._compute_cost_basis_map(wallet, positions_map)
        self.assertIn(7, cb_map)
        self.assertAlmostEqual(cb_map[7], 2.0/3.0, places=6)


if __name__ == '__main__':
    unittest.main()
