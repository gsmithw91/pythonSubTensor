#!/usr/bin/env python3
"""
Runner script for the Rebalance Agent.

Usage:
    python scripts/run_rebalance_agent.py
"""
import sys
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def _run_cli():
    from agents.rebalance_agent import (
        rebalance_status,
        rebalance_now,
        analyze_rebalancing_opportunities,
        generate_rebalancing_plan,
        execute_performance_based_rebalancing,
        validate_rebalancing_plan,
    )

    print("=" * 60)
    print("REBALANCE AGENT CLI")
    print("=" * 60)
    print("Commands:")
    print(" - status")
    print(" - rebalance [dry|live]")
    print(" - analyze (expects that performance analysis exists via analysis agent)")
    print(" - plan (uses last analyze result if available)")
    print(" - validate (uses last plan)")
    print(" - execute [dry|live] (uses last analysis→plan)")
    print("Type 'exit' to quit.")

    last_analysis = None
    last_plan = None

    while True:
        try:
            raw = input("You: ").strip()
            if raw.lower() in {"exit", "quit"}:
                break

            cmd, *args = raw.split()
            cmd = cmd.lower()

            if cmd == "status":
                res = rebalance_status()
                print(res)
            elif cmd == "rebalance":
                mode = (args[0].lower() if args else "dry")
                res = rebalance_now(dry_run=(mode != "live"))
                print(res)
            elif cmd == "analyze":
                # In a full workflow, you'd pass analysis outputs. Here we call a simplified path.
                perf = {"insights": {}, "subnet_performance": {}, "recommendations": []}
                last_analysis = analyze_rebalancing_opportunities(performance_data=perf)
                print(last_analysis)
            elif cmd == "plan":
                if not last_analysis:
                    print("No analysis available. Run 'analyze' first.")
                    continue
                last_plan = generate_rebalancing_plan(opportunities=last_analysis)
                print(last_plan)
            elif cmd == "validate":
                if not last_plan:
                    print("No plan available. Run 'plan' first.")
                    continue
                res = validate_rebalancing_plan(rebalancing_plan=last_plan)
                print(res)
            elif cmd == "execute":
                mode = (args[0].lower() if args else "dry")
                if not last_analysis:
                    print("No analysis available. Run 'analyze' first.")
                    continue
                res = execute_performance_based_rebalancing(
                    performance_analysis=last_analysis,
                    dry_run=(mode != "live")
                )
                print(res)
            else:
                print("Unknown command. Try: status | rebalance [dry|live] | analyze | plan | validate | execute [dry|live]")
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"Error: {e}")


if __name__ == "__main__":
    _run_cli()
