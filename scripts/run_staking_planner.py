#!/usr/bin/env python3
"""
Plan staking allocation for a specified TAO amount with strategy and freeze list.

Examples:
  Dry-run (plan only):
    python scripts/run_staking_planner.py \
      --amount 0.5 --strategy risk --freeze 3,17 \
      --top-n 8 --threshold-pct 2.0 --min-trade 0.05 --wallet-name STSCryptoVid

  Execute (CAUTION: requires wallet passwords configured):
    python scripts/run_staking_planner.py --amount 0.5 --strategy momentum --execute 1
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import List


def _parse_int_list(s: str | None) -> List[int]:
    if not s:
        return []
    out: List[int] = []
    for tok in str(s).split(','):
        tok = tok.strip()
        if not tok:
            continue
        try:
            out.append(int(tok))
        except Exception:
            continue
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Plan staking allocation with strategy and freeze constraints")
    ap.add_argument("--amount", type=float, required=True, help="TAO amount to allocate")
    ap.add_argument("--strategy", default="risk", choices=["risk", "equal_weight", "equal", "momentum"], help="Allocation strategy")
    ap.add_argument("--wallet-name", dest="wallet_name", default=None, help="Wallet name (optional; uses default if omitted)")
    ap.add_argument("--freeze", dest="freeze", default="", help="Comma-separated netuids to freeze (no changes)")
    ap.add_argument("--candidates", dest="candidates", default="", help="Comma-separated candidate netuids (optional)")
    ap.add_argument("--top-n", dest="top_n", type=int, default=10, help="Top candidates to sample when not provided")
    ap.add_argument("--timeframe", default="24h", help="Timeframe for momentum/risk tools (e.g., 1h, 24h)")
    ap.add_argument("--res-hint", dest="res_hint", default="5m", help="Resolution hint for data fetch (e.g., 1m, 5m, 1h)")
    ap.add_argument("--risk-tolerance", dest="risk_tolerance", default="moderate", help="Risk tolerance for risk strategy")
    ap.add_argument("--max-weight", dest="max_weight", type=float, default=0.5, help="Max weight per subnet (risk strategy)")
    ap.add_argument("--min-trade", dest="min_trade", type=float, default=0.05, help="Minimum trade size in TAO")
    ap.add_argument("--threshold-pct", dest="threshold_pct", type=float, default=2.0, help="Only act when drift >= this percentage")
    ap.add_argument("--execute", dest="execute", type=int, default=0, help="1=execute actions, 0=plan only")
    ap.add_argument("--no-sell", dest="no_sell", type=int, default=0, help="1=do not sell in risk strategy")
    ap.add_argument("--min-keep", dest="min_keep", default="", help="Map 'netuid:tao' to keep at least TAO on those subnets")
    ap.add_argument("--min-trade-map", dest="min_trade_map", default="", help="Map 'netuid:tao' to set per-subnet min trade sizes")

    args = ap.parse_args()

    # Ensure project root on path
    repo_root = Path(__file__).resolve().parents[1]
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))

    # Load env/config if present (best-effort)
    try:
        from config.logging_config import setup_logging  # type: ignore
        setup_logging()
    except Exception:
        pass

    from tools.tools_allocation_planner import plan_staking_allocation  # type: ignore

    def _parse_map(s: str | None):
        if not s:
            return {}
        out = {}
        for part in str(s).split(','):
            if ':' not in part:
                continue
            a, b = part.split(':', 1)
            try:
                out[int(a.strip())] = float(b.strip())
            except Exception:
                continue
        return out

    payload = {
        "amount": float(args.amount),
        "strategy": str(args.strategy),
        "wallet_name": args.wallet_name,
        "candidate_netuids": _parse_int_list(args.candidates),
        "freeze_netuids": _parse_int_list(args.freeze),
        "top_n": int(args.top_n),
        "timeframe": str(args.timeframe),
        "res_hint": str(args.res_hint),
        "risk_tolerance": str(args.risk_tolerance),
        "max_weight": float(args.max_weight),
        "min_stake": float(args.min_trade),
        "threshold_pct": float(args.threshold_pct),
        "min_trade_tao": float(args.min_trade),
        "execute": bool(int(args.execute or 0)),
        "no_sell": bool(int(args.no_sell or 0)),
        "min_keep_tao": _parse_map(args.min_keep),
        "min_trade_map": _parse_map(args.min_trade_map),
    }

    # Support both LC tool and direct call
    try:
        inv = getattr(plan_staking_allocation, 'invoke', None)
        if callable(inv):
            res = inv(payload)  # type: ignore[arg-type]
        else:
            res = plan_staking_allocation(**payload)
    except TypeError:
        res = plan_staking_allocation(payload)  # type: ignore[misc]

    print(json.dumps(res, indent=2, sort_keys=False))


if __name__ == "__main__":
    main()
