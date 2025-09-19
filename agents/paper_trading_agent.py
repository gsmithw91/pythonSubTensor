from __future__ import annotations

"""
Paper Trading Agent

LLM-driven assistant focused on paper trading operations. It always operates
on a specific Discord `user_id` and must include `user_id` when calling tools.

Tools used:
- tools.tools_paper_trading_client: paper_get_or_create_wallet, paper_portfolio, paper_trade, paper_simulate

Usage guidance:
- Always call paper_get_or_create_wallet(user_id) before trading.
- For TAO trades: asset_type="TAO", side in {"buy","sell"}, use qty (TAO) or usd_amount.
- For SUBNET alpha trades: asset_type="SUBNET", provide asset_id (netuid) and qty (alpha) or tao_amount.
"""

from typing import Dict, Any, List, Annotated
try:
    from langgraph.graph import StateGraph, START, END
    from langgraph.graph.message import add_messages
    from langgraph.prebuilt import ToolNode
    from langchain_core.messages import BaseMessage, AIMessage
    from config.logging_config import get_logger
    logger = get_logger("paper_trading_agent", extra={"agent":"paper_trading"})
except Exception as e:
    StateGraph = None
    START = END = None
    ToolNode = None
    BaseMessage = AIMessage = object  # type: ignore
    logger = None

from config.config import get_ollama_llm
from tools.tools_paper_trading_client import (
    paper_get_or_create_wallet,
    paper_portfolio,
    paper_trade,
    paper_simulate,
)


class PaperState(dict):
    messages: Annotated[List[BaseMessage], add_messages]
    user_id: str


SYSTEM = (
    "You are the Paper Trading Agent. You help users manage a simulated wallet.\n"
    "Rules:\n"
    "- You MUST include the provided user_id argument in every tool call.\n"
    "- Ensure a wallet exists (paper_get_or_create_wallet) before trading.\n"
    "- TAO trades use qty (TAO) or usd_amount. SUBNET trades require asset_id (netuid) and qty (alpha) or tao_amount.\n"
    "- Keep answers concise and show key numbers."
)


def build_paper_trading_agent():
    if StateGraph is None:
        raise RuntimeError("LangGraph not installed. Install langgraph + langchain-core.")
    llm = get_ollama_llm(agent_name='paper_trading_agent', temperature=0.0)
    tools = [paper_get_or_create_wallet, paper_portfolio, paper_trade, paper_simulate]
    model = llm.bind_tools(tools)

    def call_model(state: PaperState):
        from langchain_core.messages import SystemMessage
        user_id = state.get("user_id")
        sys = SystemMessage(content=SYSTEM + f"\nUserId: {user_id}")
        messages = [sys] + state["messages"]
        resp = model.invoke(messages)
        return {"messages": [resp]}

    def should_continue(state: PaperState):
        last = state["messages"][-1]
        if isinstance(last, AIMessage) and getattr(last, 'tool_calls', None):
            return "tools"
        return "end"

    graph = StateGraph(PaperState)
    graph.add_node("model", call_model)
    graph.add_node("tools", ToolNode(tools))
    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", should_continue, {"tools": "tools", "end": END})
    graph.add_edge("tools", "model")
    return graph.compile(), {"recursion_limit": 30}


def run_cli():
    agent, cfg = build_paper_trading_agent()
    uid = input("Enter user_id (e.g., Discord ID): ").strip()
    state: PaperState = {"messages": [], "user_id": uid}
    print("Paper Trading Agent. Type 'exit' to quit.\n")
    while True:
        try:
            msg = input("You: ")
        except (EOFError, KeyboardInterrupt):
            print("\nBye")
            break
        if msg.strip().lower() in {"exit","quit"}:
            break
        state = agent.invoke({"messages": [{"role":"user","content": msg}], "user_id": uid}, cfg)
        if state.get("messages"):
            print("Agent:", state["messages"][-1].content)


if __name__ == "__main__":
    run_cli()

