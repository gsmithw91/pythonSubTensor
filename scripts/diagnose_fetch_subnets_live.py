#!/usr/bin/env python3
"""
Quick diagnostic for tools/subnetTools.py::fetch_subnets_live()
- Measures latency
- Prints count and first few rows
- Validates expected keys
"""
import time
import json
import sys
from pathlib import Path

# Ensure project root is on sys.path so 'tools' package resolves when running directly
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tools import subnetTools as st

EXPECTED_KEYS = [
    "netuid", "block_number", "timestamp", "price", "total_tao", "alpha_in_pool",
]


def main() -> int:
    print("🔎 Running low-level live fetch (no LangChain/tool wrapper)...")
    t0 = time.time()
    try:
        rows = st.fetch_subnets_live()
    except Exception as e:
        print(f"❌ fetch_subnets_live() failed: {e}")
        return 2
    elapsed = time.time() - t0
    print(f"✅ Fetched {len(rows)} rows in {elapsed:.2f}s\n")

    # Validate keys
    missing = []
    if rows:
        for k in EXPECTED_KEYS:
            if k not in rows[0]:
                missing.append(k)
    if missing:
        print(f"⚠️ Missing expected keys in response: {missing}")

    # Print a concise preview
    preview = []
    for r in rows[:10]:
        preview.append({
            'netuid': r.get('netuid'),
            'price': r.get('price'),
            'total_tao': r.get('total_tao'),
            'alpha_in_pool': r.get('alpha_in_pool'),
            'block_number': r.get('block_number'),
        })
    print("First 10 rows (condensed):")
    print(json.dumps(preview, indent=2))

    # Summary statistics
    try:
        prices = [float(r.get('price')) for r in rows if r.get('price') is not None]
        if prices:
            print(f"\nPrice stats — min: {min(prices):.6f}, max: {max(prices):.6f}, count: {len(prices)}")
    except Exception:
        pass

    return 0


if __name__ == "__main__":
    sys.exit(main())
