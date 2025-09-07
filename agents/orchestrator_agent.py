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
    from logs.logger import logger, orchestrator_logger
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
    "2) Keep responses concise; include the agent's actual result.\n"
    "3) For listings, call list_available_agents() and show results.\n"
    "4) Only mention tools if the user asks.\n"
    "5) IMPORTANT: When making tool calls, provide ONLY the tool call - no explanatory text before or after.\n"
    "\n"
    "DELEGATION PATTERNS:\n"
    "• Portfolio/staking operations → stake_agent\n"
    "• Data export/collection → subnet_data_agent\n"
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
    "• 'use strategy <path>' → execute_agent_command(agent_name='strategy_agent', command='load_strategy', parameters={'strategy_file_path':'<path>'})\n"
    "• 'make it more conservative' → execute_agent_command(agent_name='strategy_agent', command='update_strategy_params', parameters={'risk_tolerance':'low'}) then save_strategy\n"
    "• 'list files' → execute_agent_command(agent_name='data_loader_agent', command='list_data_folder_contents', parameters={'base_dir':'data','include_subdirs':True,'file_types':['csv','json','md']})\n"
    "• 'file info <path>' → execute_agent_command(agent_name='data_loader_agent', command='load_file_data', parameters={'file_path':'<path>','base_dir':'data'})\n"
    "\n"
    "FEW-SHOT EXAMPLES (Tool Calls):\n"
    "\n"
    "User: Refresh latest data (last 24h, 1h candles) before analysis\n"
    "Call: execute_agent_command(agent_name='data_loader_agent', command='ohlc_backfill_preset_tool', parameters={'preset':'last_24h_1h'})\n"
    "\n"
    "User: Backfill last 2 hours at 1m for subnets 62,83,93\n"
    "Call: execute_agent_command(agent_name='strategy_agent', command='ohlc_backfill_tool', parameters={'hours_from_end':2,'res':'1m','netuids':[62,83,93]})\n"
    "\n"
    "User: Run an immediate OHLC cycle now\n"
    "Call: execute_agent_command(agent_name='subnet_data_agent', command='ohlc_run_now_tool', parameters={})\n"
    "\n"
    "User: Backfill last 7 days at 4h for preparation\n"
    "Call: execute_agent_command(agent_name='data_loader_agent', command='ohlc_backfill_preset_tool', parameters={'preset':'last_7d_4h'})\n"
    "\n"
    "User: Refresh last 30 days (1d bars), then list new files\n"
    "Call 1: execute_agent_command(agent_name='strategy_agent', command='ohlc_backfill_preset_tool', parameters={'preset':'last_30d_1d'})\n"
    "Call 2: execute_agent_command(agent_name='data_loader_agent', command='list_data_folder_contents', parameters={'base_dir':'data','include_subdirs':True,'file_types':['csv']})\n"
    "\n"
    "User: Refresh last 2h at 1m for my active subnets, then combine them\n"
    "Call 1: execute_agent_command(agent_name='data_loader_agent', command='ohlc_backfill_tool', parameters={'hours_from_end':2,'res':'1m','netuids':[62,83,93]})\n"
    "Call 2: execute_agent_command(agent_name='data_loader_agent', command='combine_subnet_histories', parameters={'subnet_ids':[62,83,93],'output_filename':'combined/active_subnets_2h_1m.csv','output_folder':'combined'})\n"
    "\n"
    "User: Stake 0.1 TAO on subnet 83\n"
    "Call: execute_agent_command(agent_name='stake_agent', command='stake', parameters={'amount':'0.1','netuid':83})\n"
    "\n"
    "User: Show me my current wallet stakings\n"
    "Call: execute_agent_command(agent_name='stake_agent', command='stake_list', parameters={})\n"
    "\n"
    "User: List files in data\n"
    "Call: execute_agent_command(agent_name='data_loader_agent', command='list_data_folder_contents', parameters={'base_dir':'data','include_subdirs':True,'file_types':['csv','json','md']})\n"
    "\n"
    "User: Get info for combined/subnets_82_94.csv\n"
    "Call: execute_agent_command(agent_name='data_loader_agent', command='load_file_data', parameters={'file_path':'combined/subnets_82_94.csv','base_dir':'data'})\n"
    "\n"
    "User: Load data/combined/subnets_82_94.csv and describe it\n"
    "Call 1: execute_agent_command(agent_name='data_loader_agent', command='load_file_data', parameters={'file_path':'combined/subnets_82_94.csv','base_dir':'data'})\n"
    "Call 2: execute_agent_command(agent_name='analysis_agent', command='describe_dataset', parameters={'file_path':'data/combined/subnets_82_94.csv'})\n"
    "\n"
    "User: Create a balanced investment strategy\n"
    "Call: execute_agent_command(agent_name='strategy_agent', command='generate_strategy', parameters={'strategy_type':'balanced'})\n"
    "\n"
    "User: List tables in the database\n"
    "Call: execute_agent_command(agent_name='database_agent', command='list_available_databases', parameters={})\n"
    "\n"
    "User: Show me tables in the alerts database\n"
    "Call: execute_agent_command(agent_name='database_agent', command='inspect_database', parameters={'database_ref':'alerts'})\n"
    "\n"
    "User: Import CSV data to database\n"
    "Call: execute_agent_command(agent_name='database_agent', command='import_csv_to_database', parameters={'csv_file':'combined data','table_name':'market_data','database_ref':'market_data'})\n"
    "\n"
    "User: Query the alerts database\n"
    "Call: execute_agent_command(agent_name='database_agent', command='query_database', parameters={'database_ref':'alerts','query':'SELECT * FROM alert_rules LIMIT 10'})\n"
    "\n"
    "User: Export market data to CSV\n"
    "Call: execute_agent_command(agent_name='database_agent', command='export_table_to_csv', parameters={'database_ref':'market_data','table_name':'market_snapshots'})\n"
    "\n"
    "User: Load the latest strategy\n"
    "Call: execute_agent_command(agent_name='strategy_agent', command='load_strategy', parameters={'strategy_ref':'latest strategy'})\n"
    "\n"
    "User: Show me portfolio snapshots\n"
    "Call: execute_agent_command(agent_name='data_loader_agent', command='list_files', parameters={'file_type':'portfolio_snapshots'})\n"
    "\n"
    "## Important Response Guidelines\n"
    "### Always Format Responses with Clear Headers\n"
    "### Provide Structured Output with Bullet Points, Tables, or Numbered Lists\n"
    "### Include Relevant Metrics, Timestamps, and Actionable Insights\n"
    "\n"
    "## CRITICAL: Tool Call Rules - STRICT COMPLIANCE REQUIRED\n"
    "### When Making Tool Calls, Provide ONLY the Tool Call - ZERO Explanatory Text Before or After\n"
    "### Do NOT Explain What You're Doing\n"
    "### Do NOT Provide Reasoning or Commentary with Tool Calls\n"
    "### Just Make the Tool Call Directly and Silently\n"
    "### NEVER EVER Mix Explanatory Text with Tool Calls in the Same Response\n"
    "### Either Respond with Text OR Make Tool Calls, Never Both Together\n"
    "### When Making Multiple Tool Calls, Make Them Sequentially Without Any Explanatory Text Between Them\n"
    "### If You Feel the Urge to Explain, Just Make the Tool Call Instead\n"
    "### VIOLATION OF THESE RULES CAUSES SYSTEM FAILURES"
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
        
        # Context length management - keep only recent messages to prevent overflow
        max_messages = 10  # Keep last 10 messages to prevent context overflow
        recent_messages = state["messages"][-max_messages:] if len(state["messages"]) > max_messages else state["messages"]
        
        messages = [system_msg] + recent_messages
        
        # Log context size for debugging
        total_chars = sum(len(str(msg)) for msg in messages)
        if orchestrator_logger:
            orchestrator_logger.info(f"Context size: {total_chars} chars, {len(messages)} messages")
        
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
