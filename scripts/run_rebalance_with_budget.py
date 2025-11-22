#!/usr/bin/env python3
"""
Run the 'rebalance_with_budget' orchestrator workflow end-to-end.

Creates the workflow with your wallet, timeframe, threshold, and TAO budget,
executes each step in order, and prints a concise summary (plan, validation,
and execution result if live).

Usage:
  python scripts/run_rebalance_with_budget.py \
    --wallet-name STSCryptoVid \
    --budget-tao 0.46 \
    --timeframe 24h \
    --threshold 0.10 \
    --dry-run 1

Environment:
  BACKEND_BASE_URL (default http://127.0.0.1:5001)
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from typing import Any, Dict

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


def main() -> None:
    ap = argparse.ArgumentParser(description="Run rebalance_with_budget orchestrator workflow")
    ap.add_argument("--wallet-name", dest="wallet_name", default=os.getenv("PORTFOLIO_WALLET_NAME") or os.getenv("COLDKEY_WALLET_NAME") or "STSCryptoVid")
    ap.add_argument("--budget-tao", dest="budget_tao", type=float, required=True, help="Max TAO to rebalance (cap)")
    ap.add_argument("--timeframe", dest="timeframe", default="24h")
    ap.add_argument("--threshold", dest="threshold", type=float, default=0.10, help="Rebalancing threshold (fraction, e.g., 0.10 = 10%)")
    ap.add_argument("--dry-run", dest="dry_run", type=int, default=1, help="1=dry run, 0=live execute last step")
    args = ap.parse_args()

    # 1) Create workflow
    create_payload = {
        "workflow_name": "rebalance_with_budget",
        "parameters": {
            "wallet_name": args.wallet_name,
            "timeframe": args.timeframe,
            "rebalancing_threshold": float(args.threshold),
            "max_rebalance_amount": float(args.budget_tao),
            "dry_run": bool(args.dry_run),
        },
    }
    print(f"Creating workflow rebalance_with_budget @ {_base_url()} ...")
    # Server exposes POST /api/orchestrator/workflow (not /workflow/create)
    create = _post("/api/orchestrator/workflow", create_payload)
    if not isinstance(create, dict) or create.get("error"):
        print("Error creating workflow:", json.dumps(create, indent=2))
        sys.exit(1)
    workflow_id = create.get("workflow_id") or create.get("id") or create.get("data", {}).get("workflow_id")
    if not workflow_id:
        print("Failed to obtain workflow_id:", json.dumps(create, indent=2))
        sys.exit(1)
    print("Workflow ID:", workflow_id)

    # 2) Execute steps until completed
    while True:
        # Server expects POST /api/orchestrator/workflow/<workflow_id>/step
        exec_wrapped = _post(f"/api/orchestrator/workflow/{workflow_id}/step", {})
        # The route wraps tool output as { success, output_type, timestamp, data, metadata }
        exec_res = exec_wrapped.get("data") if isinstance(exec_wrapped, dict) else None
        if not isinstance(exec_res, dict) or exec_res.get("error"):
            print("Execute step error:", json.dumps(exec_wrapped, indent=2))
            break
        status = exec_res.get("workflow_status") or "unknown"
        step_no = exec_res.get("step_number")
        print(f"Step {step_no} -> {status}")
        # Small pause to avoid hammering
        time.sleep(0.5)
        if not exec_res.get("next_step"):
            break

    # 3) Fetch final status
    status = _get(f"/api/orchestrator/workflow/{workflow_id}/status")
    print("\nFinal Workflow Status:")
    print(json.dumps(status, indent=2))

    # 4) Print concise summary for humans
    try:
        sc = (status.get("shared_context") or {}) if isinstance(status, dict) else {}
        plan = sc.get("rebalancing_plan") or {}
        valid = sc.get("validation_result") or {}
        exec_result = sc.get("execution_result") or {}
        print("\nSummary:")
        print(f"- Actions planned: {len(plan.get('actions') or [])}")
        if plan.get("summary"):
            print(f"- Total TAO to move: {plan['summary'].get('total_amount_to_move')}")
        print(f"- Validation valid: {valid.get('valid')}")
        if valid.get("warnings"):
            print(f"- Warnings: {len(valid.get('warnings') or [])}")
        if exec_result:
            print(f"- Execution success: {exec_result.get('success', True)} | mode: {'dry' if args.dry_run else 'live'}")
    except Exception:
        pass


if __name__ == "__main__":
    main()
