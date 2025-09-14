#!/usr/bin/env python3
"""
Runner script for the Risk Agent.

Usage:
    python scripts/run_risk_agent.py
"""
import sys
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def _run_cli():
    from agents.risk_agent import build_risk_agent

    app, config = build_risk_agent()
    state = {"messages": []}

    print("=" * 60)
    print("RISK AGENT CLI")
    print("=" * 60)
    print("This agent is tool-first. Type requests like 'portfolio risk metrics', 'stop loss levels', 'dynamic position sizing'.")
    print("Type 'exit' to quit.")
    while True:
        try:
            msg = input("You: ").strip()
            if msg.lower() in {"exit", "quit"}:
                break
            state["messages"] = state.get("messages", []) + [{"role": "user", "content": msg}]
            state = app.invoke(state, config=config)
            final = state["messages"][-1]
            print("Assistant:", getattr(final, "content", str(final)))
        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"Error: {e}")


if __name__ == "__main__":
    _run_cli()
