"""
Database Agent – SQLite + CSV operations with friendly DB references.

Purpose: Provide list/describe/query/export/import/backup capabilities across the
standard project databases with simple, safe tools bound for LLM use. Designed to
work both under the backend orchestrator and standalone CLI.

Documentation: agents/agents_instructions./database_agent.md
"""

from __future__ import annotations

from typing import Annotated, Dict, Any, List, Optional
import os

try:
    from typing_extensions import TypedDict
except Exception:  # py3.11 fallback
    from typing import TypedDict  # type: ignore

from config.config import get_ollama_llm
from tools.agent_template_loader import get_system_template
from config.logging_config import get_logger

db_logger = get_logger("database_agent", extra={"agent": "database"})

try:
    from langgraph.graph import StateGraph, START, END
    from langgraph.graph.message import add_messages
    from langgraph.prebuilt import ToolNode
    from langchain_core.messages import BaseMessage, AIMessage
    from langchain_core.tools import tool as _lc_tool
except Exception as e:  # pragma: no cover
    _IMPORT_ERROR = e
    StateGraph = None  # type: ignore
    START = END = None  # type: ignore
    ToolNode = None  # type: ignore
    BaseMessage = AIMessage = object  # type: ignore
    def add_messages(x):  # type: ignore
        return x
    def _lc_tool(func):  # type: ignore
        return func

# Core DB tools
from tools.tools_database import (
    list_database_tables,
    describe_database_schema,
    query_database,
    export_table_to_csv,
    insert_csv_to_database,
    merge_csv_files_to_database,
    create_database_index,
    analyze_table_data,
    backup_database,
)

# Config helpers
from tools.config_utils import load_cfg, get_str


class DatabaseState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]
    workflow_context: Dict[str, Any]
    database_results: Dict[str, Any]
    execution_history: List[Dict[str, Any]]
    active_workflow_id: Optional[str]


SYSTEM = get_system_template("database_agent") or (
    "You are a database assistant for SQLite and CSV operations.\n"
    "- Prefer calling the provided tools; do not invent functions.\n"
    "- Accept either 'db_path' or a friendly 'database_ref' (generic|market_data|api_rate).\n"
    "- If given 'database_ref', resolve to a real path via get_known_database_paths() first.\n"
    "- Defaults if not specified: generic → data/system.db, market_data → data/market_data.db, api_rate → data/api_rate_manager.db.\n"
    "- Keep answers concise; include tool results.\n"
)


@_lc_tool
def get_known_database_paths() -> Dict[str, Any]:
    """Return resolved database paths for common references.

    Reads from YAML config with env fallback:
      - generic: database.generic_db_path | GENERIC_DB_PATH | data/system.db
      - market_data: database.ohlc_db_path | OHLC_DB_PATH | data/market_data.db
      - api_rate: database.api_rate_db_path | API_RATE_DB_PATH | data/api_rate_manager.db
    """
    try:
        cfg = load_cfg()
        generic_db = get_str(cfg, "database.generic_db_path", env_name="GENERIC_DB_PATH", default="data/system.db")
        market_db = get_str(cfg, "database.ohlc_db_path", env_name="OHLC_DB_PATH", default="data/market_data.db")
        rate_db = get_str(cfg, "database.api_rate_db_path", env_name="API_RATE_DB_PATH", default="data/api_rate_manager.db")
        return {
            "success": True,
            "databases": {
                "generic": generic_db,
                "market_data": market_db,
                "api_rate": rate_db,
            }
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


def _print_tools_list() -> None:
    print("Assistant: Tool capabilities (database_agent)\n")
    print("- Discovery & Schema:")
    print("  • list_database_tables, describe_database_schema, analyze_table_data")
    print("- Query:")
    print("  • query_database")
    print("- CSV:")
    print("  • export_table_to_csv, insert_csv_to_database, merge_csv_files_to_database")
    print("- Maintenance:")
    print("  • create_database_index, backup_database")
    print("- Helpers:")
    print("  • get_known_database_paths")
    print("")


def _get_tools() -> List[Any]:
    return [
        # Discovery & schema
        list_database_tables,
        describe_database_schema,
        analyze_table_data,
        # Query
        query_database,
        # CSV IO
        export_table_to_csv,
        insert_csv_to_database,
        merge_csv_files_to_database,
        # Maintenance
        create_database_index,
        backup_database,
        # Helper
        get_known_database_paths,
    ]


def build_database_agent():
    """Construct the database agent and return (graph, config)."""
    if StateGraph is None:
        raise RuntimeError(
            "LangGraph/LangChain not installed. Install: pip install langgraph langchain-core langchain-ollama"
        ) from _IMPORT_ERROR

    llm = get_ollama_llm(agent_name="database_agent", temperature=0.0)
    tools = _get_tools()
    model_with_tools = llm.bind_tools(tools)

    def call_model(state: DatabaseState):
        # Provide system prompt + user messages
        from langchain_core.messages import SystemMessage
        messages = [SystemMessage(content=SYSTEM)] + state["messages"]
        db_logger.info("Database Agent processing request")
        resp = model_with_tools.invoke(messages)
        try:
            if hasattr(resp, "tool_calls") and resp.tool_calls:
                for tc in resp.tool_calls:
                    name = tc.get("name")
                    db_logger.info(f"Tool: {name}")
        except Exception:
            pass
        return {"messages": [resp]}

    def should_continue(state: DatabaseState):
        last = state["messages"][-1]
        if isinstance(last, AIMessage) and getattr(last, "tool_calls", None):
            return "tools"
        return "end"

    graph = StateGraph(DatabaseState)
    graph.add_node("model", call_model)
    graph.add_node("tools", ToolNode(tools))
    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", should_continue, {"tools": "tools", "end": END})
    graph.add_edge("tools", "model")

    config = {"recursion_limit": 50}
    return graph.compile(), config


def run_cli():  # pragma: no cover
    """Simple REPL for the database agent."""
    try:
        from config.loader import load_config
        cfg = load_config()
    except Exception:
        cfg = {}
    try:
        generic_db = (cfg.get("database") or {}).get("generic_db_path") or os.getenv("GENERIC_DB_PATH") or "data/system.db"
    except Exception:
        generic_db = os.getenv("GENERIC_DB_PATH") or "data/system.db"
    try:
        ohlc_db = (cfg.get("database") or {}).get("ohlc_db_path") or os.getenv("OHLC_DB_PATH") or "data/market_data.db"
    except Exception:
        ohlc_db = os.getenv("OHLC_DB_PATH") or "data/market_data.db"
    try:
        rate_db = (cfg.get("database") or {}).get("api_rate_db_path") or os.getenv("API_RATE_DB_PATH") or "data/api_rate_manager.db"
    except Exception:
        rate_db = os.getenv("API_RATE_DB_PATH") or "data/api_rate_manager.db"

    agent, config = build_database_agent()
    state: DatabaseState = {
        "messages": [],
        "workflow_context": {},
        "database_results": {},
        "execution_history": [],
        "active_workflow_id": None,
    }

    print("Database Agent (Ollama). Type 'exit' to quit.\n")
    print("Known database paths:")
    print(f"- generic: {generic_db}")
    print(f"- market_data: {ohlc_db}")
    print(f"- api_rate: {rate_db}")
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
        if user.strip().lower() in {"tools", "list tools"}:
            _print_tools_list()
            continue
        try:
            result = agent.invoke({"messages": state["messages"] + [{"role": "user", "content": user}]}, config)
            msg = result.get("messages", [])[-1]
            content = getattr(msg, "content", str(msg))
            print(f"Assistant: {content}\n")
            state["messages"] = result.get("messages", [])
        except Exception as e:
            print(f"Assistant: ❌ Error: {e}\n")

