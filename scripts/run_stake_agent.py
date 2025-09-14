#!/usr/bin/env python3
from __future__ import annotations

import sys
import os
# Add project root to Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

if __name__ == "__main__":
    try:
        from agents.stake_agent import run_cli_pure as run_cli
    except Exception as e:
        raise SystemExit(
            "Stake agent dependencies missing. Install: uv add langgraph langchain-core langchain-ollama\n"
            f"Error: {e}"
        )
    run_cli()
