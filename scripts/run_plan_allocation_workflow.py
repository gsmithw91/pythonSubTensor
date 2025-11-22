#!/usr/bin/env python3
"""
Run the 'plan_allocation_workflow' orchestrator with parameters.

Creates the workflow with your wallet, amount, strategy, freeze list, and guards,
executes each step in order, and prints a concise summary.

Usage:
  python scripts/run_plan_allocation_workflow.py \
    --amount 0.5 --strategy risk \
    --freeze 3,17 --no-sell 1 \
    --threshold-pct 2.0 --min-trade 0.05 \
    --min-keep 3:0.2,17:0.1 \
    --min-trade-map 45:0.02,46:0.03 \
    --execute 0
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from typing import Any, Dict, List, Optional

import requests


def _base_url() -> str:
    return (os.getenv("BACKEND_BASE_URL") or "http://127.0.0.1:5001").rstrip("/")


def _post(path: str, payload: Dict[str, Any], timeout: float = 60.0) -> Dict[str, Any]:
    url = f"{_base_url()}{path}"
    resp = requests.post(url, json=payload, timeout=timeout)
    resp.raise_for_status()
    try:
        return resp.json()
    except Exception:
        return {"success": False, "error": f"Non-JSON response from {path}", "status_code": resp.status_code, "text": resp.text[:1000]}


def _get(path: str, timeout: float = 30.0) -> Dict[str, Any]:
    url = f"{_base_url()}{path}"
    resp = requests.get(url, timeout=timeout)
    resp.raise_for_status()
    try:
        return resp.json()
    except Exception:
        return {"success": False, "error": f"Non-JSON response from {path}", "status_code": resp.status_code, "text": resp.text[:1000]}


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


def _parse_map(s: str | None) -> Dict[int, float]:
    if not s:
        return {}
    out: Dict[int, float] = {}
    for part in str(s).split(','):
        if ':' not in part:
            continue
        k, v = part.split(':', 1)
        try:
            out[int(k.strip())] = float(v.strip())
        except Exception:
            continue
    return out


def _wait_for_step_completion(workflow_id: str, step_number: int, timeout: float, poll_interval: float = 2.0) -> Dict[str, Any]:
    """Poll workflow status until the given step_number is completed or timeout.

    Returns the latest status dict (GET /status).
    """
    deadline = time.time() + float(timeout)
    last_status: Dict[str, Any] = {}
    while time.time() < deadline:
        try:
            status = _get(f"/api/orchestrator/workflow/{workflow_id}/status")
            last_status = status if isinstance(status, dict) else {}
            steps = (status.get("steps_status") or []) if isinstance(status, dict) else []
            if isinstance(steps, list) and len(steps) >= step_number:
                step = steps[step_number - 1] or {}
                st = (step.get("status") or "").lower()
                if st in ("completed", "failed", "error"):
                    return status
            # Also break if overall workflow completed
            if (status.get("status") or "").lower() == "completed":
                return status
        except Exception:
            pass
        time.sleep(max(0.2, float(poll_interval)))
    return last_status or {"error": "wait_timeout", "workflow_id": workflow_id}


def main() -> None:
    ap = argparse.ArgumentParser(description="Run orchestrator workflows via API (plan allocation or rebalance)")
    ap.add_argument("--workflow", dest="workflow_name", default="plan_allocation_workflow",
                    help="Workflow template to run (plan_allocation_workflow or rebalance_with_decision)")
    ap.add_argument("--wallet-name", dest="wallet_name",
                    default=os.getenv("PORTFOLIO_WALLET_NAME") or os.getenv("COLDKEY_WALLET_NAME") or "STSCryptoVid")
    ap.add_argument("--amount", dest="amount", type=float, default=None,
                    help="TAO amount to allocate (required for plan_allocation_workflow)")
    ap.add_argument("--strategy", dest="strategy", default="risk",
                    help="Allocation strategy for plan_allocation_workflow")
    ap.add_argument("--freeze", dest="freeze", default="", help="Comma-separated netuids to freeze (no changes)")
    ap.add_argument("--candidates", dest="candidates", default="", help="Comma-separated candidate netuids (optional)")
    ap.add_argument("--top-n", dest="top_n", type=int, default=10)
    ap.add_argument("--timeframe", dest="timeframe", default="24h", help="Data timeframe for risk/momentum sizing")
    ap.add_argument("--res-hint", dest="res_hint", default="5m", help="Resolution hint for data fetch (e.g., 1m,5m)")
    ap.add_argument("--risk-tolerance", dest="risk_tolerance", default="moderate")
    ap.add_argument("--max-weight", dest="max_weight", type=float, default=0.5)
    ap.add_argument("--min-stake", dest="min_stake", type=float, default=0.1)
    ap.add_argument("--threshold-pct", dest="threshold_pct", type=float, default=2.0)
    ap.add_argument("--min-trade", dest="min_trade", type=float, default=0.05)
    ap.add_argument("--no-sell", dest="no_sell", type=int, default=0)
    ap.add_argument("--min-keep", dest="min_keep", default="", help="Map 'netuid:tao' e.g., 3:0.2,17:0.1")
    ap.add_argument("--min-trade-map", dest="min_trade_map", default="", help="Map 'netuid:tao' for local min trades")
    ap.add_argument("--diversification-mode", dest="diversification_mode", default="equal_weight",
                    help="Diversification mode for decision agent (equal_weight|weighted|single)")
    ap.add_argument("--target-timeframe", dest="target_timeframe", default="24h",
                    help="Target timeframe for rebalance_with_decision workflow")
    ap.add_argument("--execute", dest="execute", type=int, default=0,
                    help="1=execute actions (if supported), 0=plan only")
    ap.add_argument("--step-timeout", dest="step_timeout", type=float, default=300.0,
                    help="Timeout (seconds) per workflow step request")
    ap.add_argument("--poll-interval", dest="poll_interval", type=float, default=2.0,
                    help="Seconds between status polls when waiting on a running step")
    ap.add_argument("--summary-mode", dest="summary_mode", default="detailed",
                    choices=["detailed", "compact", "actions"], help="Summary verbosity for final output")
    ap.add_argument("--out", dest="out_path", default="", help="Optional path to write plan/execution JSON")
    args = ap.parse_args()

    workflow_name = str(args.workflow_name or "plan_allocation_workflow").strip() or "plan_allocation_workflow"
    supported_workflows = {"plan_allocation_workflow", "rebalance_with_decision"}
    if workflow_name not in supported_workflows:
        ap.error(f"Unsupported workflow '{workflow_name}'. Supported workflows: {', '.join(sorted(supported_workflows))}")

    if workflow_name == "plan_allocation_workflow":
        if args.amount is None:
            ap.error("--amount is required for plan_allocation_workflow")
        parameters = {
            "wallet_name": args.wallet_name,
            "amount": float(args.amount),
            "strategy": str(args.strategy),
            "freeze_netuids": _parse_int_list(args.freeze),
            "candidate_netuids": _parse_int_list(args.candidates),
            "top_n": int(args.top_n),
            "timeframe": str(args.timeframe),
            "res_hint": str(args.res_hint),
            "risk_tolerance": str(args.risk_tolerance),
            "max_weight": float(args.max_weight),
            "min_stake": float(args.min_stake),
            "threshold_pct": float(args.threshold_pct),
            "min_trade_tao": float(args.min_trade),
            "no_sell": bool(args.no_sell),
            "min_keep_tao": _parse_map(args.min_keep),
            "min_trade_map": _parse_map(args.min_trade_map),
            "execute": bool(args.execute),
        }
    else:  # rebalance_with_decision
        parameters = {
            "wallet_name": args.wallet_name,
            "risk_tolerance": str(args.risk_tolerance),
            "target_timeframe": str(args.target_timeframe or args.timeframe),
            "diversification_mode": str(args.diversification_mode),
            "execute": bool(args.execute),
        }
        if args.amount is not None:
            parameters["amount"] = float(args.amount)

    create_payload = {
        "workflow_name": workflow_name,
        "parameters": parameters,
    }
    print(f"Creating workflow {workflow_name} @ {_base_url()} ...")
    create = _post("/api/orchestrator/workflow", create_payload)
    if not isinstance(create, dict) or create.get("error"):
        print("Error creating workflow:", json.dumps(create, indent=2))
        sys.exit(1)
    workflow_id = create.get("workflow_id") or create.get("id") or create.get("data", {}).get("workflow_id")
    if not workflow_id:
        print("Failed to obtain workflow_id:", json.dumps(create, indent=2))
        sys.exit(1)
    print("Workflow ID:", workflow_id)

    # Execute steps until completed
    expected_step = 1
    while True:
        try:
            exec_wrapped = _post(
                f"/api/orchestrator/workflow/{workflow_id}/step",
                {},
                timeout=float(args.step_timeout or 300.0),
            )
        except requests.exceptions.ReadTimeout:
            # On timeout, poll for completion of the expected step
            print(f"Step {expected_step} -> running (timeout), polling for completion ...")
            status = _wait_for_step_completion(workflow_id, expected_step, float(args.step_timeout or 300.0), float(args.poll_interval or 2.0))
            # Determine if another step exists
            steps = (status.get("steps_status") or []) if isinstance(status, dict) else []
            if isinstance(steps, list) and len(steps) >= expected_step:
                st = ((steps[expected_step - 1] or {}).get("status") or "").lower()
                print(f"Step {expected_step} -> {st or 'unknown'}")
            # Decide whether to continue
            # If overall completed or no next step, break; else continue to next expected_step
            wf_done = (status.get("status") or "").lower() == "completed"
            if wf_done:
                break
            expected_step += 1
            continue

        exec_res = exec_wrapped.get("data") if isinstance(exec_wrapped, dict) else None
        if not isinstance(exec_res, dict) or exec_res.get("error"):
            print("Execute step error:", json.dumps(exec_wrapped, indent=2))
            break
        status_name = exec_res.get("workflow_status") or "unknown"
        step_no = int(exec_res.get("step_number") or expected_step)
        print(f"Step {step_no} -> {status_name}")
        # If the step is still running (some backends may return quickly), poll until completed
        if str(status_name).lower() == "running":
            _ = _wait_for_step_completion(workflow_id, step_no, float(args.step_timeout or 300.0), float(args.poll_interval or 2.0))
        # Decide next
        if not exec_res.get("next_step"):
            break
        expected_step = step_no + 1

    # Final status
    status = _get(f"/api/orchestrator/workflow/{workflow_id}/status")
    print("\nFinal Workflow Status:")
    print(json.dumps(status, indent=2))

    # Summary + optional export
    summary_mode = str(args.summary_mode or "detailed").lower()
    summary_payload: Dict[str, Any] = {"workflow_id": workflow_id, "workflow_name": workflow_name}
    sc = (status.get("shared_context") or {}) if isinstance(status, dict) else {}

    def _sum_amount(entries: List[Dict[str, Any]], keys: List[str]) -> float:
        total = 0.0
        for entry in entries or []:
            for key in keys:
                if key in entry and entry[key] is not None:
                    try:
                        total += float(entry[key])
                        break
                    except Exception:
                        continue
        return total

    try:
        if workflow_name == "plan_allocation_workflow":
            plan_block = sc.get("plan") or {}
            if isinstance(plan_block, dict) and "actions" not in plan_block and isinstance(plan_block.get("plan"), dict):
                plan_block = plan_block.get("plan") or {}
            if (not plan_block) and isinstance(sc.get("stake_agent_results"), dict):
                maybe = sc["stake_agent_results"].get("plan")
                if isinstance(maybe, dict):
                    plan_block = maybe
            actions = plan_block.get("actions") or []
            floors = plan_block.get("min_keep_tao") or {}
            trade_map = plan_block.get("min_trade_map") or {}
            summary_payload.update({"plan": plan_block, "actions": actions})
            print("\nSummary:")
            if summary_mode == "compact":
                tgt_total = plan_block.get("target_total_tao")
                total_str = f"{tgt_total:.6f}" if isinstance(tgt_total, (int, float)) else tgt_total
                print(f"- Plan actions={len(actions)} total_target={total_str} no_sell={bool(plan_block.get('no_sell'))} floors={len(floors)} guards={len(trade_map)}")
            elif summary_mode == "actions":
                if actions:
                    for idx, a in enumerate(actions, start=1):
                        kind = (a.get("type") or "").upper()
                        netuid = a.get("netuid")
                        amt = a.get("amount_tao") or a.get("amount_alpha") or ""
                        drift = a.get("drift_pct")
                        drift_s = f" drift {drift}%" if drift is not None else ""
                        print(f"{idx:>2}. {kind} netuid {netuid} {amt}{drift_s}")
                else:
                    print("- No actions proposed.")
            else:
                print(f"- Actions proposed: {len(actions)}")
                tgt_total = plan_block.get("target_total_tao")
                if tgt_total is not None:
                    print(f"- Target total TAO: {tgt_total}")
                print(f"- Constraint: no-sell {'enabled' if plan_block.get('no_sell') else 'disabled'}")
                if isinstance(floors, dict) and floors:
                    print(f"- Floors set for {len(floors)} subnet(s)")
                if isinstance(trade_map, dict) and trade_map:
                    print(f"- Per-subnet min trades for {len(trade_map)} subnet(s)")
                if actions:
                    preview = actions if summary_mode == "actions" else actions[: min(7, len(actions))]
                    print("- Preview:")
                    for a in preview:
                        kind = (a.get("type") or "").upper()
                        n = a.get("netuid")
                        amt = a.get("amount_tao") or a.get("amount_alpha")
                        unit = "TAO" if a.get("amount_tao") is not None else ("α" if a.get("amount_alpha") is not None else "")
                        drift = a.get("drift_pct")
                        drift_s = f" drift {drift}%" if drift is not None else ""
                        print(f"  • {kind} netuid {n} {amt} {unit}{drift_s}")
        else:  # rebalance_with_decision
            exec_plan = sc.get("execution_plan") or {}
            if not exec_plan:
                dec_res = sc.get("decision_agent_results") or {}
                if isinstance(dec_res, dict):
                    exec_plan = dec_res.get("execution_plan") or dec_res.get("staking_actions") or {}
            batch_ops = sc.get("batch_operations") or []
            validation = sc.get("stake_agent_results") if isinstance(sc.get("stake_agent_results"), dict) else {}
            actions = exec_plan.get("actions") or []
            plan_total = _sum_amount(actions, ["amount_tao", "amount"])
            batch_total = _sum_amount(batch_ops, ["amount", "amount_tao"])
            issues = []
            warnings = []
            if isinstance(validation, dict):
                issues = validation.get("issues") or validation.get("errors") or []
                warnings = validation.get("warnings") or []
            summary_payload.update({
                "execution_plan": exec_plan,
                "actions": actions,
                "batch_operations": batch_ops,
                "risk_validation": validation,
            })
            print("\nSummary:")
            if summary_mode == "compact":
                print(f"- Rebalance actions={len(actions)} batch_ops={len(batch_ops)} total_plan={plan_total:.6f}TAO validation_passed={validation.get('passed')}")
            elif summary_mode == "actions":
                if actions:
                    for idx, act in enumerate(actions, start=1):
                        action_type = act.get("action_type") or act.get("type") or ""
                        subnet = act.get("subnet_id") or act.get("netuid")
                        amt = act.get("amount_tao") or act.get("amount")
                        try:
                            amt = f"{float(amt):.6f}"
                        except Exception:
                            pass
                        print(f"{idx:>2}. {action_type} subnet {subnet} {amt}")
                else:
                    print("- No execution actions proposed.")
            else:
                wallet_balance = sc.get("wallet_balance") or sc.get("current_wallet_balance")
                if wallet_balance is not None:
                    try:
                        bal_fmt = f"{float(wallet_balance):.6f}"
                    except Exception:
                        bal_fmt = str(wallet_balance)
                    print(f"- Wallet balance detected: {bal_fmt} TAO")
                print(f"- Execution plan actions: {len(actions)} totaling ~{plan_total:.6f} TAO")
                print(f"- Batch operations prepared: {len(batch_ops)} totaling ~{batch_total:.6f} TAO")
                print(f"- Risk validation: {'passed' if validation.get('passed', True) else 'FAILED'}")
                if issues:
                    print(f"- Issues: {len(issues)}")
                if warnings:
                    print(f"- Warnings: {len(warnings)}")
                if actions:
                    preview = actions[: min(7, len(actions))]
                    print("- Preview:")
                    for act in preview:
                        action_type = act.get("action_type") or act.get("type") or ""
                        subnet = act.get("subnet_id") or act.get("netuid")
                        amt = act.get("amount_tao") or act.get("amount")
                        try:
                            amt_fmt = f"{float(amt):.6f}"
                        except Exception:
                            amt_fmt = amt
                        print(f"  • {action_type} subnet {subnet} {amt_fmt}")
    except Exception as exc:
        print(f"\nSummary unavailable: {exc}")

    if args.out_path:
        out_payload = summary_payload.copy()
        out_payload["shared_context"] = sc
        try:
            with open(args.out_path, "w") as fh:
                json.dump(out_payload, fh, indent=2)
            print(f"\nSaved workflow snapshot to {args.out_path}")
        except Exception as exc:
            print(f"\nFailed to write {args.out_path}: {exc}")


if __name__ == "__main__":
    main()
