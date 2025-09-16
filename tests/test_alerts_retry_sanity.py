import os
import sqlite3
from pathlib import Path
from unittest.mock import patch


def _init_alerts_db(db_path: str):
    Path(Path(db_path).parent).mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS alert_rules (
              id TEXT PRIMARY KEY,
              name TEXT,
              rule_type TEXT,
              conditions TEXT,
              notification_channels TEXT,
              cooldown_minutes INTEGER,
              is_active INTEGER,
              created_at TEXT,
              updated_at TEXT,
              last_triggered TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS alert_notifications (
              id TEXT PRIMARY KEY,
              alert_rule_id TEXT,
              message TEXT,
              channels_sent TEXT,
              trigger_data TEXT,
              created_at TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS market_snapshots (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              timestamp TEXT,
              tao_price REAL
            )
            """
        )
        conn.commit()


def test_alerts_crud_sanity(tmp_path):
    # Point alerts to a temp DB
    db_path = str(tmp_path / "alerts.db")
    _init_alerts_db(db_path)

    from tools import tools_alerts as alerts
    alerts.alert_manager.db_path = db_path

    # Create
    res_c = alerts.create_alert_rule.func(
        name="Price -5%",
        rule_type="price_change",
        conditions={"threshold_percent": -5},
        notification_channels=["console"],
        cooldown_minutes=30,
    )
    assert res_c["success"] is True
    rule_id = res_c["rule_id"]

    # List
    res_l = alerts.list_alert_rules.func(active_only=True)
    assert res_l["success"] is True and res_l["total_count"] >= 1

    # Update
    res_u = alerts.update_alert_rule.func(
        rule_id=rule_id,
        name="Price -10%",
        cooldown_minutes=45,
        is_active=False,
    )
    assert res_u["success"] is True
    assert res_u["rule_data"]["name"] == "Price -10%"

    # Delete
    res_d = alerts.delete_alert_rule.func(rule_id=rule_id)
    assert res_d["success"] is True

    # Service status (with empty tables)
    res_s = alerts.get_alert_service_status.func()
    assert res_s["success"] is True


def test_retry_manager_sanity():
    from tools import tools_retry_manager as retry

    fake_requests = [
        {
            "id": f"r{i}",
            "endpoint": "/api/foo",
            "subnet_id": 83,
            "priority": 2 if i % 2 == 0 else 1,
            "retry_count": i % 6,
            "created_at": i,
            "next_retry_time": i + 10,
            "last_error": "timeout"
        }
        for i in range(10)
    ]

    class FakeRateManager:
        def __init__(self):
            self._reqs = list(fake_requests)
        def get_retry_requests(self):
            return list(self._reqs)
        def get_api_stats(self, hours=24):
            return {"window_hours": hours, "sample": 100}
        def check_rate_limits(self):
            return {"qps": 2.0, "burst": 5}
        def remove_retry_request(self, rid):
            self._reqs = [r for r in self._reqs if r["id"] != rid]

    fake = FakeRateManager()

    with patch.object(retry, 'rate_manager', fake):
        s = retry.get_retry_queue_status.func()
        assert s["success"] is True and s["retry_queue"]["total_pending"] == len(fake_requests)

        d = retry.get_retry_requests_detail.func(limit=5)
        assert d["success"] is True and d["showing"] == 5

        c = retry.clear_retry_queue.func(endpoint="/api/foo", max_retries_exceeded=True)
        assert c["success"] is True
        assert c["remaining_count"] <= len(fake_requests)
