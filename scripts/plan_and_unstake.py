#!/usr/bin/env python3
"""
Convenience CLI to suggest and optionally execute unstake operations.

Examples:
  - Dry-run (preview only):
      python scripts/plan_and_unstake.py --wallet-name STSCryptoVid --timeframe 24h --threshold 0.05 --max-candidates 5 --budget-tao 0.3 --dry-run 1

  - Live execute (CAUTION: requires wallet passwords configured):
      python scripts/plan_and_unstake.py --wallet-name STSCryptoVid --timeframe 24h --threshold 0.05 --max-candidates 5 --budget-tao 0.3 --dry-run 0
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description="Plan and optionally execute unstake operations.")
    parser.add_argument("--wallet-name", dest="wallet_name", default=None, help="Wallet name (defaults to configured wallet)")
    parser.add_argument("--timeframe", dest="timeframe", default="24h", help="Returns window, e.g., 1h, 24h, 7d")
    parser.add_argument("--threshold", dest="threshold", type=float, default=0.05, help="Rebalancing threshold (decimal, e.g., 0.05 for 5%)")
    parser.add_argument("--top-n", dest="top_n", type=int, default=10, help="Top rows to consider from returns summary")
    parser.add_argument("--max-candidates", dest="max_candidates", type=int, default=5, help="Max candidates to include")
    parser.add_argument("--budget-tao", dest="budget_tao_for_reduction", type=float, default=None, help="Optional TAO budget cap for reductions")
    parser.add_argument("--dry-run", dest="dry_run", type=int, default=1, help="1=preview only, 0=execute live (alpha removals)")

    args = parser.parse_args()

    # Ensure project root on path
    repo_root = Path(__file__).resolve().parents[1]
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))

    # Load config to pick up DB/env defaults
    try:
        from config.loader import load_config  # type: ignore
        cfg = load_config()
        generic_db = (cfg.get('database') or {}).get('generic_db_path') or os.getenv('GENERIC_DB_PATH') or 'data/system.db'
        os.environ['GENERIC_DB_PATH'] = generic_db
    except Exception:
        pass

    # Import tool
    from tools.tools_stake_enhanced import plan_and_unstake  # type: ignore

    # Build payload
    payload = {
        "wallet_name": args.wallet_name,
        "timeframe": args.timeframe,
        "rebalancing_threshold": float(args.threshold),
        "top_n": int(args.top_n),
        "max_candidates": int(args.max_candidates),
        "budget_tao_for_reduction": args.budget_tao_for_reduction,
        "dry_run": bool(int(args.dry_run or 0)),
    }

    # Prefer LangChain tool invocation if present
    try:
        inv = getattr(plan_and_unstake, 'invoke', None)
        if callable(inv):
            res = inv(payload)  # type: ignore[arg-type]
        else:
            res = plan_and_unstake(**payload)
    except TypeError:
        # Some LangChain versions require passing a dict only
        res = plan_and_unstake(payload)  # type: ignore[misc]

    print(json.dumps(res, indent=2, sort_keys=False))


if __name__ == "__main__":
    main()

