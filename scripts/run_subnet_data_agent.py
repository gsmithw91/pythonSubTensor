from __future__ import annotations

if __name__ == "__main__":
    try:
        from agents.subnet_data_agent import run_cli
    except Exception as e:
        raise SystemExit(
            "Subnet data agent dependencies missing. Install: pip install langgraph langchain-core langchain-ollama\n"
            f"Error: {e}"
        )
    run_cli()
