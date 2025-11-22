#!/usr/bin/env python3
from __future__ import annotations

"""
Run wallet/stake history backfills from the command line.

Usage examples:
- Account history (last 90 days)
  python scripts/run_history_backfill.py account --address <ADDR> --days 90

- Stake history (last 60 days)
  python scripts/run_history_backfill.py stake --coldkey <CK> --hotkey <HK> --netuid 19 --days 60
"""

import argparse
import sys


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="History backfill runner")
    sub = parser.add_subparsers(dest="cmd", required=True)

    acc = sub.add_parser("account", help="Backfill account balance history")
    acc.add_argument("--address", required=True, help="Wallet address")
    acc.add_argument("--network", default="finney", help="Network (default: finney)")
    acc.add_argument("--days", type=int, default=90, help="Days back to fetch (default: 90)")

    stk = sub.add_parser("stake", help="Backfill stake balance history")
    stk.add_argument("--coldkey", required=True, help="Coldkey")
    stk.add_argument("--hotkey", required=True, help="Hotkey")
    stk.add_argument("--netuid", required=True, type=int, help="Subnet ID")
    stk.add_argument("--days", type=int, default=90, help="Days back to fetch (default: 90)")

    args = parser.parse_args(argv)

    # Lazy import to avoid heavy deps on argparse path discovery
    from services.data.history_service import HistoryService

    svc = HistoryService()
    if args.cmd == "account":
        res = svc.backfill_account_history(address=args.address, days_back=int(args.days), network=args.network)
        print(res)
        return 0 if res.get("success", False) else 1
    else:
        res = svc.backfill_stake_history(coldkey=args.coldkey, hotkey=args.hotkey, netuid=int(args.netuid), days_back=int(args.days))
        print(res)
        return 0 if res.get("success", False) else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

