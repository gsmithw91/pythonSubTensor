#!/usr/bin/env python3
"""Convenience CLI for profit harvest planning (unstake + redeploy)."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Optional, List


def _csv_ints(value: Optional[str]) -> Optional[List[int]]:
    if not value:
        return None
    out: List[int] = []
    for token in value.split(','):
        token = token.strip()
        if not token:
            continue
        try:
            out.append(int(token))
        except Exception:
            continue
    return out or None


def _csv_map(value: Optional[str]) -> Optional[dict[int, float]]:
    if not value:
        return None
    out: dict[int, float] = {}
    for token in value.split(','):
        if ':' not in token:
            continue
        left, right = token.split(':', 1)
        try:
            out[int(left.strip())] = float(right.strip())
        except Exception:
            continue
    return out or None


def main() -> None:
    parser = argparse.ArgumentParser(description="Plan profit-taking reductions and optional redeployment.")
    parser.add_argument("--wallet-name", dest="wallet_name", default=None, help="Wallet name (defaults to configured wallet)")
    parser.add_argument("--timeframe", dest="timeframe", default="24h", help="Returns window, e.g., 12h, 24h")
    parser.add_argument("--threshold", dest="threshold", type=float, default=0.05, help="Performance threshold (decimal, e.g., 0.05 for 5%)")
    parser.add_argument("--top-n", dest="top_n", type=int, default=10, help="Top rows to inspect from returns summary")
    parser.add_argument("--max-candidates", dest="max_candidates", type=int, default=5, help="Max unstake candidates")
    parser.add_argument("--budget-tao", dest="budget_tao_for_reduction", type=float, default=None, help="Optional TAO cap for reductions")
    parser.add_argument("--dry-run", dest="dry_run", type=int, default=1, help="1=preview only (default), 0=execute")
    parser.add_argument("--execute", dest="execute", action="store_true", help="Execute unstake + redeploy after planning (implies dry_run=0)")
    parser.add_argument("--no-execute", dest="execute", action="store_false", help="Force no execution even if dry_run=0")
    parser.set_defaults(execute=False)

    # Redeploy controls
    parser.add_argument("--no-redeploy", dest="redeploy", action="store_false", help="Skip redeploy suggestions")
    parser.add_argument("--redeploy", dest="redeploy", action="store_true", help="Generate redeploy suggestions (default)")
    parser.set_defaults(redeploy=True)
    parser.add_argument("--redeploy-strategy", dest="redeploy_strategy", default="risk", help="Allocation strategy (risk|equal_weight|momentum)")
    parser.add_argument("--redeploy-top-n", dest="redeploy_top_n", type=int, default=8, help="Candidate pool size for redeploy planner")
    parser.add_argument("--redeploy-candidates", dest="redeploy_candidate_netuids", default=None, help="Comma-separated netuids to target (optional)")
    parser.add_argument("--redeploy-freeze", dest="redeploy_freeze_netuids", default=None, help="Comma-separated netuids to freeze (optional)")
    parser.add_argument("--redeploy-max-weight", dest="redeploy_max_weight", type=float, default=0.3, help="Max weight per subnet in redeploy plan")
    parser.add_argument("--redeploy-min-stake", dest="redeploy_min_stake", type=float, default=0.05, help="Minimum TAO per subnet in redeploy plan")
    parser.add_argument("--redeploy-threshold", dest="redeploy_threshold_pct", type=float, default=2.0, help="Drift threshold for redeploy planner")
    parser.add_argument("--redeploy-min-trade", dest="redeploy_min_trade_tao", type=float, default=0.05, help="Minimum TAO amount for redeploy trades")
    parser.add_argument("--redeploy-no-sell", dest="redeploy_no_sell", type=int, default=1, help="1=do not allow sells in redeploy (default)")
    parser.add_argument("--redeploy-fraction", dest="redeploy_fraction", type=float, default=1.0, help="Fraction of freed TAO to redeploy (0-1)")
    parser.add_argument("--redeploy-min-keep", dest="redeploy_min_keep", default=None, help="Per-netuid TAO floor CSV, e.g., '3:0.2,17:0.1'")
    parser.add_argument("--redeploy-min-trade-map", dest="redeploy_min_trade_map", default=None, help="Per-netuid min trade CSV")
    parser.add_argument("--redeploy-amount", dest="override_redeploy_amount", type=float, default=None, help="Override redeploy TAO with explicit amount")
    parser.add_argument("--opp-profit-take", dest="opp_profit_take", type=float, default=None, help="Override profit take threshold (%%)")
    parser.add_argument("--opp-drawdown", dest="opp_drawdown", type=float, default=None, help="Override drawdown hold threshold (%%)")
    parser.add_argument("--opp-momentum-positive", dest="opp_momentum_positive", type=float, default=None, help="Override positive momentum threshold (%%)")
    parser.add_argument("--opp-momentum-negative", dest="opp_momentum_negative", type=float, default=None, help="Override negative momentum threshold (%%)")
    parser.add_argument("--opp-reentry-buffer", dest="opp_reentry_buffer", type=float, default=None, help="Override re-entry buffer percent (%%)")
    parser.add_argument("--opp-redeploy-bias", dest="opp_redeploy_bias", type=float, default=None, help="Override redeploy bias score")
    parser.add_argument("--approve", dest="approve", action="store_true", help="Execute harvest after dry-run approval")

    args = parser.parse_args()

    # Ensure project root on path
    repo_root = Path(__file__).resolve().parents[1]
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))

    # Load config for DB paths
    try:
        from config.loader import load_config  # type: ignore
        cfg = load_config()
        generic_db = (cfg.get('database') or {}).get('generic_db_path') or os.getenv('GENERIC_DB_PATH') or 'data/system.db'
        os.environ['GENERIC_DB_PATH'] = generic_db
    except Exception:
        pass

    from tools.tools_stake_enhanced import plan_profit_harvest  # type: ignore

    payload = {
        "wallet_name": args.wallet_name,
        "timeframe": args.timeframe,
        "rebalancing_threshold": float(args.threshold),
        "top_n": int(args.top_n),
        "max_candidates": int(args.max_candidates),
        "budget_tao_for_reduction": args.budget_tao_for_reduction,
        "dry_run": bool(int(args.dry_run or 0)),
        "redeploy": bool(args.redeploy),
        "redeploy_strategy": args.redeploy_strategy,
        "redeploy_top_n": int(args.redeploy_top_n),
        "redeploy_candidate_netuids": _csv_ints(args.redeploy_candidate_netuids),
        "redeploy_freeze_netuids": _csv_ints(args.redeploy_freeze_netuids),
        "redeploy_max_weight": float(args.redeploy_max_weight),
        "redeploy_min_stake": float(args.redeploy_min_stake),
        "redeploy_threshold_pct": float(args.redeploy_threshold_pct),
        "redeploy_min_trade_tao": float(args.redeploy_min_trade_tao),
        "redeploy_no_sell": bool(int(args.redeploy_no_sell or 0)),
        "redeploy_fraction": float(args.redeploy_fraction),
        "redeploy_min_keep_tao": _csv_map(args.redeploy_min_keep),
        "redeploy_min_trade_map": _csv_map(args.redeploy_min_trade_map),
        "override_redeploy_amount": args.override_redeploy_amount,
        "execute": bool(args.execute and not bool(int(args.dry_run or 0)))
    }

    opp_thresholds = {}
    if args.opp_profit_take is not None:
        opp_thresholds["profit_take_pct"] = float(args.opp_profit_take)
    if args.opp_drawdown is not None:
        opp_thresholds["hold_drawdown_pct"] = float(args.opp_drawdown)
    if args.opp_momentum_positive is not None:
        opp_thresholds["momentum_positive_pct"] = float(args.opp_momentum_positive)
    if args.opp_momentum_negative is not None:
        opp_thresholds["momentum_negative_pct"] = float(args.opp_momentum_negative)
    if args.opp_reentry_buffer is not None:
        opp_thresholds["reentry_buffer_pct"] = float(args.opp_reentry_buffer)
    if args.opp_redeploy_bias is not None:
        opp_thresholds["redeploy_bias"] = float(args.opp_redeploy_bias)
    if opp_thresholds:
        payload["opportunity_thresholds"] = opp_thresholds

    # Ensure execute is False when dry_run is true
    if payload["dry_run"]:
        payload["execute"] = False

    inv = getattr(plan_profit_harvest, 'invoke', None)

    def _call(payload_dict):
        if callable(inv):
            return inv(payload_dict)  # type: ignore[arg-type]
        try:
            return plan_profit_harvest(**payload_dict)
        except TypeError:
            return plan_profit_harvest(payload_dict)  # type: ignore[misc]

    res = _call(payload)

    if isinstance(res, dict) and isinstance(res.get("summary"), dict):
        summary: Dict[str, Any] = res.get("summary") or {}
    else:
        summary = {}
    if isinstance(res, dict) and res.get("success"):
        opp_plan = res.get("opportunity_plan") or {}
        opps = opp_plan.get("opportunities") or []
        if opps:
            print("Top opportunity actions:", file=sys.stderr)
            for opp in opps[:5]:
                action = opp.get("action")
                score = opp.get("score")
                netuid = opp.get("netuid")
                reason = opp.get("reason") or ""
                print(f"  netuid {netuid}: {action} (score {score}) - {reason}", file=sys.stderr)
        if summary and summary.get("execution_blocked"):
            holds = res.get("momentum_holds") or []
            netuids = ", ".join(str(h.get("netuid")) for h in holds) if holds else "see opportunity_plan"
            print(f"Execution blocked due to high-momentum positions ({netuids}); review plan before executing.", file=sys.stderr)

    output_payload = res
    can_execute = (
        bool(payload.get("dry_run", True))
        and isinstance(res, dict)
        and res.get("success")
        and not (summary or {}).get("execution_blocked")
    )
    tao_est = float(summary.get("estimated_unstake_tao", 0.0) or 0.0)
    if args.approve and can_execute and tao_est > 0:
        exec_payload = dict(payload)
        exec_payload["dry_run"] = False
        exec_payload["execute"] = True
        exec_res = _call(exec_payload)
        output_payload = {"plan": res, "execution": exec_res}

    print(json.dumps(output_payload, indent=2, sort_keys=False))


if __name__ == "__main__":
    main()
