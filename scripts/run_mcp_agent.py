#!/usr/bin/env python3
"""
Thin wrapper to run the MCP Ollama Agent interactively for local demos.

Usage: python scripts/run_mcp_agent.py "What tools are available?"
Env:
- MCP_AGENT_MODEL (default: llama3.2)
- MCP_GATEWAY_URL (default: http://127.0.0.1:8010/sse)
"""

import asyncio
import os
import sys


async def main():
    try:
        from agents.mcp_ollama_agent import MCPOllamaAgent
    except Exception as e:
        print(f"Import error: {e}. Install 'mcp' and langchain-ollama dependencies.")
        sys.exit(1)

    model = os.getenv("MCP_AGENT_MODEL", "llama3.2")
    gw = os.getenv("MCP_GATEWAY_URL", "http://127.0.0.1:8010/sse")
    agent = MCPOllamaAgent(model_name=model, gateway_url=gw)

    query = " ".join(sys.argv[1:]) or "List tools and show system info using basic_tool"
    out = await agent.run(query)
    print(out)


if __name__ == "__main__":
    asyncio.run(main())

