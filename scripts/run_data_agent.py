#!/usr/bin/env python3
"""
Runner for the consolidated Data Agent.
Usage:
  python scripts/run_data_agent.py
"""
from __future__ import annotations

import sys
import os


def main() -> int:
    # Ensure project root is on sys.path so 'agents' package is importable
    try:
        this_dir = os.path.dirname(os.path.abspath(__file__))
        project_root = os.path.dirname(this_dir)
        if project_root not in sys.path:
            sys.path.insert(0, project_root)
    except Exception:
        pass
    try:
        from agents.data_agent import run_cli_pure as run_cli
    except Exception as e:
        print("Failed to import Data Agent. Make sure dependencies are installed (langgraph, langchain-core, langchain-ollama).")
        print(f"Error: {e}")
        return 1
    # Show a helpful menu on startup for conversational usage
    run_cli(show_help_on_start=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
