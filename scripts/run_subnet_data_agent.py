#!/usr/bin/env python3
from __future__ import annotations

import sys
import os
# Add project root to Python path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

if __name__ == "__main__":
    # Ensure a sane default for the shared Generic DB used by registry upserts
    os.environ.setdefault("GENERIC_DB_PATH", os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "system.db"))
    try:
        from agents.subnet_data_agent import run_cli
    except Exception as e:
        raise SystemExit(
            "Subnet data agent dependencies missing. Install: uv add langgraph langchain-core langchain-ollama\n"
            f"Error: {e}"
        )
    run_cli()
