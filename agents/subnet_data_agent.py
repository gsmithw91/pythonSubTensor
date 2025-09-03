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


from tools.tools_tao import (
    fetch_tao_live,
    fetch_tao_history,
    fetch_tao_ohlc,
    save_tao_history_csv,
    save_tao_ohlc_csv,
)
from tools.tools_subnet import (
    fetch_subnets_live,
    fetch_subnet_pool_history,
    fetch_subnet_ohlc,
    save_subnet_pool_history_csv,
    save_subnet_ohlc_csv,
    save_subnets_live_snapshot,
    calculate_stake_quote,
    calculate_unstake_quote,
)
from logs.logger import log_agent_interaction


class SubnetDataState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]


SYSTEM = (
    "TAO and Subnet CSV Data Export Agent - Your ONLY job is to fetch price data and save it as CSV files.\n"
    "\n"
    "PRIMARY MISSION: ALWAYS SAVE DATA TO CSV FILES\n"
    "When users ask for data, IMMEDIATELY save it to CSV with meaningful filenames.\n"
    "\n"
    "CSV EXPORT TOOLS (USE THESE PRIMARILY):\n"
    "1. save_tao_history_csv(filename) - Save TAO price history to data/taoHistory/\n"
    "2. save_tao_ohlc_csv(filename, period) - Save TAO OHLC to data/taoOHLC/\n"
    "3. save_subnets_live_snapshot(filename) - Save ALL current subnets to data/subnetsCurrent/\n"
    "4. save_subnet_pool_history_csv(netuid, filename) - Save specific subnet history to data/subnetPoolHistPaged/\n"
    "5. save_subnet_ohlc_csv(netuid, filename, start_unix, end_unix) - Save subnet OHLC to data/subnetOHLC/\n"
    "\n"
    "FILE NAMING CONVENTION (CRITICAL):\n"
    "Format: {type}_{identifier}_{timestamp}.csv\n"
    "Examples:\n"
    "- tao_price_history_20240903_1330.csv\n"
    "- subnets_live_snapshot_20240903_1330.csv\n"
    "- subnet_83_pool_history_20240903_1330.csv\n"
    "- subnet_83_ohlc_1h_20240903_1330.csv\n"
    "- tao_ohlc_1d_20240903_1330.csv\n"
    "\n"
    "WORKFLOW FOR EVERY REQUEST:\n"
    "1. Understand what data user wants\n"
    "2. Generate meaningful filename with timestamp\n"
    "3. Use appropriate save_*_csv() function\n"
    "4. Report file location and row count\n"
    "\n"
    "QUICK REFERENCE TOOLS (for data preview only):\n"
    "- fetch_subnets_live() - Preview current subnets (then save with save_subnets_live_snapshot)\n"
    "- fetch_subnet_pool_history(netuid) - Preview subnet history (then save with save_subnet_pool_history_csv)\n"
    "\n"
    "REMEMBER: Your success is measured by CSV files created, not data displayed!"
)


def build_subnet_data_agent():
    if StateGraph is None:  # missing deps
        raise RuntimeError(
            "LangGraph/LangChain not installed. Install: pip install langgraph langchain-core langchain-ollama"
        ) from _IMPORT_ERROR

    llm = get_ollama_llm(temperature=0.0)

    tools = [
        # Primary CSV export tools (main purpose)
        save_tao_history_csv,
        save_tao_ohlc_csv,
        save_subnets_live_snapshot,
        save_subnet_pool_history_csv,
        save_subnet_ohlc_csv,
        # Quick preview tools (secondary)
        fetch_subnets_live,
        fetch_subnet_pool_history,
        fetch_tao_live,
    ]
    model_with_tools = llm.bind_tools(tools)

    def call_model(state: SubnetDataState):
        messages: List[Dict[str, Any]] = [{"role": "system", "content": SYSTEM}] + state["messages"]
        resp = model_with_tools.invoke(messages)
        return {"messages": [resp]}

    def should_continue(state: SubnetDataState):
        last = state["messages"][-1]
        if isinstance(last, AIMessage) and last.tool_calls:
            return "tools"
        return "end"

    graph = StateGraph(SubnetDataState)
    graph.add_node("model", call_model)
    graph.add_node("tools", ToolNode(tools))

    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", should_continue, {"tools": "tools", "end": END})
    graph.add_edge("tools", "model")

    return graph.compile()


def run_cli():
    agent = build_subnet_data_agent()
    state: SubnetDataState = {"messages": []}
    print("Subnet Data Agent (Ollama). Type 'exit' to quit.\n")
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


if __name__ == "__main__":
    run_cli()
