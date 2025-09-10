"""
Backtest Agent – runs simple historical backtests over subnet OHLC series.

Phase 1: Equal-weight backtest over recent hours; outputs metrics and chart path; records DB entry.
"""

from __future__ import annotations

from typing import Annotated, List, Dict, Any

try:
    from typing_extensions import TypedDict
except Exception:
    from typing import TypedDict  # type: ignore

from config.config import get_ollama_llm
from tools.agent_template_loader import get_system_template

try:
    from langgraph.graph import StateGraph, START, END
    from langgraph.graph.message import add_messages
    from langgraph.prebuilt import ToolNode
    from langchain_core.messages import BaseMessage, AIMessage
except Exception as e:
    _IMPORT_ERROR = e
    StateGraph = None  # type: ignore
    START = END = None  # type: ignore
    ToolNode = None  # type: ignore
    BaseMessage = AIMessage = object  # type: ignore
    def add_messages(x):  # type: ignore
        return x

from tools.tools_backtest_simple import run_backtest_equal_weight


class BacktestState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]


SYSTEM = get_system_template('backtest_agent')


def build_backtest_agent():
    if StateGraph is None:
        raise RuntimeError("LangGraph/LangChain not installed") from _IMPORT_ERROR
    llm = get_ollama_llm(agent_name='backtest_agent', temperature=0.0)
    tools = [run_backtest_equal_weight]
    model = llm.bind_tools(tools)

    def call_model(state: BacktestState):
        from langchain_core.messages import SystemMessage
        msgs = [SystemMessage(content=SYSTEM)] + state["messages"]
        resp = model.invoke(msgs)
        return {"messages": [resp]}

    def should_continue(state: BacktestState):
        last = state["messages"][-1]
        if isinstance(last, AIMessage) and last.tool_calls:
            return "tools"
        return "end"

    graph = StateGraph(BacktestState)
    graph.add_node("model", call_model)
    graph.add_node("tools", ToolNode(tools))
    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", should_continue, {"tools": "tools", "end": END})
    graph.add_edge("tools", "model")
    return graph.compile()

