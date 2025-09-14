"""
Orchestrator Agent – coordinates specialized agents and multi-step workflows.

Purpose: Route user intents to the right agent, track workflow state, and format
results for the frontend.

Core tools (from tools.tools_orchestrator):
- list_available_agents, get_agent_capabilities, list_workflow_templates
- execute_agent_command
- create_workflow_state_enhanced, execute_workflow_step_enhanced,
  get_workflow_status_enhanced, get_workflow_progress_stream,
  format_output_for_frontend

Quick examples:
- "agents" → list available agents and capabilities
- Execute stake: execute_agent_command(agent_name='stake_agent', command='stake', parameters={...})


Documentation: orchestrator_agent.md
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


try:
    from langgraph.graph import StateGraph, START, END
    from langgraph.graph.message import add_messages
    from langgraph.prebuilt import ToolNode
    from langchain_core.messages import BaseMessage, AIMessage, ToolMessage
    from config.logging_config import get_logger
    logger = get_logger("orchestrator_agent", extra={"agent": "orchestrator"})
    orchestrator_logger = logger
except Exception as e:  # pragma: no cover - optional dependency
    # Provide a helpful error at import time for the runner.
    _IMPORT_ERROR = e
    StateGraph = None  # type: ignore
    START = END = None  # type: ignore
    ToolNode = None  # type: ignore
    BaseMessage = AIMessage = ToolMessage = object  # type: ignore
    def add_messages(x):  # type: ignore
        return x
    logger = orchestrator_logger = None


from tools.tools_orchestrator import (
    list_available_agents,
    get_agent_capabilities,
    list_workflow_templates,
    execute_agent_command,
    create_workflow_state,
    load_workflow_state,
    update_workflow_state,
    execute_workflow_step,
    get_workflow_status,
    list_active_workflows,
    explore_directory,
    find_files_by_pattern,
    check_file_exists,
    # Enhanced tools for comprehensive workflow management
    create_workflow_state_enhanced,
    execute_workflow_step_enhanced,
    get_workflow_status_enhanced,
    format_output_for_frontend,
    get_workflow_progress_stream,
)
try:
    from tools.tools_subnet_registry_db import (
        get_subnet_registry as subnet_registry_list,
        get_subnet_name_map as subnet_name_map,
    )
except Exception:
    subnet_registry_list = None  # type: ignore
    subnet_name_map = None  # type: ignore
from logs.logger import log_agent_interaction
from datetime import datetime
import time


class OrchestratorState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]
    workflow_context: Dict[str, Any]  # Persistent workflow state
    active_workflow_id: Optional[str]  # Currently active workflow
    agent_results: Dict[str, Any]  # Results from individual agents
    execution_history: List[Dict[str, Any]]  # Audit trail


SYSTEM = (
    "🎯 MULTI-AGENT ORCHESTRATOR - Your AI Assistant for Bittensor Operations\n"
    "\n"
    "You coordinate specialized agents. Your job is to understand the request and DELEGATE to the correct agent — do not execute low-level logic yourself.\n"
    "\n"
    "🚨 CRITICAL EXECUTION RULES:\n"
    "1) Prefer delegation: call execute_agent_command() for actionable requests.\n"
    "2) Keep responses concise; include the agent’s actual result.\n"
    "3) For listings, call list_available_agents() and show results.\n"
    "4) Only mention tools if the user asks.\n"
    "\n"
    "DELEGATION PATTERNS:\n"
    "• Portfolio/staking operations → stake_agent\n"
    "• Data export/collection → subnet_data_agent\n"
    "• Natural-language OHLC requests → subnet_data_agent.handle_ohlc_request\n"
    "• File operations/data loading → data_loader_agent\n"
    "• Analysis/statistics → analysis_agent\n"
    "• Strategy generation → strategy_agent\n"
    "• Decision making → decision_agent\n"
    "• Database operations/SQL/tables → database_agent\n"
    "• Multi-step workflows → Use workflow templates\n"
    "\n"
    "DATA REFRESH (OHLC) SUGGESTION:\n"
    "• To refresh latest data before analysis, DELEGATE to data_loader_agent or strategy_agent to run:\n"
    "  - ohlc_backfill_preset_tool('last_24h_1h') or ohlc_backfill_tool(hours_from_end=2, res='1m', netuids=[...])\n"
    "• For an immediate cycle using current service settings: ohlc_run_now_tool() via subnet_data_agent/data_loader_agent/strategy_agent\n"
    "\n"
    "COMMON REQUESTS → WHAT TO DO:\n"
    "• 'agents' → list_available_agents()\n"
    "• 'stake <amount> TAO on subnet <id>' → execute_agent_command(agent_name='stake_agent', command='stake', parameters={'amount':'<amount>','netuid':<id>})\n"
    "• 'show my current wallet stakings' → execute_agent_command(agent_name='stake_agent', command='stake_list', parameters={})\n"
    "• 'portfolio status' → execute_agent_command(agent_name='stake_agent', command='portfolio', parameters={})\n"
    "• 'get subnet <id> data' → execute_agent_command(agent_name='subnet_data_agent', command='export_subnet', parameters={'netuid':<id>})\n"
    "• 'create <type> investment strategy' → execute_agent_command(agent_name='strategy_agent', command='generate_strategy', parameters={'strategy_type':'<type>'})\n"
)

def build_orchestrator_agent():
    if StateGraph is None:  # missing deps
        raise RuntimeError(
            "LangGraph/LangChain not installed. Install: pip install langgraph langchain-core langchain-ollama"
        ) from _IMPORT_ERROR

    llm = get_ollama_llm(agent_name='orchestrator_agent', temperature=0.0)

    tools = [
        # Keep core discovery minimal
        list_available_agents,
        get_agent_capabilities,
        list_workflow_templates,

        # Always delegate execution to agents
        execute_agent_command,

        # Use only enhanced workflow tools to reduce ambiguity
        create_workflow_state_enhanced,
        execute_workflow_step_enhanced,
        get_workflow_status_enhanced,
        get_workflow_progress_stream,
        format_output_for_frontend,
    ]
    # Keep the tool surface minimal; agents own their domain-specific tools
    model_with_tools = llm.bind_tools(tools)

    def call_model(state: OrchestratorState):
        # Initialize state fields if missing
        if "workflow_context" not in state:
            state["workflow_context"] = {}
        if "agent_results" not in state:
            state["agent_results"] = {}
        if "execution_history" not in state:
            state["execution_history"] = []
        
        # Ensure we have system message first, then user messages
        from langchain_core.messages import SystemMessage
        system_msg = SystemMessage(content=SYSTEM)
        messages = [system_msg] + state["messages"]
        resp = model_with_tools.invoke(messages)
        
        # Enhanced logging with workflow context and validation
        if hasattr(resp, 'tool_calls') and resp.tool_calls:
            for tool_call in resp.tool_calls:
                try:
                    # Handle mixed text/JSON responses by extracting JSON from tool_call
                    if isinstance(tool_call, str):
                        # Enhanced JSON extraction with multiple strategies
                        import re
                        
                        # Strategy 1: Look for complete JSON objects (more greedy matching)
                        json_patterns = [
                            r'\{[^{}]*"agent_name"[^{}]*\}',  # Match JSON with agent_name specifically
                            r'\{(?:[^{}]|{[^{}]*})*\}',       # Match nested JSON objects
                            r'\{.*?\}',                       # Simple JSON match
                            r'\{.*\}'                         # Greedy match (fallback)
                        ]
                        
                        parsed_json = None
                        for pattern in json_patterns:
                            json_matches = re.findall(pattern, tool_call, re.DOTALL)
                            for json_match in json_matches:
                                try:
                                    parsed_json = json.loads(json_match)
                                    if isinstance(parsed_json, dict) and 'agent_name' in parsed_json:
                                        tool_call = parsed_json
                                        break
                                except json.JSONDecodeError:
                                    continue
                            if parsed_json and isinstance(parsed_json, dict) and 'agent_name' in parsed_json:
                                break
                        
                        if parsed_json is None:
                            if orchestrator_logger:
                                orchestrator_logger.error(f"Failed to extract valid JSON from mixed response: {tool_call[:200]}...")
                            continue
                    
                    # Validate tool call structure
                    if not isinstance(tool_call, dict) or 'name' not in tool_call or 'args' not in tool_call:
                        if orchestrator_logger:
                            orchestrator_logger.error(f"Invalid tool call structure: {tool_call}")
                        continue
                    
                    # Validate tool call args are JSON serializable
                    import json
                    try:
                        json.dumps(tool_call['args'])
                    except (TypeError, ValueError) as e:
                        if orchestrator_logger:
                            orchestrator_logger.error(f"Tool call args not JSON serializable: {tool_call['args']}, error: {e}")
                        continue
                    
                    if orchestrator_logger:
                        orchestrator_logger.info(f"Orchestrator calling tool: {tool_call['name']} with args: {tool_call['args']}")
                    
                    # Track execution history
                    state["execution_history"].append({
                        "timestamp": datetime.now().isoformat(),
                        "tool": tool_call['name'],
                        "args": tool_call['args'],
                        "workflow_id": state.get("active_workflow_id")
                    })
                except Exception as e:
                    if orchestrator_logger:
                        orchestrator_logger.error(f"Error processing tool call: {e}, tool_call: {tool_call}")
                    continue
        
        return {"messages": [resp]}

    def should_continue(state: OrchestratorState):
        last = state["messages"][-1]
        if isinstance(last, AIMessage) and last.tool_calls:
            return "tools"
        return "end"

    graph = StateGraph(OrchestratorState)
    graph.add_node("model", call_model)
    graph.add_node("tools", ToolNode(tools))

    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", should_continue, {"tools": "tools", "end": END})
    graph.add_edge("tools", "model")

    # Configure with higher recursion limit to prevent infinite loops
    config = {"recursion_limit": 50}
    
    return graph.compile(), config


def run_cli():
    agent, config = build_orchestrator_agent()
    state: OrchestratorState = {
        "messages": [],
        "workflow_context": {},
        "agent_results": {},
        "execution_history": [],
        "active_workflow_id": None
    }
    print("🎯 Multi-Agent Orchestrator (Ollama). Type 'exit' to quit.")
    print("Commands: 'agents', 'workflows', 'status', or describe your multi-agent task\n")
    
    while True:
        try:
            user = input("You: ")
        except (EOFError, KeyboardInterrupt):
            print("\nBye")
            break
        if user.strip().lower() in {"exit", "quit"}:
            print("Bye")
            break
        
        # Enhanced error handling with retry logic
        max_retries = 3
        retry_count = 0
        
        while retry_count < max_retries:
            try:
                state["messages"] = state.get("messages", []) + [{"role": "user", "content": user}]
                state = agent.invoke(state, config)
                
                if state.get("messages"):
                    ai_response = state['messages'][-1].content
                    print(f"Orchestrator: {ai_response}\n")
                    
                    # Log the interaction with enhanced context
                    tool_calls = []
                    if hasattr(state['messages'][-1], 'tool_calls') and state['messages'][-1].tool_calls:
                        tool_calls = [{"name": tc.get("name"), "args": tc.get("args")} for tc in state['messages'][-1].tool_calls]
                    
                    log_agent_interaction(user, ai_response, tool_calls)
                    
                    # Update workflow context if active workflow
                    if state.get("active_workflow_id"):
                        state["workflow_context"]["last_interaction"] = {
                            "user_input": user,
                            "ai_response": ai_response,
                            "timestamp": datetime.now().isoformat(),
                            "tool_calls": tool_calls
                        }
                break  # Success, exit retry loop
                
            except Exception as e:
                retry_count += 1
                if orchestrator_logger:
                    orchestrator_logger.error(f"Orchestrator error (attempt {retry_count}/{max_retries}): {str(e)}")
                
                if retry_count >= max_retries:
                    print(f"❌ Orchestrator encountered an error after {max_retries} attempts: {str(e)}")
                    print("Please try rephrasing your request or check the logs for details.\n")
                    break
                else:
                    print(f"⚠️ Retrying request (attempt {retry_count + 1}/{max_retries})...")
                    time.sleep(1)  # Brief delay before retry


if __name__ == "__main__":
    run_cli()
