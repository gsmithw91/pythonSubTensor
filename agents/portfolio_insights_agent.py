"""
Portfolio Insights Agent – composes portfolio status, performance analysis, and quick returns.

Provides orchestration-friendly entry points; intended for use via the orchestrator.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

try:
    from langgraph.graph import StateGraph, END
    from langgraph.prebuilt import ToolNode
    from langchain_core.messages import BaseMessage, AIMessage
except Exception:
    BaseMessage = AIMessage = object  # type: ignore

from config.logging_config import get_logger
_logger = get_logger("portfolio_insights_agent", extra={"agent":"portfolio"})
from tools.tools_stake_enhanced import get_portfolio_status
from tools.tools_analysis import analyze_portfolio_performance
from tools.tools_returns_quick import quick_returns_summary


def build_portfolio_insights_agent():
    """Minimal agent that exposes three tools. Falls back to shim if LangGraph absent."""
    try:
        tools = [get_portfolio_status, analyze_portfolio_performance, quick_returns_summary]
        graph = StateGraph(dict)  # type: ignore

        def call_model(state: Dict[str, Any]):
            _logger.info("Portfolio Insights agent is tool-centric; route requests as tool calls")
            return {"messages": [AIMessage(content="Use tools via orchestrator: portfolio_status, analyze_portfolio_performance, quick_returns")]}

        def should_continue(state):
            last = state.get("messages", [])[-1] if state.get("messages") else None
            if getattr(last, "tool_calls", None):
                return "tools"
            return "end"

        graph.add_node("model", call_model)
        graph.add_node("tools", ToolNode(tools))
        graph.add_edge("START", "model")
        graph.add_conditional_edges("model", should_continue, {"tools": "tools", "end": END})
        graph.add_edge("tools", "model")
        return graph.compile(), {"recursion_limit": 5}
    except Exception:
        def shim(state: Dict[str, Any], _config: Optional[Dict[str, Any]] = None):
            return {"messages": ["Portfolio Insights fallback: use orchestrator direct commands"]}
        return shim, {}
