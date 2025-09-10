#!/usr/bin/env python3
"""
Price Snapshot Aggregator Service

Fetches TAO/subnet price snapshots from available sources and persists them to:
- SQLite: data/market_data.db (table: price_snapshots)
- JSON:   data/metrics/price_snapshot.json

Optionally posts a compact summary to a Discord webhook if DISCORD_WEBHOOK_URL
is set. Designed to run on an interval or as a one-off.

Examples
- One-off: python services/price_snapshot_service.py --once
- Loop:    python services/price_snapshot_service.py --interval-sec 300
"""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from config.logging_config import get_logger
price_snapshot_logger = get_logger("price_snapshot_service", extra={"service":"price_snapshot"})

logger = get_logger("price_snapshot_service", extra={"service":"data"})

DATA_DIR = Path("data")
METRICS_DIR = DATA_DIR / "metrics"
METRICS_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = str(DATA_DIR / "market_data.db")


def _now_ts() -> int:
    return int(time.time())


def _fetch_subnet_prices() -> Dict[str, Any]:
    """Fetch live subnet prices using available local tools (no external network required)."""
    start = time.time()
    rows: List[Dict[str, Any]] = []
    source = "tools_subnet.fetch_subnets_live"
    try:
        from tools.tools_subnet import fetch_subnets_live
        inv = getattr(fetch_subnets_live, "invoke", None)
        res = inv({}) if callable(inv) else fetch_subnets_live()
        # Expected: list[ { 'netuid': int, 'price_tao_per_alpha': float, ... } ]
        if isinstance(res, dict) and res.get("rows"):
            rows = list(res.get("rows") or [])
        elif isinstance(res, list):
            rows = res
    except Exception as e:
        logger.warning(f"fetch_subnets_live failed: {e}")
    latency_ms = int((time.time() - start) * 1000)
    return {"source": source, "rows": rows, "latency_ms": latency_ms}


def _persist_to_db(items: List[Dict[str, Any]], ts: int, source: str, latency_ms: int) -> Dict[str, Any]:
    """Create table (if needed) and upsert price snapshots into data/market_data.db."""
    try:
        from tools.tools_db_generic import db_create_table, db_upsert_rows
    except Exception as e:
        return {"success": False, "error": f"db tools import failed: {e}"}

    # Ensure table exists
    schema = {
        "netuid": "INTEGER",
        "price_tao_per_alpha": "REAL",
        "ts": "INTEGER",
        "source": "TEXT",
        "latency_ms": "INTEGER",
    }
    db_create_table.invoke({
        "db_path": DB_PATH,
        "table_name": "price_snapshots",
        "schema": schema,
        "primary_key": ["netuid", "ts", "source"],
        "if_not_exists": True,
    })

    # Prepare rows
    rows: List[Dict[str, Any]] = []
    for r in items:
        try:
            n = int(r.get("netuid"))
            p = float(r.get("price_tao_per_alpha"))
        except Exception:
            continue
        rows.append({
            "netuid": n,
            "price_tao_per_alpha": p,
            "ts": ts,
            "source": source,
            "latency_ms": latency_ms,
        })

    if not rows:
        return {"success": True, "upserted": 0}

    res = db_upsert_rows.invoke({
        "db_path": DB_PATH,
        "table_name": "price_snapshots",
        "rows": rows,
        "key_columns": ["netuid", "ts", "source"],
    })
    return res if isinstance(res, dict) else {"success": True}


def _write_metrics_json(payload: Dict[str, Any]) -> None:
    try:
        path = METRICS_DIR / "price_snapshot.json"
        with open(path, "w") as f:
            json.dump(payload, f, indent=2, default=str)
    except Exception as e:
        logger.warning(f"Failed to write metrics JSON: {e}")


def _discord_webhook(msg: str) -> None:
    webhook = os.getenv("DISCORD_WEBHOOK_URL")
    if not webhook:
        return
    try:
        import requests
        requests.post(webhook, json={"content": msg}, timeout=5)
    except Exception as e:
        logger.warning(f"Discord webhook failed: {e}")


def run_once(discord_notify: bool = False) -> Dict[str, Any]:
    ts = _now_ts()
    src1 = _fetch_subnet_prices()

    # Confidence heuristic: number of rows and successful parsing
    count = len(src1.get("rows") or [])
    confidence = 0.0
    if count >= 1:
        confidence = min(1.0, 0.25 + 0.05 * count)  # simple heuristic

    # Persist
    db_res = _persist_to_db(src1.get("rows") or [], ts, src1.get("source", "unknown"), int(src1.get("latency_ms", 0)))

    # Write JSON metrics
    payload = {
        "timestamp": ts,
        "rows": count,
        "confidence": confidence,
        "latency_ms": src1.get("latency_ms"),
        "source": src1.get("source"),
        "db_result": db_res,
        "sample": (src1.get("rows") or [])[:5],
    }
    _write_metrics_json(payload)

    if discord_notify:
        try:
            sample_str = ", ".join([f"{r.get('netuid')}={r.get('price_tao_per_alpha')}" for r in (src1.get("rows") or [])[:5]])
            _discord_webhook(f"Price snapshot: rows={count}, conf={confidence:.2f}, sample: {sample_str}")
        except Exception:
            pass

    return payload


class PriceSnapshotService:
    """Thin wrapper to expose metadata, health, and metrics for snapshot runs."""
    # Standardized metadata
    name: str = "price_snapshot_service"
    version: str = "0.1.0"

    def __init__(self) -> None:
        self._last_result: Dict[str, Any] | None = None
        self._last_run_ts: int | None = None

    def status(self) -> Dict[str, Any]:
        try:
            return {
                "last_run_ts": self._last_run_ts,
                "last_rows": int((self._last_result or {}).get("rows", 0)),
                "last_confidence": float((self._last_result or {}).get("confidence", 0.0)),
                "metrics_file": str(METRICS_DIR / "price_snapshot.json"),
                "db_path": DB_PATH,
            }
        except Exception:
            return {"last_run_ts": self._last_run_ts}

    def health_check(self) -> Dict[str, Any]:
        try:
            st = self.status()
            # Consider degraded if we have never run
            status = "ok" if st.get("last_run_ts") else "degraded"
            return {"status": status, "details": st}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_metrics(self) -> Dict[str, Any]:
        try:
            return {
                "last_rows": int((self._last_result or {}).get("rows", 0)),
                "last_latency_ms": int((self._last_result or {}).get("latency_ms", 0) or 0),
                "confidence": float((self._last_result or {}).get("confidence", 0.0)),
            }
        except Exception:
            return {}

    # Convenience wrapper to reuse existing one-off logic
    def run_now(self, discord_notify: bool = False) -> Dict[str, Any]:
        res = run_once(discord_notify=discord_notify)
        try:
            self._last_result = res
            self._last_run_ts = int(res.get("timestamp") or 0) or _now_ts()
        except Exception:
            pass
        return res

def main():
    ap = argparse.ArgumentParser(description="Price Snapshot Aggregator Service")
    ap.add_argument("--once", action="store_true", help="Run once and exit")
    ap.add_argument("--interval-sec", type=int, default=300, help="Polling interval in seconds (default: 300)")
    ap.add_argument("--discord-notify", action="store_true", help="Post a compact summary to Discord webhook")
    args = ap.parse_args()

    if args.once:
        res = run_once(discord_notify=args.discord_notify)
        logger.info(f"Run once result: rows={res.get('rows')} conf={res.get('confidence')}")
        return

    interval = max(30, int(args.interval_sec))
    logger.info(f"Starting price snapshot loop interval={interval}s")
    while True:
        try:
            res = run_once(discord_notify=args.discord_notify)
            logger.info(f"Snapshot: rows={res.get('rows')} conf={res.get('confidence'):.2f} lat={res.get('latency_ms')}ms")
        except Exception as e:
            logger.error(f"Snapshot loop error: {e}")
        time.sleep(interval)


if __name__ == "__main__":
    main()
