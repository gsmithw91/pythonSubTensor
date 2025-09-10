#!/usr/bin/env python3
"""
Run the 'research_and_stake_all_subnets' workflow end-to-end.

This script:
  1) Discovers available subnets (via registry or btcli)
  2) Generates an investment strategy for the top performers
  3) Converts to an execution plan and prepares batch stake operations
  4) Validates risk and executes (MOCK by default)

Safety: Set real execution by exporting MOCK_STAKE_EXEC=0 (default is 1/mock).
"""

from __future__ import annotations

import os
import sys
import time
from typing import List

sys.path.append('.')

from config.logging_config import get_logger

log = get_logger("run_research_and_stake", extra={"service": "workflow"})


def _get_all_netuids() -> List[int]:
    """Return a list of known netuids from the registry; populate via btcli if empty."""
    try:
        from tools.tools_subnet_registry_db import get_subnet_registry
        res = get_subnet_registry()
        rows = res.get("rows") or []
        if rows:
            return [int(r.get("netuid")) for r in rows if r.get("netuid") is not None]
    except Exception:
        rows = []
    # Fallback: call btcli_subnet_list once to populate registry
    try:
        from tools.tools_btcli import btcli_subnet_list
        _ = btcli_subnet_list.invoke({}) if hasattr(btcli_subnet_list, 'invoke') else btcli_subnet_list()
        from tools.tools_subnet_registry_db import get_subnet_registry
        res = get_subnet_registry()
        rows = res.get("rows") or []
        if rows:
            return [int(r.get("netuid")) for r in rows if r.get("netuid") is not None]
    except Exception:
        pass
    # Last resort: empty list lets strategy tools discover from local OHLC files
    return []


def main():
    # Default to mock execution for safety unless user opts out
    os.environ.setdefault("MOCK_STAKE_EXEC", "1")
    mock = os.getenv("MOCK_STAKE_EXEC", "1") in ("1", "true", "True")
    if mock:
        log.info("MOCK_STAKE_EXEC=1 (no real btcli stake operations will occur)")
    else:
        log.warning("MOCK_STAKE_EXEC=0 (REAL btcli stake operations enabled)")

    # Parameters
    netuids = _get_all_netuids()
    params = {
        "investment_amount": 0.7,
        "risk_tolerance": "moderate",
        "target_timeframe": "24h",
        "netuids": netuids,      # empty => discover from local OHLC
        "top_n": 6,
        "diversification_mode": "equal_weight",
    }

    from tools.tools_orchestrator import (
        create_workflow_state_enhanced,
        execute_workflow_step_enhanced,
        get_workflow_status_enhanced,
    )

    # Create workflow
    inv = getattr(create_workflow_state_enhanced, 'invoke', None)
    wf = inv({
        "workflow_name": "research_and_stake_all_subnets",
        "parameters": params,
        "output_format": "json",
        "enable_real_time_updates": True,
    }) if callable(inv) else create_workflow_state_enhanced(
        workflow_name="research_and_stake_all_subnets",
        parameters=params,
        output_format="json",
        enable_real_time_updates=True,
    )
    if not wf.get("success"):
        print(f"Failed to create workflow: {wf}")
        sys.exit(1)

    workflow_id = wf["workflow_id"]
    print(f"Workflow created: {workflow_id}")

    # Step through workflow
    while True:
        inv_status = getattr(get_workflow_status_enhanced, 'invoke', None)
        status = inv_status({"workflow_id": workflow_id}) if callable(inv_status) else get_workflow_status_enhanced(workflow_id)
        cur = status.get("current_step", 0)
        total = status.get("total_steps", 0)
        if status.get("status") == "completed" or cur >= total:
            break
        next_step = cur + 1
        print(f"Executing step {next_step}/{total} ...")
        inv_step = getattr(execute_workflow_step_enhanced, 'invoke', None)
        res = inv_step({"workflow_id": workflow_id, "step_number": next_step}) if callable(inv_step) else execute_workflow_step_enhanced(workflow_id=workflow_id, step_number=next_step)
        if not res.get("success"):
            print(f"Step {next_step} failed: {res}")
            break
        # Small pause to keep logs readable
        time.sleep(0.5)

    # Final status
    inv_status = getattr(get_workflow_status_enhanced, 'invoke', None)
    final_status = inv_status({"workflow_id": workflow_id}) if callable(inv_status) else get_workflow_status_enhanced(workflow_id)
    print("\nFinal workflow status:")
    print({
        k: final_status.get(k)
        for k in ("workflow_id", "status", "progress_percentage", "current_step", "total_steps")
    })
    # Show any prepared operations summary
    sc = final_status.get("shared_context", {}) or {}
    ops = sc.get("batch_operations") or []
    if ops:
        total_amt = sum(float(o.get("amount", 0.0)) for o in ops)
        print(f"Prepared {len(ops)} operations totaling {total_amt:.6f} TAO")
        # Show first few operations
        print("Sample operations:", ops[:5])
    else:
        print("No batch operations found in context (check logs)")


if __name__ == "__main__":
    main()
