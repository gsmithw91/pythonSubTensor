"""
Data Loader Agent – interactive data discovery, loading, and dataset assembly.

Purpose: Help users find, preview, and combine CSV/JSON/MD files in `data/` for
downstream analysis and strategy work.

Core tools:
- list_available_data, list_data_folder_contents, load_file_data
- combine_subnet_histories, combine_tao_subnet_data, create_custom_dataset,
  combine_csv_files, find_subnet_ohlc_files
- Utilities: create_output_directory, convert_file_format
- File resolver: resolve_file_reference, list_files_by_type, suggest_files_for_query

Typical flow: list → select → create output dir → combine → confirm file paths.


Documentation: data_loader_agent.md
"""

from __future__ import annotations

import os
from typing import Annotated, List, Dict, Any, Optional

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
    logger = get_logger("data_loader_agent", extra={"agent":"data_loader"})
    data_loader_logger = logger
except Exception as e:  # pragma: no cover - optional dependency
    # Provide a helpful error at import time for the runner.
    _IMPORT_ERROR = e
    StateGraph = None  # type: ignore
    START = END = None  # type: ignore
    ToolNode = None  # type: ignore
    BaseMessage = AIMessage = ToolMessage = object  # type: ignore
    def add_messages(x):  # type: ignore
        return x


from tools.tools_dataloader import (
    list_available_data,
    list_data_folder_contents,
    load_file_data,
    combine_subnet_histories,
    combine_tao_subnet_data,
    create_custom_dataset,
    create_output_directory,
    convert_file_format,
    load_subnet_history,
    combine_csv_files,
    find_subnet_ohlc_files,
)
from tools.tools_file_resolver import (
    resolve_file_reference, list_files_by_type, suggest_files_for_query
)
from logs.logger import log_agent_interaction
from tools.tools_services_client import (
    ohlc_run_now_tool,
    ohlc_backfill_tool,
    ohlc_backfill_preset_tool,
    ohlc_list_presets_tool,
)


class DataLoaderState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]
    workflow_context: Dict[str, Any]  # Persistent workflow state for orchestrator
    active_workflow_id: Optional[str]  # Currently active workflow
    data_results: Dict[str, Any]  # Results from data operations for downstream agents
    execution_history: List[Dict[str, Any]]  # Audit trail for orchestrator


SYSTEM = get_system_template('data_loader_agent')

def build_data_loader_agent():
    if StateGraph is None:  # missing deps
        raise RuntimeError(
            "LangGraph/LangChain not installed. Install: pip install langgraph langchain-core langchain-ollama"
        ) from _IMPORT_ERROR

    llm = get_ollama_llm(agent_name='data_loader_agent', temperature=0.0)

    tools = [
        # Primary data discovery and loading tools
        list_available_data,
        list_data_folder_contents,
        load_file_data,
        # Data combination tools
        combine_subnet_histories,
        combine_tao_subnet_data,
        create_custom_dataset,
        combine_csv_files,
        find_subnet_ohlc_files,
        # Utility tools
        create_output_directory,
        convert_file_format,
        # Legacy validation tool
        load_subnet_history,
        # File resolver tools for user-friendly references
        resolve_file_reference,
        list_files_by_type,
        suggest_files_for_query,
        # Service control helpers (OHLC refresh/backfill)
        ohlc_run_now_tool,
        ohlc_backfill_tool,
        ohlc_backfill_preset_tool,
        ohlc_list_presets_tool,
    ]
    model_with_tools = llm.bind_tools(tools)

    def call_model(state: DataLoaderState):
        # Initialize state fields if missing (for orchestrator compatibility)
        if "workflow_context" not in state:
            state["workflow_context"] = {}
        if "data_results" not in state:
            state["data_results"] = {}
        if "execution_history" not in state:
            state["execution_history"] = []
        
        messages: List[Dict[str, Any]] = [{"role": "system", "content": SYSTEM}] + state["messages"]
        resp = model_with_tools.invoke(messages)
        
        # Enhanced logging with workflow context for orchestrator coordination
        if hasattr(resp, 'tool_calls') and resp.tool_calls:
            from datetime import datetime
            for tool_call in resp.tool_calls:
                if data_loader_logger:
                    data_loader_logger.info(f"Data Loader Agent calling tool: {tool_call['name']} with args: {tool_call['args']}")
                
                # Track execution history for orchestrator workflows
                state["execution_history"].append({
                    "timestamp": datetime.now().isoformat(),
                    "tool": tool_call['name'],
                    "args": tool_call['args'],
                    "workflow_id": state.get("active_workflow_id")
                })
        
        return {"messages": [resp]}

    def should_continue(state: DataLoaderState):
        last = state["messages"][-1]
        if isinstance(last, AIMessage) and last.tool_calls:
            return "tools"
        return "end"

    graph = StateGraph(DataLoaderState)
    graph.add_node("model", call_model)
    graph.add_node("tools", ToolNode(tools))

    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", should_continue, {"tools": "tools", "end": END})
    graph.add_edge("tools", "model")

    # Configure with higher recursion limit for complex workflows
    config = {"recursion_limit": 50}
    
    return graph.compile(), config


def run_cli():
    agent, config = build_data_loader_agent()
    state: DataLoaderState = {
        "messages": [],
        "workflow_context": {},
        "data_results": {},
        "execution_history": [],
        "active_workflow_id": None
    }
    print("🔄 Data Loader Agent (Ollama). Type 'exit' to quit.")
    print("Commands: 'list', 'combine [subnet_ids]', 'create [dataset_name]', or ask naturally\n")
    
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
                if data_loader_logger:
                    data_loader_logger.error(f"Data Loader Agent error (attempt {retry_count}/{max_retries}): {str(e)}")
                
                if retry_count >= max_retries:
                    print(f"❌ Data Loader Agent encountered an error after {max_retries} attempts: {str(e)}")
                    print("Please try rephrasing your request or check the logs for details.\n")
                    break
                else:
                    print(f"⚠️ Retrying request (attempt {retry_count + 1}/{max_retries})...")
                    import time
                    time.sleep(1)  # Brief delay before retry


if __name__ == "__main__":
    run_cli()
