#!/usr/bin/env python3
"""
Start background alert-driven trade automation.

Uses StrategyAlertHandler to monitor alert_triggers in the shared DB and
execute configured strategies (select_and_execute_strategy) when alerts fire.

Supports both BUY (stake_add) and SELL (stake_remove) via batch operations.
"""

from __future__ import annotations

import time
from services.alerts.strategy_alert_handler import start_strategy_alert_handler, get_strategy_alert_handler


def main():
    handler = start_strategy_alert_handler()
    print("Strategy alert handler started.")
    try:
        while True:
            st = handler.status()
            print(f"Status: running={st['running']} interval={st['check_interval']} db={st['alert_db_path']}")
            time.sleep(30)
    except KeyboardInterrupt:
        print("Stopping...")
        from services.alerts.strategy_alert_handler import stop_strategy_alert_handler
        stop_strategy_alert_handler()


if __name__ == "__main__":
    main()

