"""
Subnet Data Agent – TAO and subnet data collection focused on CSV exports.

Purpose: Fetch live/historical TAO and subnet metrics and save them as CSV in
standard `data/` folders for analysis and strategy generation.

Core tools:
- TAO: fetch_tao_live, fetch_tao_history, fetch_tao_ohlc, fetch_tao_ohlc_last_hours,
  save_tao_history_csv, save_tao_ohlc_csv
- Subnet: fetch_subnets_live, fetch_subnet_pool_history, fetch_subnet_ohlc,
  fetch_subnet_ohlc_last_hours, save_subnet_pool_history_csv,
  save_subnet_ohlc_csv, save_subnet_ohlc_last_hours_csv,
  save_multi_subnet_pool_history_csv, save_multi_subnet_ohlc_last_hours_csv,
  save_subnets_live_snapshot
- Rate limiting/metrics: get_api_rate_metrics, configure_api_rate_limits, probe_api_limits

Tip: Always produce CSV outputs with descriptive filenames and timestamps.


Documentation: subnet_data_agent.md
"""

from __future__ import annotations

import os
from typing import Annotated, List, Dict, Any

try:
    from typing_extensions import TypedDict
except Exception:  # py3.11 has typing.TypedDict, but keep compat
    from typing import TypedDict  # type: ignore


# Import centralized configuration
from config.config import get_ollama_llm
from tools.agent_template_loader import get_system_template


try:
    from langgraph.graph import StateGraph, START, END
    from langgraph.graph.message import add_messages
    from langgraph.prebuilt import ToolNode
    from langchain_core.messages import BaseMessage, AIMessage, ToolMessage
    from config.logging_config import get_logger
    logger = get_logger("subnet_data_agent", extra={"agent":"subnet_data"})
except Exception as e:  # pragma: no cover - optional dependency
    # Provide a helpful error at import time for the runner.
    _IMPORT_ERROR = e
    StateGraph = None  # type: ignore
    START = END = None  # type: ignore
    ToolNode = None  # type: ignore
    BaseMessage = AIMessage = ToolMessage = object  # type: ignore
    def add_messages(x):  # type: ignore
        return x


from tools.tools_tao import (
    fetch_tao_live,
    fetch_tao_history,
    fetch_tao_ohlc,
    fetch_tao_ohlc_last_hours,
    save_tao_history_csv,
    save_tao_ohlc_csv,
)
from tools.tools_subnet import (
    fetch_subnets_live,
    fetch_subnet_pool_history,
    fetch_subnet_ohlc,
    fetch_subnet_ohlc_last_hours,
    save_subnet_pool_history_csv,
    save_subnet_ohlc_csv,
    save_subnet_ohlc_last_hours_csv,
    save_multi_subnet_pool_history_csv,
    save_multi_subnet_ohlc_last_hours_csv,
    save_subnets_live_snapshot,
    calculate_stake_quote,
    calculate_unstake_quote,
    get_api_rate_metrics,
    configure_api_rate_limits,
    probe_api_limits,
)
from tools.tools_btcli import btcli_subnet_list
try:
    from tools.tools_subnet_registry_db import (
        get_subnet_registry as subnet_registry_list,
        get_subnet_name_map as subnet_name_map,
    )
except Exception:
    subnet_registry_list = None  # type: ignore
    subnet_name_map = None  # type: ignore
from tools.tools_services_client import (
    ohlc_run_now_tool,
    ohlc_backfill_tool,
    ohlc_backfill_preset_tool,
    ohlc_list_presets_tool,
)
from logs.logger import log_agent_interaction
from config.logging_config import get_logger as _get_logger
data_export_logger = _get_logger("data_export", extra={"service":"data_export"})
from datetime import datetime


class SubnetDataState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]


SYSTEM = get_system_template('subnet_data_agent')


def build_subnet_data_agent():
    if StateGraph is None:  # missing deps
        raise RuntimeError(
            "LangGraph/LangChain not installed. Install: pip install langgraph langchain-core langchain-ollama"
        ) from _IMPORT_ERROR

    llm = get_ollama_llm(agent_name='subnet_data_agent', temperature=0.0)

    tools = [
        # Primary CSV export tools (main purpose)
        save_tao_history_csv,
        save_tao_ohlc_csv,
        save_subnets_live_snapshot,
        save_subnet_pool_history_csv,
        save_subnet_ohlc_csv,
        save_subnet_ohlc_last_hours_csv,
        save_multi_subnet_pool_history_csv,
        save_multi_subnet_ohlc_last_hours_csv,
        # Quick preview tools (secondary)
        fetch_tao_ohlc,
        fetch_tao_ohlc_last_hours,
        fetch_subnets_live,
        fetch_subnet_pool_history,
        fetch_tao_live,
        fetch_subnet_ohlc,
        fetch_subnet_ohlc_last_hours,
        # API rate/metrics tools
        get_api_rate_metrics,
        configure_api_rate_limits,
        probe_api_limits,
        # Service control helpers
        ohlc_run_now_tool,
        ohlc_backfill_tool,
        ohlc_backfill_preset_tool,
        ohlc_list_presets_tool,
        # btcli + subnet registry helpers (optional)
        btcli_subnet_list,
    ]
    if subnet_registry_list is not None:
        tools.extend([subnet_registry_list])
    if subnet_name_map is not None:
        tools.extend([subnet_name_map])
    model_with_tools = llm.bind_tools(tools)

    def call_model(state: SubnetDataState):
        messages: List[Dict[str, Any]] = [{"role": "system", "content": SYSTEM}] + state["messages"]
        
        # Enhanced logging for subnet data agent operations
        data_export_logger.info("Subnet Data Agent processing request")
        
        resp = model_with_tools.invoke(messages)
        
        # Enhanced tool call logging with detailed context
        if hasattr(resp, 'tool_calls') and resp.tool_calls:
            for tool_call in resp.tool_calls:
                tool_name = tool_call['name']
                tool_args = tool_call['args']
                
                data_export_logger.info(f"Subnet Data Agent calling tool: {tool_name}")
                data_export_logger.debug(f"Tool args: {tool_args}")
                
                # Log specific subnet data operations
                if 'subnet' in tool_name.lower():
                    netuid = tool_args.get('netuid', 'unknown')
                    filename = tool_args.get('filename', 'unknown')
                    data_export_logger.info(f"Subnet operation: {tool_name} for netuid={netuid}, file={filename}")
                elif 'tao' in tool_name.lower():
                    filename = tool_args.get('filename', 'unknown')
                    period = tool_args.get('period', 'N/A')
                    data_export_logger.info(f"TAO operation: {tool_name}, file={filename}, period={period}")
        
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
    
    data_export_logger.info("Starting Subnet Data Agent CLI")
    print("Subnet Data Agent (Ollama). Type 'exit' to quit.\n")
    
    while True:
        try:
            user = input("You: ")
        except (EOFError, KeyboardInterrupt):
            print("\nBye")
            data_export_logger.info("Subnet Data Agent CLI terminated by user")
            break
        if user.strip().lower() in {"exit", "quit"}:
            print("Bye")
            data_export_logger.info("Subnet Data Agent CLI exited normally")
            break
        
        # Log user request
        data_export_logger.info(f"User request: {user}")
        
        try:
            state["messages"] = state.get("messages", []) + [{"role": "user", "content": user}]
            state = agent.invoke(state)
            
            if state.get("messages"):
                ai_response = state['messages'][-1].content
                print(f"Assistant: {ai_response}\n")
                
                # Enhanced interaction logging
                tool_calls = []
                if hasattr(state['messages'][-1], 'tool_calls') and state['messages'][-1].tool_calls:
                    tool_calls = [{"name": tc.get("name"), "args": tc.get("args")} for tc in state['messages'][-1].tool_calls]
                    data_export_logger.info(f"Executed {len(tool_calls)} tool calls")
                
                log_agent_interaction(user, ai_response, tool_calls)
                
        except Exception as e:
            error_msg = f"Subnet Data Agent error: {str(e)}"
            data_export_logger.error(error_msg)
            print(f"❌ Error: {error_msg}\n")


if __name__ == "__main__":
    run_cli()
