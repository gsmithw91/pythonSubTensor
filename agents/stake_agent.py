from __future__ import annotations

import os
from typing import Annotated, List, Dict, Any

try:
    from typing_extensions import TypedDict
except Exception:  # py3.11 has typing.TypedDict, but keep compat
    from typing import TypedDict  # type: ignore


def get_ollama_llm(*, temperature: float = 0.0):
    """
    Returns a LangChain ChatOllama model if available.
    Configure with env OLLAMA_MODEL (default: llama3.1:latest).
    """
    try:
        from langchain_ollama import ChatOllama
    except Exception as e:  # pragma: no cover - optional dependency
        raise RuntimeError(
            "langchain_ollama not installed. Install: pip install langchain-ollama"
        ) from e

    model = os.getenv("OLLAMA_MODEL", "llama3.1:latest")
    return ChatOllama(model=model, temperature=temperature)


try:
    from langgraph.graph import StateGraph, START, END
    from langgraph.graph.message import add_messages
    from langgraph.prebuilt import ToolNode
    from langchain_core.messages import BaseMessage, AIMessage
except Exception as e:  # pragma: no cover - optional dependency
    # Provide a helpful error at import time for the runner.
    _IMPORT_ERROR = e
    StateGraph = None  # type: ignore
    START = END = None  # type: ignore
    ToolNode = None  # type: ignore
    BaseMessage = AIMessage = object  # type: ignore
    def add_messages(x):  # type: ignore
        return x


from tools.tools_btcli import (
    btcli_wallet_balance,
    btcli_subnet_list,
    btcli_subnet_show,
    btcli_stake_list,
    btcli_stake_add,
    btcli_stake_remove,
    btcli_stake_move,
    btcli_stake_transfer,
)
from logs.logger import log_agent_interaction


class StakeState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]


SYSTEM = (
    "Bittensor staking assistant with enhanced stake management.\n"
    "\n"
    "STAKING WORKFLOW:\n"
    "1. LIST STAKES: Use btcli_stake_list() with NO parameters - it automatically uses default wallet config\n"
    "2. ADD STAKES: Use btcli_stake_add with TAO amounts (e.g., amount='0.1' for 0.1 TAO)\n"
    "3. REMOVE STAKES: Use btcli_stake_remove with ALPHA amounts from stake list (e.g., amount='10.5' for 10.5 alpha)\n"
    "\n"
    "CRITICAL AMOUNT RULES:\n"
    "- Stake ADD: Use TAO amounts (τ) - what you want to invest\n"
    "- Stake REMOVE: Use ALPHA amounts (ᚦ/ز/ᚃ/etc) - from the 'alpha_amount' field in stake list\n"
    "- Always call btcli_stake_list BEFORE removal to see available alpha amounts\n"
    "\n"
    "IMPORTANT: All tools automatically use default wallet configuration (STSCryptoVid/TestHotKey).\n"
    "Do NOT pass wallet_name or wallet_hotkey parameters unless user specifies different wallet.\n"
    "Call btcli_stake_list() with empty parameters {} to use default config.\n"
    "\n"
    "Available tools: list balances, list subnets, show subnet validators,\n"
    "list current stakes, and perform stake add/remove/move/transfer.\n"
    "Summarize results succinctly and include any returned stdout/stderr when an action fails."
)


def build_stake_agent():
    if StateGraph is None:  # missing deps
        raise RuntimeError(
            "LangGraph/LangChain not installed. Install: pip install langgraph langchain-core langchain-ollama"
        ) from _IMPORT_ERROR

    llm = get_ollama_llm(temperature=0.0)

    tools = [
        btcli_wallet_balance,
        btcli_subnet_list,
        btcli_subnet_show,
        btcli_stake_list,
        btcli_stake_add,
        btcli_stake_remove,
        btcli_stake_move,
        btcli_stake_transfer,
    ]
    model_with_tools = llm.bind_tools(tools)

    def call_model(state: StakeState):
        messages: List[Dict[str, Any]] = [{"role": "system", "content": SYSTEM}] + state["messages"]
        resp = model_with_tools.invoke(messages)
        return {"messages": [resp]}

    def should_continue(state: StakeState):
        last = state["messages"][-1]
        if isinstance(last, AIMessage) and last.tool_calls:
            return "tools"
        return "end"

    graph = StateGraph(StakeState)
    graph.add_node("model", call_model)
    graph.add_node("tools", ToolNode(tools))

    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", should_continue, {"tools": "tools", "end": END})
    graph.add_edge("tools", "model")

    return graph.compile()


def run_cli():
    agent = build_stake_agent()
    state: StakeState = {"messages": []}
    print("Stake Agent (Ollama). Type 'exit' to quit.\n")
    while True:
        try:
            user = input("You: ")
        except (EOFError, KeyboardInterrupt):
            print("\nBye")
            break
        if user.strip().lower() in {"exit", "quit"}:
            print("Bye")
            break
        state["messages"] = state.get("messages", []) + [{"role": "user", "content": user}]
        state = agent.invoke(state)
        if state.get("messages"):
            ai_response = state['messages'][-1].content
            print(f"Assistant: {ai_response}\n")
            
            # Log the interaction
            tool_calls = []
            if hasattr(state['messages'][-1], 'tool_calls') and state['messages'][-1].tool_calls:
                tool_calls = [{"name": tc.get("name"), "args": tc.get("args")} for tc in state['messages'][-1].tool_calls]
            
            log_agent_interaction(user, ai_response, tool_calls)

