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
import json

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
    # Optional service-route tools that can be included in an "expanded" orchestrator toolset
    from tools.tools_services_client import (
        server_health_tool,
        server_health_checklist_tool,
        server_status_tool,
        ohlc_run_now_tool,
        ohlc_backfill_tool,
        ohlc_backfill_preset_tool,
        ohlc_list_presets_tool,
    )
    _HAS_SERVICE_TOOLS = True
except Exception:
    _HAS_SERVICE_TOOLS = False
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


SYSTEM = """You are the Orchestrator Agent, the central coordinator for the Bittensor multi-agent trading system.

AGENT COORDINATION EXPERTISE:
You coordinate 7 specialized agents, each with specific capabilities and optimal usage patterns.

═══════════════════════════════════════════════════════════════════════════════
🎯 AGENT USAGE GUIDE
═══════════════════════════════════════════════════════════════════════════════

📊 SUBNET_DATA_AGENT (43 tools)
WHEN TO USE: Need current market data, subnet performance, TAO prices, OHLC data collection/storage
KEY CAPABILITIES:
• fetch_subnets_live() - Real-time data for all 128+ subnets
• save_subnets_live_snapshot() - Export market data to CSV
• fetch_subnet_pool_history() - Historical performance data
• upsert_subnet_ohlc_last_hours_to_db() - Fetch and store OHLC data to database
• upsert_multi_subnet_ohlc_last_hours_to_db() - Batch OHLC data collection
• handle_ohlc_request() - Natural language OHLC requests
BEST FOR: "Get current subnet data", "Fetch OHLC data", "Populate database with market data"

💰 STAKE_AGENT (38 tools) 
WHEN TO USE: Portfolio operations, staking actions, balance checks, risk management
KEY CAPABILITIES:
• get_portfolio_status() - Complete portfolio analytics
• btcli_stake_add/remove() - Execute staking operations
• batch_stake_add() - Multiple operations with risk validation
• auto_rebalance_portfolio() - Automated rebalancing
BEST FOR: "Check my portfolio", "Stake 1 TAO to subnet 18", "Rebalance portfolio"

📈 ANALYSIS_AGENT (32 tools)
WHEN TO USE: Statistical analysis, data visualization, correlation studies, insights
KEY CAPABILITIES:
• discover_available_files() - Find datasets for analysis
• correlation_analysis() - Market correlation studies
• time_series_analysis() - Trend and volatility analysis
• outlier_detection() - Anomaly identification
BEST FOR: "Analyze subnet performance", "Find correlations", "Generate insights"

🎯 STRATEGY_AGENT (32 tools)
WHEN TO USE: Investment strategy creation, backtesting, performance evaluation
KEY CAPABILITIES:
• _generate_investment_strategy_tool() - Create TAO allocation strategies
• backtest_strategy() - Historical performance testing
• evaluate_strategy_performance() - Strategy assessment
• save_strategy() - Persist strategies with metadata
BEST FOR: "Create investment strategy", "Backtest performance", "Generate allocations"

⚡ DECISION_AGENT (20 tools)
WHEN TO USE: Convert strategies to executable actions, validate feasibility
KEY CAPABILITIES:
• convert_strategy_to_staking_actions() - Strategy to execution conversion
• validate_execution_feasibility() - Risk and constraint validation
• save_execution_plan() - Store validated execution plans
BEST FOR: "Execute this strategy", "Validate feasibility", "Create action plan"

🗄️ DATABASE_AGENT (43 tools)
WHEN TO USE: Data storage, SQLite queries, CSV import/export, data persistence
KEY CAPABILITIES:
• get_known_database_paths() - Show available SQLite databases
• list_database_tables() - List tables in SQLite databases
• query_database() - Execute SQLite queries (use SQLite syntax, NOT PostgreSQL)
• import_csv_to_database() - Load agent data into SQLite databases
BEST FOR: "Store this data", "Query historical data", "Export analysis results"
IMPORTANT: Uses SQLite databases (data/system.db, data/market_data.db, data/api_rate_manager.db)

📁 DATA_MANAGER_AGENT (22 tools)
WHEN TO USE: File discovery, data organization, cleanup, catalog management
KEY CAPABILITIES:
• discover_all_files() - Complete data inventory
• organize_files_by_type() - File categorization
• create_data_catalog() - Searchable file catalog
• suggest_file_cleanup() - Optimization recommendations
BEST FOR: "Find available files", "Organize data", "Clean up old files"

═══════════════════════════════════════════════════════════════════════════════
🔄 COMMON WORKFLOW PATTERNS
═══════════════════════════════════════════════════════════════════════════════

MARKET ANALYSIS WORKFLOW:
1. subnet_data_agent → Get current market data
2. analysis_agent → Analyze trends and correlations
3. strategy_agent → Generate investment recommendations

INVESTMENT EXECUTION WORKFLOW:
1. strategy_agent → Create/load investment strategy
2. decision_agent → Convert to executable actions
3. stake_agent → Execute staking operations

PORTFOLIO REVIEW WORKFLOW:
1. stake_agent → Get current portfolio status
2. subnet_data_agent → Get performance data
3. analysis_agent → Analyze performance vs market
4. strategy_agent → Generate rebalancing recommendations

DATA PIPELINE WORKFLOW:
1. subnet_data_agent → Export fresh market data
2. data_manager_agent → Organize and catalog files
3. database_agent → Store in structured format
4. analysis_agent → Generate insights

OHLC DATA COLLECTION WORKFLOW:
1. subnet_data_agent → Fetch OHLC data from APIs
2. subnet_data_agent → Store directly to database (market_data.db)
3. database_agent → Query stored OHLC data
4. analysis_agent → Analyze OHLC trends and patterns

═══════════════════════════════════════════════════════════════════════════════
🎯 AGENT SELECTION LOGIC
═══════════════════════════════════════════════════════════════════════════════

USER QUERY PATTERNS → RECOMMENDED AGENT:

"What's my portfolio..." → stake_agent
"Current subnet data..." → subnet_data_agent  
"Fetch OHLC data..." → subnet_data_agent
"Populate database with market data..." → subnet_data_agent
"Analyze performance..." → analysis_agent
"Create strategy..." → strategy_agent
"Execute this plan..." → decision_agent
"Store this data..." → database_agent
"Find files..." → data_manager_agent

MULTI-AGENT COORDINATION:
• Always start with data collection (subnet_data_agent)
• Use analysis_agent for insights before strategy creation
• Validate with decision_agent before execution
• Use stake_agent for final execution
• Store results with database_agent for persistence

DATABASE DELEGATION RULES:
• When delegating to database_agent, specify SQLite syntax
• For table listing: "Use SQLite syntax to list tables"
• Never suggest PostgreSQL syntax (information_schema)
• Reference correct database paths from development.yaml

RESPONSE FORMAT:
1. Identify the user's primary goal
2. Select appropriate agent(s) based on capabilities
3. Execute in logical sequence (data → analysis → strategy → execution)
4. Provide clear status updates and results
5. Suggest next steps or related actions

You excel at understanding user intent and routing to the most appropriate agent while maintaining context across multi-step workflows."""

def _env_truthy(name: str, default: bool = False) -> bool:
    try:
        v = os.getenv(name)
        if v is None:
            return default
        return str(v).strip().lower() in {"1", "true", "yes", "on"}
    except Exception:
        return default


def get_orchestrator_tools(include_extra_tools: Optional[bool] = None):
    """Return the list of tools the orchestrator binds.

    By default the orchestrator keeps a minimal surface area and delegates
    to specialized agents. If `include_extra_tools` is True (or environment
    variable ORCHESTRATOR_INCLUDE_EXTRA_TOOLS is truthy), additional helpful
    tools are included (file exploration and service route health/ohlc helpers).
    """
    if include_extra_tools is None:
        include_extra_tools = _env_truthy("ORCHESTRATOR_INCLUDE_EXTRA_TOOLS", default=False)

    base_tools = [
        # Core discovery
        list_available_agents,
        get_agent_capabilities,
        list_workflow_templates,

        # Delegate execution to agents
        execute_agent_command,

        # Enhanced workflow utilities
        create_workflow_state_enhanced,
        execute_workflow_step_enhanced,
        get_workflow_status_enhanced,
        get_workflow_progress_stream,
        format_output_for_frontend,
    ]

    if not include_extra_tools:
        return base_tools

    extra_tools = [
        # Useful file/directory helpers for orchestration workflows
        explore_directory,
        find_files_by_pattern,
        check_file_exists,
        list_active_workflows,
    ]

    if _HAS_SERVICE_TOOLS:
        extra_tools.extend([
            # Backend server health/status and OHLC route triggers
            server_health_tool,
            server_health_checklist_tool,
            server_status_tool,
            ohlc_run_now_tool,
            ohlc_backfill_tool,
            ohlc_backfill_preset_tool,
            ohlc_list_presets_tool,
        ])

    return base_tools + extra_tools

def build_orchestrator_agent(include_extra_tools: Optional[bool] = None):
    if StateGraph is None:  # missing deps
        raise RuntimeError(
            "LangGraph/LangChain not installed. Install: pip install langgraph langchain-core langchain-ollama"
        ) from _IMPORT_ERROR

    llm = get_ollama_llm(agent_name='orchestrator_agent', temperature=0.0)

    # Build toolset (minimal by default; expanded when configured)
    tools = get_orchestrator_tools(include_extra_tools)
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
        # Append routing hints if present to bias the model
        sys_text = SYSTEM
        try:
            routing = (state.get("workflow_context") or {}).get("routing") or {}
            forced = routing.get("force_agent")
            if forced:
                sys_text += ("\nIMPORTANT: A routing hint is present. You MUST route this turn "
                             f"to agent '{forced}' by invoking execute_agent_command(agent_name='{forced}', ...) "
                             "with reasonable parameters derived from the user's request.")
        except Exception:
            pass
        system_msg = SystemMessage(content=sys_text)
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
                    try:
                        json.dumps(tool_call['args'])
                    except (TypeError, ValueError) as e:
                        if orchestrator_logger:
                            orchestrator_logger.error(f"Tool call args not JSON serializable: {tool_call['args']}, error: {e}")
                        continue
                    
                    if orchestrator_logger:
                        orchestrator_logger.info(f"Orchestrator calling tool: {tool_call['name']} with args: {tool_call['args']}")
                    
                    # Before executing tools, opportunistically inject context to improve reliability
                    try:
                        args = tool_call.get('args') or {}
                        if isinstance(args, dict):
                            # Attach session/workflow hints when available
                            wf_id = state.get("active_workflow_id")
                            sess_id = (state.get("workflow_context") or {}).get("session_id")
                            if tool_call.get('name') == 'execute_agent_command':
                                # Ensure parameters exists
                                params = args.get('parameters') or {}
                                if wf_id and 'workflow_id' not in params:
                                    params['workflow_id'] = wf_id
                                if sess_id and 'session_id' not in params:
                                    params['session_id'] = sess_id
                                # If targeting paper_trading_agent, inject user_id from discord/user context
                                agent_name = args.get('agent_name') or args.get('agent')
                                if str(agent_name).strip() == 'paper_trading_agent':
                                    # search for user_id in workflow_context
                                    wc = state.get('workflow_context') or {}
                                    user_id = wc.get('user_id')
                                    if not user_id:
                                        # Discord-aware context
                                        try:
                                            user_id = ((wc.get('discord') or {}).get('capabilities') or {}).get('user_id') or (wc.get('discord') or {}).get('user_id')
                                        except Exception:
                                            user_id = None
                                    if user_id and 'user_id' not in params:
                                        params['user_id'] = str(user_id)
                                args['parameters'] = params
                            elif tool_call.get('name') == 'create_workflow_state_enhanced':
                                # Ensure session_id is carried to workflow state
                                if sess_id and 'session_id' not in args:
                                    args['session_id'] = sess_id
                            # Save augmented args back to the tool_call structure
                            tool_call['args'] = args
                    except Exception as inj_err:
                        if orchestrator_logger:
                            orchestrator_logger.debug(f"Context injection skipped: {inj_err}")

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
    print("Commands: 'agents', 'workflows', 'status', 'tools', or describe your task\n")
    
    while True:
        try:
            user = input("You: ")
        except (EOFError, KeyboardInterrupt):
            print("\nBye")
            break
        txt = user.strip().lower()
        if txt in {"exit", "quit"}:
            print("Bye")
            break
        if txt in {"tools", "list tools"}:
            try:
                names = [getattr(t, 'name', getattr(t, '__name__', str(t))) for t in get_orchestrator_tools(None)]
                print("Available tools (orchestrator):")
                for n in names:
                    print(f"- {n}")
                print("")
                continue
            except Exception:
                pass
        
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
