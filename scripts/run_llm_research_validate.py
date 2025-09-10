#!/usr/bin/env python3
"""
Run the 'llm_research_validate_only' workflow.

Uses LLM agents to generate a strategy, convert to actions, and validate risk.
Does NOT execute staking operations (dry-run only).
"""

from __future__ import annotations

import os
import sys
import time

sys.path.append('.')

from config.logging_config import get_logger

log = get_logger("run_llm_research_validate", extra={"service": "workflow"})


def main():
    # Ensure real mode is set (no effect here since we don't execute)
    os.environ.setdefault("MOCK_STAKE_EXEC", "0")

    params = {
        "investment_amount": 0.7,
        "risk_tolerance": "moderate",
        "target_timeframe": "24h",
        "netuids": [],   # allow strategy agent to discover from local data/DB
        "top_n": 6,
        "diversification_mode": "equal_weight",
    }

    from tools.tools_orchestrator import (
        create_workflow_state_enhanced,
        execute_workflow_step_enhanced,
        get_workflow_status_enhanced,
    )

    inv = getattr(create_workflow_state_enhanced, 'invoke', None)
    wf = inv({
        "workflow_name": "llm_research_validate_only",
        "parameters": params,
        "output_format": "json",
        "enable_real_time_updates": True,
    }) if callable(inv) else create_workflow_state_enhanced(
        workflow_name="llm_research_validate_only",
        parameters=params,
        output_format="json",
        enable_real_time_updates=True,
    )

    if not wf.get("success"):
        print(f"Failed to create workflow: {wf}")
        sys.exit(1)
    workflow_id = wf["workflow_id"]
    print(f"Workflow created: {workflow_id}")

    # Run steps to completion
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
        time.sleep(0.3)

    final_status = inv_status({"workflow_id": workflow_id}) if callable(inv_status) else get_workflow_status_enhanced(workflow_id)
    print("\nFinal status:")
    summary = {k: final_status.get(k) for k in ("workflow_id","status","progress_percentage","current_step","total_steps")}
    print(summary)
    sc = final_status.get("shared_context", {}) or {}
    ops = sc.get("batch_operations") or sc.get("stake_operations") or []
    print(f"Prepared operations: {len(ops)} (dry-run)")
    if ops:
        total = sum(float(o.get("amount", 0.0)) for o in ops)
        print(f"Total TAO: {total:.6f}")
        print("Sample:", ops[:5])


if __name__ == "__main__":
    main()

