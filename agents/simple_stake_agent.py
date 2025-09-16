from __future__ import annotations

"""
Simple Stake Agent (from-scratch minimal version)
- Uses LangChain + Ollama (via config.get_ollama_llm)
- Exposes ONE safe tool: stake_list (read-only)
- Minimal manual tool-calling loop (no LangGraph dependency required)

Run:
  python agents/simple_stake_agent.py

Example prompts:
  "show my stake"
  "stake list with wallet STSCryptoVid"

Notes:
- This is intentionally minimal to give you a clean baseline.
- It uses your existing btcli wrapper in tools/stakeTools.py
"""

import json
from typing import Optional, Dict, Any, List

# Pull the configured Ollama LLM factory
from config.config import get_ollama_llm

# LangChain core message types
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage, ToolMessage
from langchain_core.tools import tool

# Reuse your existing btcli helpers
from tools.stakeTools import stake_list_json


SYSTEM = (
    "You are a minimal staking agent.\n"
    "You have exactly one tool: stake_list.\n"
    "When the user asks about their staking or portfolio, CALL the stake_list tool.\n"
    "If the user mentions a wallet (e.g., 'wallet STSCryptoVid'), pass it as wallet_name.\n"
    "Keep responses short and show the real tool output.\n"
)


@tool("stake_list")
def stake_list_tool(wallet_name: Optional[str] = None, wallet_hotkey: Optional[str] = None) -> Dict[str, Any]:
    """Return the current staking positions as JSON.

    Args:
        wallet_name: Optional coldkey wallet name
        wallet_hotkey: Optional hotkey (if your btcli requires it)
    """
    result = stake_list_json(wallet_name=wallet_name, wallet_hotkey=wallet_hotkey)
    # Ensure JSON-serializable output
    return result


def build_minimal_agent():
    """Create an Ollama LLM bound to the single stake_list tool."""
    llm = get_ollama_llm(agent_name="simple_stake_agent", temperature=0.0)
    tools = [stake_list_tool]
    model = llm.bind_tools(tools)
    return model, tools


def run_cli():
    model, tools = build_minimal_agent()
    tool_map = {t.name: t for t in tools}

    messages: List[Any] = [SystemMessage(content=SYSTEM)]

    print("🪙 Simple Stake Agent (Ollama + LangChain)\nType 'exit' to quit.\n")

    while True:
        try:
            user = input("You: ")
        except (EOFError, KeyboardInterrupt):
            print("\nBye")
            break
        if user.strip().lower() in {"exit", "quit"}:
            print("Bye")
            break

        messages.append(HumanMessage(content=user))
        # First model call
        ai = model.invoke(messages)
        messages.append(ai)

        # If the model wants to call a tool, execute it and feed back ToolMessage
        if isinstance(ai, AIMessage) and getattr(ai, "tool_calls", None):
            for call in ai.tool_calls:
                name = call.get("name")
                args = call.get("args", {})
                if name not in tool_map:
                    # Unknown tool; reply with error
                    tool_msg = ToolMessage(
                        tool_call_id=call.get("id", ""),
                        name=name or "unknown",
                        content=json.dumps({
                            "success": False,
                            "error": f"Unknown tool: {name}",
                        })
                    )
                    messages.append(tool_msg)
                    continue

                try:
                    result = tool_map[name].invoke(args)
                    content = json.dumps({"success": True, "data": result})
                except Exception as e:
                    content = json.dumps({"success": False, "error": str(e)})

                tool_msg = ToolMessage(
                    tool_call_id=call.get("id", ""),
                    name=name,
                    content=content,
                )
                messages.append(tool_msg)

            # Call the model again to get a final answer grounded on tool output
            ai2 = model.invoke(messages)
            messages.append(ai2)
            print(f"Agent: {ai2.content}\n")
        else:
            # No tool call; just print model response
            print(f"Agent: {ai.content}\n")


if __name__ == "__main__":
    run_cli()
