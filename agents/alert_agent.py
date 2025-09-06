"""
Alert Agent – consumes alert payloads, routes through analysis/decision agents,
and formats concise summaries suitable for Discord embeds.
"""

from __future__ import annotations

from typing import Annotated, List, Dict, Any

try:
    from langgraph.graph import StateGraph, START, END
    from langgraph.graph.message import add_messages
    from langgraph.prebuilt import ToolNode
    from langchain_core.messages import BaseMessage, AIMessage
except Exception:
    StateGraph = None  # type: ignore
    START = END = None  # type: ignore
    ToolNode = None  # type: ignore
    BaseMessage = AIMessage = object  # type: ignore
    def add_messages(x):  # type: ignore
        return x

from config.config import get_ollama_llm

try:
    from langchain_core.tools import tool as _lc_tool
except Exception:
    def _lc_tool(f):
        return f

from tools.tools_returns_quick import quick_returns_summary
from tools.tools_orchestrator import execute_agent_command


class AlertState(dict):
    messages: Annotated[List[BaseMessage], add_messages]


SYSTEM = (
    "Alert Agent: Convert alert signals into concise summaries and route to other agents as needed.\n"
    "Rules:\n"
    "1) Prefer direct tools for quick summaries (quick_returns_summary).\n"
    "2) When deeper analysis is requested, delegate via execute_agent_command to analysis/decision agents.\n"
    "3) Keep responses short; include key metrics and recommended next steps.\n"
)


@_lc_tool
def format_alert_embed(title: str, sections: Dict[str, List[Dict[str, Any]]], timeframe: str = "1h") -> Dict[str, Any]:
    """Format a Discord embed payload with gainers/decliners/volatility fields."""
    def fmt(rows, key):
        if not rows:
            return "(none)"
        out = []
        for r in rows:
            if key == "return_pct":
                out.append(f"{r.get('netuid')} — {r.get('return_pct',0):+.2f}%")
            else:
                out.append(f"{r.get('netuid')} — {r.get(key,0):.2f}%")
        return "\n".join(out)
    fields = []
    if sections.get("top_gainers"):
        fields.append({"name": f"Top Gainers ({timeframe})", "value": fmt(sections.get("top_gainers"), "return_pct"), "inline": True})
    if sections.get("top_decliners"):
        fields.append({"name": f"Top Decliners ({timeframe})", "value": fmt(sections.get("top_decliners"), "return_pct"), "inline": True})
    if sections.get("most_volatile"):
        fields.append({"name": f"Most Volatile ({timeframe})", "value": fmt(sections.get("most_volatile"), "stdev_pct"), "inline": True})
    return {
        "title": title,
        "description": "",
        "color": 0x22c55e,
        "fields": fields,
    }


def build_alert_agent():
    if StateGraph is None:
        raise RuntimeError("LangGraph/LangChain not installed. Install: pip install langgraph langchain-core langchain-ollama")

    llm = get_ollama_llm(agent_name='alert_agent', temperature=0.0)
    tools = [quick_returns_summary, execute_agent_command, format_alert_embed]
    model_with_tools = llm.bind_tools(tools)

    def call_model(state: AlertState):
        messages: List[Dict[str, Any]] = [{"role": "system", "content": SYSTEM}] + state["messages"]
        resp = model_with_tools.invoke(messages)
        return {"messages": [resp]}

    def should_continue(state: AlertState):
        last = state["messages"][-1]
        if isinstance(last, AIMessage) and last.tool_calls:
            return "tools"
        return "end"

    graph = StateGraph(AlertState)
    graph.add_node("model", call_model)
    graph.add_node("tools", ToolNode(tools))
    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", should_continue, {"tools": "tools", "end": END})
    graph.add_edge("tools", "model")
    return graph.compile()

