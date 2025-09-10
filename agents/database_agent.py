"""
Database Agent – unified CSV↔SQLite operations, schema, and analysis.

Purpose: Import/export CSV, manage schemas and indexes, run queries, and persist
analysis/portfolio data for other agents.

Core tools:
- Schema/Maintenance: create_database_table, describe_database_schema,
  list_database_tables, create_database_index, create_view, drop_table_or_view,
  backup_database, optimize_database
- Data I/O & Queries: insert_csv_to_database, merge_csv_files_to_database,
  export_table_to_csv, query_database, execute_custom_query,
  analyze_table_data, get_table_statistics
- Resolver: resolve_database_reference, list_available_databases,
  resolve_file_reference, list_files_by_type, get_database_suggestions

Tip: Resolve friendly database/file references before executing operations.


Documentation: database_agent.md
"""

from __future__ import annotations

import os
from typing import Annotated, List, Dict, Any, Optional

try:
    from typing_extensions import TypedDict
except Exception:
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
    db_agent_logger = get_logger("database_agent", extra={"agent":"database"})
    logger = setup_logger('database_agent')
except Exception as e:
    _IMPORT_ERROR = e
    StateGraph = None  # type: ignore
    START = END = None  # type: ignore
    ToolNode = None  # type: ignore
    BaseMessage = AIMessage = ToolMessage = object  # type: ignore
    def add_messages(x):  # type: ignore
        return x
    logger = None

from tools.tools_database import (
    create_database_table,
    insert_csv_to_database,
    export_table_to_csv,
    query_database,
    describe_database_schema,
    list_database_tables,
    create_database_index,
    backup_database,
    analyze_table_data,
    merge_csv_files_to_database,
    get_table_statistics,
    execute_custom_query,
    optimize_database,
    create_view,
    drop_table_or_view
)
from tools.tools_file_resolver import (
    resolve_database_reference,
    list_available_databases,
    resolve_file_reference,
    list_files_by_type,
    get_database_suggestions
)
from logs.logger import log_agent_interaction


class DatabaseState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]
    workflow_context: Dict[str, Any]
    active_workflow_id: Optional[str]
    database_results: Dict[str, Any]
    execution_history: List[Dict[str, Any]]


SYSTEM = get_system_template('database_agent')

def build_database_agent():
    if StateGraph is None:  # missing deps
        raise RuntimeError(
            "LangGraph/LangChain not installed. Install: pip install langgraph langchain-core langchain-ollama"
        ) from _IMPORT_ERROR

    llm = get_ollama_llm(agent_name='database_agent', temperature=0.0)

    tools = [
        # User-friendly file and database resolution
        resolve_database_reference,
        list_available_databases,
        resolve_file_reference,
        list_files_by_type,
        get_database_suggestions,
        # Schema management
        create_database_table,
        describe_database_schema,
        list_database_tables,
        create_database_index,
        create_view,
        drop_table_or_view,
        # Data import/export
        insert_csv_to_database,
        export_table_to_csv,
        merge_csv_files_to_database,
        # Querying and analysis
        query_database,
        execute_custom_query,
        analyze_table_data,
        get_table_statistics,
        # Maintenance
        backup_database,
        optimize_database
    ]
    model_with_tools = llm.bind_tools(tools)

    def call_model(state: DatabaseState):
        # Initialize state fields if missing (for orchestrator compatibility)
        if "workflow_context" not in state:
            state["workflow_context"] = {}
        if "database_results" not in state:
            state["database_results"] = {}
        if "execution_history" not in state:
            state["execution_history"] = []
        
        messages: List[Dict[str, Any]] = [{"role": "system", "content": SYSTEM}] + state["messages"]
        resp = model_with_tools.invoke(messages)
        
        # Enhanced logging with workflow context for orchestrator coordination
        if hasattr(resp, 'tool_calls') and resp.tool_calls:
            from datetime import datetime
            for tool_call in resp.tool_calls:
                if logger:
                    logger.info(f"Database Agent calling tool: {tool_call['name']} with args: {tool_call['args']}")
                
                # Track execution history for orchestrator workflows
                state["execution_history"].append({
                    "timestamp": datetime.now().isoformat(),
                    "tool": tool_call['name'],
                    "args": tool_call['args'],
                    "workflow_id": state.get("active_workflow_id")
                })
        
        return {"messages": [resp]}

    def should_continue(state: DatabaseState):
        last = state["messages"][-1]
        if isinstance(last, AIMessage) and last.tool_calls:
            return "tools"
        return "end"

    graph = StateGraph(DatabaseState)
    graph.add_node("model", call_model)
    graph.add_node("tools", ToolNode(tools))

    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", should_continue, {"tools": "tools", "end": END})
    graph.add_edge("tools", "model")

    # Configure with higher recursion limit for complex workflows
    config = {"recursion_limit": 50}
    
    return graph.compile(), config


def run_cli():
    agent, config = build_database_agent()
    state: DatabaseState = {
        "messages": [],
        "workflow_context": {},
        "database_results": {},
        "execution_history": [],
        "active_workflow_id": None
    }
    print("🗄️ Database Agent (Ollama). Type 'exit' to quit.")
    print("Commands: 'show databases', 'import csv', 'query table', 'export data', or ask naturally\n")
    
    while True:
        try:
            user = input("You: ")
        except (EOFError, KeyboardInterrupt):
            print("\nBye")
            break
        if user.strip().lower() in {"exit", "quit"}:
            print("Bye")
            break
        
        # Enhanced error handling with retry logic for orchestrator compatibility
        max_retries = 3
        retry_count = 0
        
        while retry_count < max_retries:
            try:
                state["messages"] = state.get("messages", []) + [{"role": "user", "content": user}]
                state = agent.invoke(state, config)
                
                if state.get("messages"):
                    ai_response = state['messages'][-1].content
                    print(f"Assistant: {ai_response}\n")
                    
                    # Enhanced logging with workflow context
                    tool_calls = []
                    if hasattr(state['messages'][-1], 'tool_calls') and state['messages'][-1].tool_calls:
                        tool_calls = [{"name": tc.get("name"), "args": tc.get("args")} for tc in state['messages'][-1].tool_calls]
                    
                    log_agent_interaction(user, ai_response, tool_calls)
                    
                    # Update workflow context if active workflow
                    if state.get("active_workflow_id"):
                        from datetime import datetime
                        state["workflow_context"]["last_interaction"] = {
                            "user_input": user,
                            "ai_response": ai_response,
                            "timestamp": datetime.now().isoformat(),
                            "tool_calls": tool_calls
                        }
                break  # Success, exit retry loop
                
            except Exception as e:
                retry_count += 1
                if logger:
                    logger.error(f"Database Agent error (attempt {retry_count}/{max_retries}): {str(e)}")
                
                if retry_count >= max_retries:
                    print(f"❌ Database Agent encountered an error after {max_retries} attempts: {str(e)}")
                    print("Please try rephrasing your request or check the logs for details.\n")
                    break
                else:
                    print(f"⚠️ Retrying request (attempt {retry_count + 1}/{max_retries})...")
                    import time
                    time.sleep(1)  # Brief delay before retry


if __name__ == "__main__":
    run_cli()
