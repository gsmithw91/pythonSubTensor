"""
Strategy Leaderboard Tool

Aggregates backtest JSONs under data/backtests/ into leaderboard outputs:
- data/backtests/leaderboard.json
- data/backtests/leaderboard.csv

Provides a frontend payload and simple filtering/sorting.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from config.logging_config import get_logger
leaderboard_logger = get_logger("leaderboard_tools", extra={"service":"leaderboard"})

try:
    from langchain_core.tools import tool as _lc_tool
except Exception:
    def _lc_tool(func):
        return func

from logs.logger import setup_logger
logger = setup_logger("leaderboard", "logs/leaderboard.log")

BACKTEST_DIR = Path("data/backtests")
BACKTEST_DIR.mkdir(parents=True, exist_ok=True)
LB_JSON = BACKTEST_DIR / "leaderboard.json"
LB_CSV = BACKTEST_DIR / "leaderboard.csv"


def _iter_backtests() -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for p in sorted(BACKTEST_DIR.glob("*.json")):
        try:
            with open(p, "r") as f:
                data = json.load(f)
            # Normalize: backtest_strategy writes under key 'backtest'
            if isinstance(data, dict) and data.get("backtest"):
                out.append(data["backtest"])  # contains performance, strategy_id, backtest_id
            elif isinstance(data, dict):
                out.append(data)
        except Exception:
            continue
    return out


def _latest_per_strategy(backtests: List[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], Dict[str, List[Dict[str, Any]]]]:
    by_sid: Dict[str, List[Dict[str, Any]]] = {}
    for b in backtests:
        sid = str(b.get("strategy_id") or "unknown")
        by_sid.setdefault(sid, []).append(b)
    latest: List[Dict[str, Any]] = []
    for sid, arr in by_sid.items():
        arr_sorted = sorted(arr, key=lambda x: x.get("timestamp", ""))
        latest.append(arr_sorted[-1])
        by_sid[sid] = arr_sorted
    return latest, by_sid


def _extract_kpis(b: Dict[str, Any]) -> Dict[str, Any]:
    perf = b.get("performance") or {}
    return {
        "backtest_id": b.get("backtest_id"),
        "strategy_id": b.get("strategy_id"),
        "timestamp": b.get("timestamp"),
        "total_return": perf.get("total_return"),
        "sharpe_ratio": perf.get("sharpe_ratio"),
        "max_drawdown": perf.get("max_drawdown"),
        "win_rate": perf.get("win_rate"),
        "total_trades": perf.get("total_trades"),
        "final_value": perf.get("final_value"),
    }


@_lc_tool
def build_leaderboard(sort_by: str = "sharpe_ratio", top_n: int = 50, save_files: bool = True) -> Dict[str, Any]:
    """Build a strategy leaderboard from backtests. Args: sort_by in ['sharpe_ratio','total_return','max_drawdown'], top_n int."""
    try:
        backtests = _iter_backtests()
        latest, history = _latest_per_strategy(backtests)
        rows: List[Dict[str, Any]] = []
        for b in latest:
            kpi = _extract_kpis(b)
            sid = str(kpi.get("strategy_id"))
            prev = history.get(sid, [])[-2] if len(history.get(sid, [])) >= 2 else None
            if prev and isinstance(prev, dict):
                pkpi = _extract_kpis(prev)
                def delta(a, b):
                    try:
                        return float(a) - float(b)
                    except Exception:
                        return None
                kpi["delta_return"] = delta(kpi.get("total_return"), pkpi.get("total_return"))
                kpi["delta_sharpe"] = delta(kpi.get("sharpe_ratio"), pkpi.get("sharpe_ratio"))
                kpi["delta_drawdown"] = delta(kpi.get("max_drawdown"), pkpi.get("max_drawdown"))
            rows.append(kpi)

        key = sort_by if sort_by in {"sharpe_ratio", "total_return", "max_drawdown"} else "sharpe_ratio"
        reverse = key != "max_drawdown"  # lower drawdown is better
        rows_sorted = sorted(rows, key=lambda r: (r.get(key) is None, r.get(key)), reverse=reverse)
        topk = rows_sorted[: max(1, int(top_n))]

        payload = {
            "success": True,
            "count": len(topk),
            "sort_by": key,
            "rows": topk,
        }

        try:
            from tools.response_formatter import ResponseFormatter
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="strategy_leaderboard",
                data={"rows": topk, "sort_by": key, "total": len(rows_sorted)},
                message=f"Top {len(topk)} strategies by {key}",
                success=True,
            )
        except Exception:
            pass

        if save_files:
            # JSON
            try:
                with open(LB_JSON, "w") as jf:
                    json.dump({"sort_by": key, "rows": rows_sorted}, jf, indent=2, default=str)
            except Exception as e:
                logger.warning(f"Failed writing leaderboard.json: {e}")
            # CSV
            try:
                header = [
                    "strategy_id","timestamp","total_return","sharpe_ratio","max_drawdown",
                    "win_rate","total_trades","final_value","backtest_id","delta_return","delta_sharpe","delta_drawdown"
                ]
                with open(LB_CSV, "w", newline="") as cf:
                    w = csv.DictWriter(cf, fieldnames=header)
                    w.writeheader()
                    for r in rows_sorted:
                        w.writerow({k: r.get(k) for k in header})
            except Exception as e:
                logger.warning(f"Failed writing leaderboard.csv: {e}")

        return payload

    except Exception as e:
        logger.error(f"build_leaderboard failed: {e}")
        return {"success": False, "error": str(e)}


if __name__ == "__main__":
    out = build_leaderboard(sort_by="sharpe_ratio", top_n=50, save_files=True)
    try:
        compact = {k: v for k, v in out.items() if k != "frontend"}
        logger.info(json.dumps(compact, indent=2))
    except Exception:
        pass
