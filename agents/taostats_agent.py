"""
TaoStats Agent

Ollama-powered scraping agent for taostats.io that can discover subnet IDs,
scrape sidebar metrics, and save CSVs. Built in the same style as other agents.
"""

from __future__ import annotations

from typing import Dict, List, Any, TypedDict, Annotated, Optional

try:
    from langchain_core.messages import BaseMessage, AIMessage
    from langgraph.graph import StateGraph, END
    from langgraph.prebuilt import ToolNode
    from langchain_ollama import ChatOllama
    def add_messages(left: List[BaseMessage], right: List[BaseMessage]) -> List[BaseMessage]:
        return left + right
except ImportError:
    BaseMessage = AIMessage = object  # type: ignore
    def add_messages(x):  # type: ignore
        return x

from logs.logger import setup_logger
from config.config import get_ollama_llm

from tools.tools_taostats import (
    taostats_discover_subnets,
    taostats_scrape_subnets,
    taostats_write_csv,
)


logger = setup_logger("taostats_agent", "logs/taostats_agent.log")


class TaoStatsState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]
    workflow_context: Dict[str, Any]
    active_workflow_id: Optional[str]
    results: Dict[str, Any]


SYSTEM = (
    "You are TaoStats Agent, specialized in scraping https://taostats.io.\n"
    "You can: discover subnet IDs, scrape sidebar metrics, and save CSVs.\n"
    "Use tools when the user asks to scrape or export. Keep outputs concise.\n"
)


def build_taostats_agent():
    llm = get_ollama_llm(agent_name='taostats_agent', temperature=0.0)
    tools = [
        taostats_discover_subnets,
        taostats_scrape_subnets,
        taostats_write_csv,
    ]
    model_with_tools = llm.bind_tools(tools)

    def call_model(state: TaoStatsState):
        if "workflow_context" not in state:
            state["workflow_context"] = {}
        if "results" not in state:
            state["results"] = {}
        if "active_workflow_id" not in state:
            state["active_workflow_id"] = None
        messages: List[Dict[str, Any]] = [{"role": "system", "content": SYSTEM}] + state["messages"]
        resp = model_with_tools.invoke(messages)
        return {"messages": [resp]}

    def should_continue(state: TaoStatsState):
        last = state["messages"][-1]
        return "tools" if hasattr(last, 'tool_calls') and last.tool_calls else "end"

    graph = StateGraph(TaoStatsState)
    graph.add_node("agent", call_model)
    graph.add_node("tools", ToolNode(tools))
    graph.set_entry_point("agent")
    graph.add_conditional_edges("agent", should_continue, {"tools": "tools", "end": END})
    graph.add_edge("tools", "agent")
    return graph.compile(), {"recursion_limit": 30}


def run_taostats_agent():
    app, config = build_taostats_agent()
    state: TaoStatsState = {"messages": [], "workflow_context": {}, "results": {}, "active_workflow_id": None}
    print("TaoStats Agent ready. Type 'exit' to quit.")
    while True:
        try:
            user = input("You: ").strip()
            if user.lower() in {"exit", "quit", "bye"}:
                break
            state["messages"] = state.get("messages", []) + [{"role": "user", "content": user}]
            res = app.invoke(state, config=config)
            state = res
            last = state["messages"][-1]
            print("Agent:", getattr(last, 'content', str(last)))
        except KeyboardInterrupt:
            break


if __name__ == "__main__":
    run_taostats_agent()

