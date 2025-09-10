#!/usr/bin/env python3
"""
Backtest Scheduler Service

Runs periodic backtests on the latest saved strategies and aggregates results.

Features
- Selects the most recent N strategy JSON files from data/strategies/
- Runs tools.tools_strategy_enhanced.backtest_strategy for each
- Writes individual backtest JSONs to data/backtests/
- Maintains a rolling CSV summary at data/backtests/summary.csv
- Optional Discord webhook summary if DISCORD_WEBHOOK_URL is set

Usage
- One-off:    python services/backtest_scheduler_service.py --once --top-n 5
- Hourly loop: python services/backtest_scheduler_service.py --interval-min 60 --top-n 3
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from config.logging_config import get_logger
backtest_scheduler_logger = get_logger("backtest_scheduler_service", extra={"service":"backtest"})

logger = setup_logger("backtest_scheduler", "logs/backtest_scheduler.log")


STRATEGY_DIR = Path("data/strategies")
BACKTEST_DIR = Path("data/backtests")
BACKTEST_DIR.mkdir(parents=True, exist_ok=True)
SUMMARY_CSV = BACKTEST_DIR / "summary.csv"


def _load_latest_strategies(top_n: int) -> List[Path]:
    if not STRATEGY_DIR.exists():
        return []
    files = [p for p in STRATEGY_DIR.glob("*.json") if p.is_file()]
    files.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return files[: max(0, int(top_n))]


def _run_backtest_on_file(strategy_path: Path, start_date: Optional[str], end_date: Optional[str], initial_capital: float) -> Dict[str, Any]:
    try:
        with open(strategy_path, "r") as f:
            strategy = json.load(f)
    except Exception as e:
        return {"success": False, "error": f"Failed to load strategy {strategy_path.name}: {e}"}

    try:
        from tools.tools_strategy_enhanced import backtest_strategy  # lazy import
        payload = {
            "strategy": strategy,
            "start_date": start_date,
            "end_date": end_date,
            "initial_capital": float(initial_capital),
        }
        inv = getattr(backtest_strategy, "invoke", None)
        res = inv(payload) if callable(inv) else backtest_strategy(**payload)
        return res if isinstance(res, dict) else {"success": True, "result": res}
    except Exception as e:
        return {"success": False, "error": f"Backtest failed for {strategy_path.name}: {e}"}


def _append_summary_csv(backtest: Dict[str, Any]) -> None:
    try:
        perf = (backtest.get("backtest") or {}).get("performance") or backtest.get("performance") or {}
        meta = (backtest.get("backtest") or {})
        row = {
            "timestamp": datetime.now().isoformat(),
            "backtest_id": meta.get("backtest_id"),
            "strategy_id": meta.get("strategy_id"),
            "total_return": perf.get("total_return"),
            "sharpe_ratio": perf.get("sharpe_ratio"),
            "max_drawdown": perf.get("max_drawdown"),
            "win_rate": perf.get("win_rate"),
            "final_value": perf.get("final_value"),
            "total_trades": perf.get("total_trades"),
        }
        write_header = not SUMMARY_CSV.exists()
        with open(SUMMARY_CSV, "a", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(row.keys()))
            if write_header:
                w.writeheader()
            w.writerow(row)
    except Exception as e:
        logger.warning(f"Failed writing summary CSV: {e}")


def _post_discord_summary(summary: str) -> None:
    webhook = os.getenv("DISCORD_WEBHOOK_URL")
    if not webhook:
        return
    try:
        import requests
        requests.post(webhook, json={"content": summary}, timeout=5)
    except Exception as e:
        logger.warning(f"Discord webhook post failed: {e}")


def run_once(top_n: int, start_date: Optional[str], end_date: Optional[str], initial_capital: float, discord_notify: bool) -> None:
    strategems = _load_latest_strategies(top_n)
    if not strategems:
        logger.info("No strategies found to backtest.")
        return

    results: List[Dict[str, Any]] = []
    for sp in strategems:
        logger.info(f"Backtesting: {sp.name}")
        res = _run_backtest_on_file(sp, start_date, end_date, initial_capital)
        if res.get("success"):
            results.append(res)
            try:
                _append_summary_csv(res)
            except Exception:
                pass
        else:
            logger.error(res.get("error", "Unknown backtest error"))

    if discord_notify and results:
        try:
            # Compact summary line per result
            lines = []
            for r in results[:5]:
                perf = (r.get("backtest") or {}).get("performance", {})
                sid = (r.get("backtest") or {}).get("strategy_id")
                tr = perf.get("total_return")
                sr = perf.get("sharpe_ratio")
                lines.append(f"{sid}: return={tr:.2%} sharpe={sr:.2f}") if isinstance(tr, (int, float)) and isinstance(sr, (int, float)) else None
            if lines:
                _post_discord_summary("Backtests completed:\n" + "\n".join(lines))
        except Exception:
            pass


def main():
    ap = argparse.ArgumentParser(description="Backtest Scheduler Service")
    ap.add_argument("--once", action="store_true", help="Run one pass and exit")
    ap.add_argument("--interval-min", type=int, default=60, help="Loop interval in minutes")
    ap.add_argument("--top-n", type=int, default=3, help="How many latest strategies to backtest per pass")
    ap.add_argument("--start-date", type=str, default=None, help="Optional YYYY-MM-DD")
    ap.add_argument("--end-date", type=str, default=None, help="Optional YYYY-MM-DD")
    ap.add_argument("--initial-capital", type=float, default=10000.0, help="Initial capital for backtests")
    ap.add_argument("--discord-notify", action="store_true", help="Send a short summary via Discord webhook if configured")
    args = ap.parse_args()

    if args.once:
        run_once(args.top_n, args.start_date, args.end_date, args.initial_capital, args.discord_notify)
        return

    interval_sec = max(60, int(args.interval_min) * 60)
    logger.info(f"Starting backtest scheduler loop every {args.interval_min} min; top_n={args.top_n}")
    while True:
        try:
            run_once(args.top_n, args.start_date, args.end_date, args.initial_capital, args.discord_notify)
        except Exception as e:
            logger.error(f"Backtest loop error: {e}")
        time.sleep(interval_sec)


if __name__ == "__main__":
    main()
