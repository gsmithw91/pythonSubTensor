#!/usr/bin/env python3
"""
Warm up history for a wallet by backfilling account and stake history.

Usage:
  python scripts/warmup_history.py [--wallet-name WALLET] [--address SS58]
                                   [--coldkey SS58] [--days-back N]
                                   [--include-account 0|1] [--include-stake 0|1]
                                   [--network finney]

Examples:
  python scripts/warmup_history.py --days-back 60
  python scripts/warmup_history.py --wallet-name STSCryptoVid --include-stake 1
"""
from __future__ import annotations

import argparse
from typing import Any, Dict, Optional

import sys
import os
from pathlib import Path

# Ensure project root on path
PROJECT_ROOT = Path(__file__).parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def _detect_wallet_name() -> Optional[str]:
    try:
        from config.config import get_default_wallet_name
        return get_default_wallet_name()
    except Exception:
        return None


def _detect_addresses(wallet_name: Optional[str]) -> Dict[str, Optional[str]]:
    """Best-effort detection of account (coldkey) address via btcli wallet balance."""
    out: Dict[str, Optional[str]] = {"address": None, "coldkey": None}
    try:
        from tools.tools_btcli import btcli_wallet_balance
        wb = btcli_wallet_balance(wallet_name=wallet_name)
        if isinstance(wb, dict):
            rows = wb.get("rows") or []
            if rows:
                ck = (rows[0] or {}).get("coldkey")
                if isinstance(ck, str) and len(ck) >= 20 and ck[0] in ("5", "6"):
                    out["address"] = ck
                    out["coldkey"] = ck
    except Exception:
        pass
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description="Warm up history for a wallet")
    parser.add_argument("--wallet-name", dest="wallet_name", default=None)
    parser.add_argument("--address", dest="address", default=None, help="Account SS58 address for account history")
    parser.add_argument("--coldkey", dest="coldkey", default=None, help="Coldkey SS58 address for stake history")
    parser.add_argument("--days-back", dest="days_back", type=int, default=30)
    parser.add_argument("--include-account", dest="include_account", type=int, default=1)
    parser.add_argument("--include-stake", dest="include_stake", type=int, default=1)
    parser.add_argument("--network", dest="network", default="finney")
    args = parser.parse_args()

    wallet_name = args.wallet_name or _detect_wallet_name()
    detected = _detect_addresses(wallet_name)
    address = args.address or detected.get("address")
    coldkey_addr = args.coldkey or detected.get("coldkey")

    # Resolve HistoryService
    try:
        from services.data.history_service import HistoryService
        svc = HistoryService()
    except Exception as e:
        print(f"❌ Failed to init HistoryService: {e}")
        sys.exit(1)

    summary: Dict[str, Any] = {"account": None, "stake": []}

    # Account history
    if args.include_account:
        if not address:
            print("⚠️  No account address detected/provided; skipping account history.")
            summary["account"] = {"success": False, "skipped": True, "reason": "address_missing"}
        else:
            print(f"📥 Backfilling account history for {address} ({args.days_back}d, {args.network})...")
            res = svc.backfill_account_history(address=address, days_back=args.days_back, network=args.network)
            print(f"   → {res}")
            summary["account"] = res

    # Stake history
    if args.include_stake:
        try:
            from tools.tools_btcli import btcli_stake_list
            sd = btcli_stake_list(wallet_name=wallet_name)
            stake_info = (sd or {}).get("stake_info") if isinstance(sd, dict) else None
            if not stake_info:
                print("⚠️  No stake_info found; skipping stake backfill.")
                summary["stake"].append({"success": False, "skipped": True, "reason": "no_stake_info"})
            else:
                if not coldkey_addr:
                    coldkey_addr = address
                for hotkey, stakes in stake_info.items():
                    for s in stakes or []:
                        netuid = None
                        try:
                            netuid = int(s.get("netuid")) if isinstance(s, dict) else None
                        except Exception:
                            netuid = None
                        if coldkey_addr and hotkey and netuid is not None:
                            print(f"📥 Backfilling stake history coldkey={coldkey_addr[:8]}... hotkey={hotkey[:8]}... netuid={netuid} ({args.days_back}d)")
                            res = svc.backfill_stake_history(coldkey=coldkey_addr, hotkey=hotkey, netuid=netuid, days_back=args.days_back)
                            print(f"   → {res}")
                            summary["stake"].append({"hotkey": hotkey, "netuid": netuid, **res})
                        else:
                            print(f"⚠️  Missing addresses for hotkey={hotkey} netuid={netuid}; skipping")
                            summary["stake"].append({"hotkey": hotkey, "netuid": netuid, "success": False, "skipped": True, "reason": "missing_addresses"})
        except Exception as e:
            print(f"❌ Stake warmup failed: {e}")

    print("\n✅ Warmup summary:")
    print(summary)


if __name__ == "__main__":
    main()

