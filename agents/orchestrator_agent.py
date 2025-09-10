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
from tools.agent_template_loader import get_orchestrator_system_template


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


SYSTEM = get_orchestrator_system_template()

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
    
    # Add service registry tools for comprehensive service management
    try:
        from tools.tools_service_registry import (
            get_service_registry_info,
            get_service_status_summary,
            get_services_by_category,
            get_service_info,
            get_service_dependencies,
            get_service_startup_order,
            list_service_categories,
            get_service_api_endpoints
        )
        tools.extend([
            get_service_registry_info,
            get_service_status_summary,
            get_services_by_category,
            get_service_info,
            get_service_dependencies,
            get_service_startup_order,
            list_service_categories,
            get_service_api_endpoints
        ])
    except ImportError:
        # Service registry tools not available
        pass
    
    # Expose subnet registry helpers directly for convenience
    if subnet_registry_list is not None:
        tools.extend([subnet_registry_list])
    if subnet_name_map is not None:
        tools.extend([subnet_name_map])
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

        # Deterministic pre-routing for returns/% gain requests to avoid validator responses
        try:
            last_user = None
            for m in reversed(recent_messages):
                # Support both LangChain messages and dict payloads
                if isinstance(m, dict):
                    role = m.get('role') or m.get('type')
                    content = m.get('content')
                else:
                    role = getattr(m, 'type', None) or getattr(m, 'role', None)
                    content = getattr(m, 'content', None)
                if role in ('human', 'user'):
                    last_user = content
                    break
            user_text = (str(last_user or "")).strip()
            user_lower = user_text.lower()

            def _extract_timeframe(s: str) -> Optional[str]:
                # simple heuristics
                import re as _re
                if _re.search(r"\b7\s*day|\b7d\b", s):
                    return "7d"
                if _re.search(r"\b24\s*h|\b1d\b|\bday\b", s):
                    return "24h"
                if _re.search(r"\b12\s*h\b", s):
                    return "12h"
                if _re.search(r"\b48\s*h|\b2d\b", s):
                    return "48h"
                if _re.search(r"\b1\s*h|\b60m\b", s):
                    return "1h"
                return None

            def _extract_top_n(s: str) -> int:
                import re as _re
                m = _re.search(r"top\s*(\d{1,3})", s)
                if m:
                    try:
                        return max(1, min(50, int(m.group(1))))
                    except Exception:
                        return 10
                return 10

            timeframe = _extract_timeframe(user_lower)
            keywords = ["%gain", "% gain", "percent gain", "returns", "gainers", "decliners", "%", "gain ", "price change", "price increase", "increase", "change"]
            intent_returns = any(k in user_lower for k in keywords) or ("subnet" in user_lower and ("price" in user_lower or "alpha" in user_lower))

            if user_text and (intent_returns or timeframe):
                top_n = _extract_top_n(user_lower)
                mode = "decliners" if ("declin" in user_lower or "loser" in user_lower or "down" in user_lower) else "gainers"
                try:
                    from tools.tools_returns_quick import quick_returns_summary
                    inv = getattr(quick_returns_summary, 'invoke', None)
                    params = {
                        "netuids": None,
                        "timeframe": timeframe or "7d",
                        "res_hint": "5m",
                        "top_n": top_n,
                        "combine_all_matching": True,
                        "mode": mode,
                        "include_series": False,
                        "use_live_price_latest": True,
                    }
                    res = inv(params) if callable(inv) else quick_returns_summary(**params)
                    rows = (res or {}).get("summary", {}).get("rows", [])
                    # Pick the corresponding section
                    sec_key = "top_decliners" if mode == "decliners" else "top_gainers"
                    section = (res or {}).get("summary", {}).get("sections", {}).get(sec_key) or []
                    if section:
                        lines = [f"Top {len(section)} {'Decliners' if mode=='decliners' else 'Gainers'} ({timeframe}):"]
                        for r in section:
                            lines.append(f"• {r.get('netuid')}: {float(r.get('return_pct', 0.0)):+.2f}%")
                        content = "\n".join(lines)
                    else:
                        content = (res or {}).get("message", "No data available for requested timeframe.")
                    # Return AIMessage directly to short-circuit LLM
                    if orchestrator_logger:
                        orchestrator_logger.info(f"Pre-routed to quick_returns_summary time={timeframe} mode={mode} top_n={top_n}")
                    return {"messages": [AIMessage(content=content)]}
                except Exception as _e:
                    if orchestrator_logger:
                        orchestrator_logger.error(f"Pre-route quick_returns_summary failed: {_e}")
                    # Fall through to LLM
        except Exception:
            pass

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
