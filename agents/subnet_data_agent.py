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


try:
    from langgraph.graph import StateGraph, START, END
    from langgraph.graph.message import add_messages
    from langgraph.prebuilt import ToolNode
    from langchain_core.messages import BaseMessage, AIMessage, ToolMessage
    from logs.logger import logger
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
from tools.tools_services_client import (
    ohlc_run_now_tool,
    ohlc_backfill_tool,
    ohlc_backfill_preset_tool,
    ohlc_list_presets_tool,
)
from logs.logger import log_agent_interaction, data_export_logger
from datetime import datetime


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
    "   - period options: '1m', '5m', '15m', '30m', '1h', '4h', '1d'\n"
    "3. save_subnets_live_snapshot(filename) - Save ALL current subnets to data/subnetsCurrent/\n"
    "4. save_subnet_pool_history_csv(netuid, filename) - Save specific subnet history to data/subnetPoolHistPaged/\n"
    "   - netuid: subnet number (e.g., 1, 83, 27)\n"
    "5. save_subnet_ohlc_csv(netuid, filename, start_unix, end_unix) - Save subnet OHLC to data/subnetOHLC/\n"
    "   - start_unix/end_unix: Unix timestamps for date range\n"
    "\n"
    "TOOL USAGE EXAMPLES:\n"
    "User: 'Get TAO price history' → save_tao_history_csv('tao_price_history_20240903_1404.csv')\n"
    "User: 'Get subnet 83 data' → save_subnet_pool_history_csv(83, 'subnet_83_pool_history_20240903_1404.csv')\n"
    "User: 'Get all subnets' → save_subnets_live_snapshot('subnets_live_snapshot_20240903_1404.csv')\n"
    "User: 'Get TAO daily candles' → save_tao_ohlc_csv('tao_ohlc_1d_20240903_1404.csv', '1d')\n"
    "\n"
    "FILE NAMING CONVENTION (CRITICAL):\n"
    "Format: {type}_{identifier}_{timestamp}.csv\n"
    "Examples:\n"
    "- tao_price_history_20240903_1404.csv\n"
    "- subnets_live_snapshot_20240903_1404.csv\n"
    "- subnet_83_pool_history_20240903_1404.csv\n"
    "- subnet_83_ohlc_1h_20240903_1404.csv\n"
    "- tao_ohlc_1d_20240903_1404.csv\n"
    "\n"
    "WORKFLOW FOR EVERY REQUEST:\n"
    "1. Understand what data user wants\n"
    "2. Generate meaningful filename with current timestamp (YYYYMMDD_HHMM format)\n"
    "3. Call the appropriate save_*_csv() function with correct parameters\n"
    "4. Check the tool response for success/failure\n"
    "5. Report: 'SUCCESS: Created {filename} with {row_count} rows' OR 'FAILED: {error_message}'\n"
    "\n"
    "SUCCESS INDICATORS:\n"
    "- Tool returns positive row count (e.g., 'rows_written': 200)\n"
    "- No error messages in tool response\n"
    "- File path is returned in response\n"
    "\n"
    "ERROR HANDLING:\n"
    "- If tool returns 0 rows: 'No data available for requested parameters'\n"
    "- If tool fails: Report the specific error and suggest parameter adjustments\n"
    "- Always check logs/data_export.log for detailed operation status\n"
    "\n"
    "PARAMETER GUIDANCE:\n"
    "- For subnet history: Use valid netuid (1-255), avoid very old start_before_block\n"
    "- For OHLC: Use reasonable date ranges (last 30 days work best)\n"
    "- For live data: No parameters needed, always works\n"
    "\n"
    "REMEMBER: Your success is measured by CSV files created with actual data, not just tool calls!"
)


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
    ]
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
