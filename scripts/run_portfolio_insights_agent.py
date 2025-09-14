#!/usr/bin/env python3
"""
Runner script for the Portfolio Insights Agent.

Usage:
    python scripts/run_portfolio_insights_agent.py
"""
import sys
from pathlib import Path

# Add project root to Python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def _run_cli():
    from agents.portfolio_insights_agent import build_portfolio_insights_agent

    app, config = build_portfolio_insights_agent()
    state = {"messages": []}

    print("=" * 60)
    print("PORTFOLIO INSIGHTS AGENT CLI")
    print("=" * 60)
    print("Try: 'portfolio status', 'analyze performance', or 'quick returns 24h'. Type 'exit' to quit.")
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
