#!/usr/bin/env python3
"""
Show a concise table of live subnet data (netuid, price, TAO, alpha, block)

Usage:
  python3 scripts/show_subnets_live.py            # default: top 20 by netuid
  python3 scripts/show_subnets_live.py --sort price --limit 30
  python3 scripts/show_subnets_live.py --sort tao --limit 50
Options:
  --sort   one of: netuid | price | tao | alpha (default: netuid)
  --limit  number of rows to display (default: 20)
"""
import argparse
import sys
import time
from pathlib import Path

# Ensure project root on path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tools import subnetTools as st


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--sort", choices=["netuid", "price", "tao", "alpha"], default="netuid")
    p.add_argument("--limit", type=int, default=20)
    return p.parse_args()


def _to_float(x):
    try:
        return float(x)
    except Exception:
        return 0.0


def main() -> int:
    args = parse_args()
    print("Fetching live subnets ...")
    t0 = time.time()
    rows = st.fetch_subnets_live()
    dt = time.time() - t0
    print(f"✅ {len(rows)} rows in {dt:.2f}s\n")

    # Sort
    if args.sort == "netuid":
        rows.sort(key=lambda r: int(r.get("netuid") or 0))
    elif args.sort == "price":
        rows.sort(key=lambda r: _to_float(r.get("price")), reverse=True)
    elif args.sort == "tao":
        rows.sort(key=lambda r: _to_float(r.get("total_tao")), reverse=True)
    elif args.sort == "alpha":
        rows.sort(key=lambda r: _to_float(r.get("alpha_in_pool")), reverse=True)

    # Display
    limit = max(1, int(args.limit))
    header = f"{'NETUID':>6}  {'PRICE(T/A)':>14}  {'TAO':>12}  {'ALPHA':>12}  {'BLOCK':>8}"
    print(header)
    print("-" * len(header))
    for r in rows[:limit]:
        netuid = int(r.get("netuid") or 0)
        price = _to_float(r.get("price"))
        tao = _to_float(r.get("total_tao"))
        alpha = _to_float(r.get("alpha_in_pool"))
        block = int(r.get("block_number") or 0)
        print(f"{netuid:6d}  {price:14.6f}  {tao:12.0f}  {alpha:12.0f}  {block:8d}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
