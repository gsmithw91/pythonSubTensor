#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys
import os

# Add project root to Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tools import stakeTools as st


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(
        description="Lightweight wrappers around btcli for staking tasks"
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("wallet-create", help="Create a wallet (interactive)")

    p_bal = sub.add_parser("wallet-balance", help="Show wallet balance")
    p_bal.add_argument("--wallet_name", help="Wallet name", default=None)

    sub.add_parser("config-set", help="Open btcli config set (interactive)")

    sub.add_parser("subnet-list", help="List subnets/currency reserves")

    p_show = sub.add_parser("subnet-show", help="Show a subnet's nodes")
    p_show.add_argument("--netuid", type=int, required=True, help="Subnet id (netuid)")

    p_slist = sub.add_parser("stake-list", help="List current stakes")
    p_slist.add_argument("--wallet_name", help="Wallet name", default=None)

    p_sadd = sub.add_parser("stake-add", help="Stake into one or more subnets")
    p_sadd.add_argument(
        "--netuids",
        help="Comma-separated netuids for multi-subnet stake (maps to -n)",
        default=None,
    )
    p_sadd.add_argument(
        "--amount",
        help="Amount of TAO to stake (applied per net if --netuids is set)",
        default=None,
    )

    sub.add_parser("stake-transfer", help="Transfer stake ownership (interactive)")
    sub.add_parser("stake-move", help="Move stake between validators/subnets (interactive)")

    args = p.parse_args(argv)

    try:
        if args.cmd == "wallet-create":
            return st.wallet_create()
        if args.cmd == "wallet-balance":
            return st.wallet_balance(wallet_name=args.wallet_name)
        if args.cmd == "config-set":
            return st.config_set()
        if args.cmd == "subnet-list":
            return st.subnet_list()
        if args.cmd == "subnet-show":
            return st.subnet_show(netuid=args.netuid)
        if args.cmd == "stake-list":
            return st.stake_list(wallet_name=args.wallet_name)
        if args.cmd == "stake-add":
            return st.stake_add(netuids_csv=args.netuids, amount=args.amount)
        if args.cmd == "stake-transfer":
            return st.stake_transfer()
        if args.cmd == "stake-move":
            return st.stake_move()
    except RuntimeError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 127

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

