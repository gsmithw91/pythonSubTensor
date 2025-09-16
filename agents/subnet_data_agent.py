"""
Subnet Data Agent – live and historical subnet data collection with registry DB support.

Purpose: Provide TAO/subnet data fetching, CSV exports, OHLC utilities, API rate/metrics
controls, and persistence of subnet registry metadata. Designed to be deterministic with
name‑aware tools and YAML/env‑first configuration.

Documentation: agents/agents_instructions./subnet_data_agent.md
"""

from __future__ import annotations

from typing import Annotated, List, Dict, Any
import os 
try:
    from typing_extensions import TypedDict
except Exception:  # py3.11 fallback
    from typing import TypedDict  # type: ignore

from config.config import get_ollama_llm
from tools.agent_template_loader import get_system_template
from config.logging_config import get_logger
subnet_logger = get_logger("subnet_data_agent", extra={"agent":"subnet_data"})

try:
    from langgraph.graph import StateGraph, START, END
    from langgraph.graph.message import add_messages
    from langgraph.prebuilt import ToolNode
    from langchain_core.messages import BaseMessage, AIMessage
except Exception as e:  # pragma: no cover
    _IMPORT_ERROR = e
    StateGraph = None  # type: ignore
    START = END = None  # type: ignore
    ToolNode = None  # type: ignore
    BaseMessage = AIMessage = object  # type: ignore
    def add_messages(x):  # type: ignore
        return x

# Primary subnet tools
from tools.tools_subnet import (
    # live & history
    fetch_subnets_live,
    fetch_subnet_pool_history,
    save_subnet_pool_history_csv,
    # OHLC
    fetch_subnet_ohlc,
    fetch_subnet_ohlc_last_hours,
    save_subnet_ohlc_csv,
    save_subnet_ohlc_last_hours_csv,
    save_multi_subnet_pool_history_csv,
    save_multi_subnet_ohlc_last_hours_csv,
    # Enhanced Multi-Subnet OHLC Backfill
    fetch_multi_subnet_ohlc_backfill_tool,
    fetch_subnet_ohlc_time_range_tool,
    # snapshots & quotes
    save_subnets_live_snapshot,
    calculate_stake_quote,
    calculate_unstake_quote,
    # API rate & metrics
    get_api_rate_metrics,
    configure_api_rate_limits,
    probe_api_limits,
    # Direct DB upserts (no CSV)
    upsert_subnet_ohlc_last_hours_to_db,
    upsert_multi_subnet_ohlc_last_hours_to_db,
    upsert_subnet_ohlc_window_to_db,
    upsert_subnet_ohlc_window_to_db_async,
    upsert_multi_subnet_ohlc_window_to_db_async,
    upsert_subnet_ohlc_natural_time_to_db,
    upsert_multi_subnet_ohlc_natural_time_to_db_async,
    handle_ohlc_request,
)

# Registry DB integration
from tools.tools_subnet_registry_db import (
    upsert_subnet_rows,
    get_subnet_registry,
    get_subnet_by_netuid,
    get_subnet_name_map,
    refresh_subnet_registry_from_live,
)

from logs.logger import log_agent_interaction
from tools.tools_tao import (
    fetch_tao_live,
    fetch_tao_history,
    fetch_tao_ohlc,
    fetch_tao_ohlc_last_hours,
    save_tao_history_csv,
    save_tao_ohlc_csv,
)
from tools.tools_ohlc_db import ohlc_import_csvs
from tools.tools_timeparse import parse_time_window


class SubnetState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]


SYSTEM = get_system_template('subnet_data_agent')


def _print_tools_list():
    print("Assistant: Tool capabilities (subnet_data_agent)\n")
    print("- Live & History:")
    print("  • fetch_subnets_live, fetch_subnet_pool_history")
    print("- OHLC:")
    print("  • fetch_subnet_ohlc, fetch_subnet_ohlc_last_hours")
    print("  • save_subnet_ohlc_csv, save_subnet_ohlc_last_hours_csv")
    print("  • save_multi_subnet_pool_history_csv, save_multi_subnet_ohlc_last_hours_csv")
    print("- Enhanced Multi-Subnet OHLC Backfill:")
    print("  • fetch_multi_subnet_ohlc_backfill_tool - Multi-subnet backfill with custom time ranges")
    print("  • fetch_subnet_ohlc_time_range_tool - Precise time range OHLC data")
    print("- Snapshots & Quotes:")
    print("  • save_subnets_live_snapshot, calculate_stake_quote, calculate_unstake_quote")
    print("- API Rate & Metrics:")
    print("  • get_api_rate_metrics, configure_api_rate_limits, probe_api_limits")
    print("- Registry DB:")
    print("  • upsert_subnet_rows, get_subnet_registry, get_subnet_by_netuid, get_subnet_name_map, refresh_subnet_registry_from_live")
    print("- TAO Tools:")
    print("  • fetch_tao_live, fetch_tao_history, fetch_tao_ohlc, fetch_tao_ohlc_last_hours, save_tao_history_csv, save_tao_ohlc_csv")
    print("- Natural-time DB upserts & handler:")
    print("  • upsert_subnet_ohlc_natural_time_to_db, upsert_multi_subnet_ohlc_natural_time_to_db_async, handle_ohlc_request")
    print("- Helper:")
    print("  • parse_time_window")
    print("")

def build_subnet_data_agent():
    """Construct the subnet data agent with bound tools.

    Tools are name‑aware and safe for LLM use; avoid placeholders and prefer
    configuration defaults handled inside tools.
    """
    if StateGraph is None:
        raise RuntimeError(
            "LangGraph/LangChain not installed. Install: pip install langgraph langchain-core langchain-ollama"
        ) from _IMPORT_ERROR

    llm = get_ollama_llm(agent_name='subnet_data_agent', temperature=0.0)

    tools = [
        # CSV exports and snapshots
        save_subnet_pool_history_csv,
        save_subnet_ohlc_csv,
        save_subnet_ohlc_last_hours_csv,
        save_multi_subnet_pool_history_csv,
        save_multi_subnet_ohlc_last_hours_csv,
        save_subnets_live_snapshot,
        # Data previews
        fetch_subnets_live,
        fetch_subnet_pool_history,
        fetch_subnet_ohlc,
        fetch_subnet_ohlc_last_hours,
        # Quotes
        calculate_stake_quote,
        calculate_unstake_quote,
        # API rate/metrics
        get_api_rate_metrics,
        configure_api_rate_limits,
        probe_api_limits,
        # Registry DB
        upsert_subnet_rows,
        get_subnet_registry,
        get_subnet_by_netuid,
        get_subnet_name_map,
        refresh_subnet_registry_from_live,
        # TAO tools (backed by taoTools.py)
        fetch_tao_live,
        fetch_tao_history,
        fetch_tao_ohlc,
        fetch_tao_ohlc_last_hours,
        save_tao_history_csv,
        save_tao_ohlc_csv,
        # Natural time helpers for DB-first upserts
        upsert_subnet_ohlc_natural_time_to_db,
        upsert_multi_subnet_ohlc_natural_time_to_db_async,
        handle_ohlc_request,
        # Enhanced Multi-Subnet OHLC Backfill Tools
        fetch_multi_subnet_ohlc_backfill_tool,
        fetch_subnet_ohlc_time_range_tool,
        # Expose parser so the LLM can compose windows explicitly when needed
        parse_time_window,
    ]

    model_with_tools = llm.bind_tools(tools)

    def call_model(state: SubnetState):
        # Keep the agent thin: provide the system prompt and delegate to tools
        messages: List[Dict[str, Any]] = (
            [{"role": "system", "content": SYSTEM}] + state["messages"]
        )
        subnet_logger.info("Subnet Data Agent processing request")
        resp = model_with_tools.invoke(messages)
        # Optional debug of tool calls
        try:
            if hasattr(resp, 'tool_calls') and resp.tool_calls:
                for tc in resp.tool_calls:
                    tname = tc.get('name')
                    targs = tc.get('args')
                    subnet_logger.info(f"Tool: {tname}")
                    subnet_logger.debug(f"Args: {targs}")
        except Exception:
            pass
        return {"messages": [resp]}

    def should_continue(state: SubnetState):
        last = state["messages"][-1]
        if isinstance(last, AIMessage) and last.tool_calls:
            return "tools"
        return "end"

    graph = StateGraph(SubnetState)
    graph.add_node("model", call_model)
    graph.add_node("tools", ToolNode(tools))
    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", should_continue, {"tools": "tools", "end": END})
    graph.add_edge("tools", "model")
    return graph.compile()


def run_cli():
    """Simple REPL for manual testing of the subnet data agent."""
    # Load configuration and surface key values for visibility
    try:
        from config.loader import load_config
        cfg = load_config()
    except Exception:
        cfg = {}
    # Resolve and export Generic DB path so registry tools use correct DB
    try:
        generic_db = (cfg.get('database') or {}).get('generic_db_path') or os.getenv('GENERIC_DB_PATH') or 'data/system.db'
        os.environ['GENERIC_DB_PATH'] = generic_db
    except Exception:
        generic_db = os.getenv('GENERIC_DB_PATH') or 'data/system.db'

    # Build agent after env is prepared
    agent = build_subnet_data_agent()
    state: SubnetState = {"messages": []}
    # Print loaded configuration summary
    app_env = os.getenv('APP_ENV', 'development')
    ohlc_db = (cfg.get('database') or {}).get('ohlc_db_path') if isinstance(cfg.get('database'), dict) else None
    data_root = (cfg.get('data') or {}).get('host_dir') if isinstance(cfg.get('data'), dict) else None
    print("Subnet Data Agent (Ollama). Type 'exit' to quit.\n")
    print("Loaded configuration:")
    print(f"- APP_ENV: {app_env}")
    print(f"- database.generic_db_path: {generic_db}")
    if ohlc_db:
        print(f"- database.ohlc_db_path: {ohlc_db}")
    if data_root:
        print(f"- data.host_dir: {data_root}")
    print("")
    while True:
        try:
            user = input("You: ")
        except (EOFError, KeyboardInterrupt):
            print("\nBye")
            break
        if user.strip().lower() in {"exit", "quit"}:
            print("Bye")
            break
        # Utilities: list tools, show config, adjust log level
        try:
            txt = user.strip().lower()
            if txt in {"tools", "list tools", "list capabilities"}:
                _print_tools_list()
                continue
            if txt in {"config", "show config", "print config"}:
                print("Assistant: Current configuration")
                print(f"APP_ENV={app_env}")
                print(f"GENERIC_DB_PATH={os.getenv('GENERIC_DB_PATH')}")
                if ohlc_db:
                    print(f"OHLC_DB_PATH={ohlc_db}")
                if data_root:
                    print(f"DATA_HOST_DIR={data_root}")
                print("")
                continue
            if txt in {"log debug", "set log debug"}:
                try:
                    subnet_logger.setLevel("DEBUG")
                    print("Assistant: Log level set to DEBUG\n")
                except Exception:
                    print("Assistant: Failed to set log level\n")
                continue
            if txt in {"log info", "set log info"}:
                try:
                    subnet_logger.setLevel("INFO")
                    print("Assistant: Log level set to INFO\n")
                except Exception:
                    print("Assistant: Failed to set log level\n")
                continue
        except Exception:
            pass
        # Config introspection
        try:
            if user.strip().lower() in {"config", "show config", "print config"}:
                print("Assistant: Current configuration")
                print(f"APP_ENV={app_env}")
                print(f"GENERIC_DB_PATH={os.getenv('GENERIC_DB_PATH')}")
                if ohlc_db:
                    print(f"OHLC_DB_PATH={ohlc_db}")
                if data_root:
                    print(f"DATA_HOST_DIR={data_root}")
                print("")
                continue
        except Exception:
            pass
        # No deterministic intercepts: delegate to the model + tools
        try:
            result = agent.invoke({"messages": state["messages"] + [{"role": "user", "content": user}]})
            msg = result.get("messages", [])[-1]
            content = getattr(msg, 'content', str(msg))
            print(f"Assistant: {content}\n")
            log_agent_interaction(user, content, [])
            state["messages"] = result.get("messages", [])
        except Exception as e:
            print(f"Assistant: ❌ Error: {e}\n")
            log_agent_interaction(user, f"Error: {e}", [])
