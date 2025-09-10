"""
Risk Agent – thin orchestration layer over risk tools for workflow use.

Exposes: risk_portfolio_metrics, risk_stop_loss_levels, risk_dynamic_position_sizing


Documentation: risk_agent.md
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Annotated

try:
    from langgraph.graph import StateGraph, END
    from langgraph.prebuilt import ToolNode
    from langchain_core.messages import BaseMessage, AIMessage
    def add_messages(left: List[BaseMessage], right: List[BaseMessage]) -> List[BaseMessage]:
        return left + right
except Exception:
    BaseMessage = AIMessage = object  # type: ignore
    def add_messages(x):  # type: ignore
        return x

from config.config import get_ollama_llm
from tools.agent_template_loader import get_system_template
from config.logging_config import get_logger
_risk_logger = get_logger("risk_agent", extra={"agent": "risk"})
from tools.tools_risk import (
    risk_portfolio_metrics,
    risk_stop_loss_levels,
    risk_dynamic_position_sizing,
)

SYSTEM = get_system_template('risk_agent')

def build_risk_agent():
    """Builds a minimal tool-only agent for risk operations.

    If LangGraph is unavailable, returns a simple callable shim.
    """
    try:
        tools = [risk_portfolio_metrics, risk_stop_loss_levels, risk_dynamic_position_sizing]
        graph = StateGraph(dict)  # type: ignore[arg-type]

        def call_model(state: Dict[str, Any]):
            # This agent is tool-first. Direct callers should prefer tools via orchestrator.
            _risk_logger.info("Risk agent received a message; no-op model stage")
            return {"messages": [AIMessage(content="Risk agent: use tool calls via orchestrator")]}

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
        # Fallback shim for environments without LangGraph
        def shim(state: Dict[str, Any], _config: Optional[Dict[str, Any]] = None):
            return {"messages": ["Risk agent fallback: invoke via tools_orchestrator.execute_agent_command"]}
        return shim, {}
