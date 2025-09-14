#!/usr/bin/env python3
"""
Runner script for the Backtest Agent.
Provides a minimal interactive CLI using the agent's build function.

Usage:
    python scripts/run_backtest_agent.py
"""
import sys
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def _run_cli():
    from agents.backtest_agent import build_backtest_agent

    app = build_backtest_agent()
    state = {"messages": []}

    print("=" * 60)
    print("BACKTEST AGENT CLI")
    print("=" * 60)
    print("Describe a backtest, e.g., 'run equal weight backtest on 1h data for subnets 18 82 94' or 'exit'.")
    while True:
        try:
            msg = input("You: ").strip()
            if msg.lower() in {"exit", "quit"}:
                break
            state["messages"] = state.get("messages", []) + [{"role": "user", "content": msg}]
            state = app.invoke(state)
            final = state["messages"][-1]
            print("Assistant:", getattr(final, "content", str(final)))
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"Error: {e}")


if __name__ == "__main__":
    _run_cli()
