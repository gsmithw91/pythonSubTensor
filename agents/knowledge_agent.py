"""
Knowledge Agent

Provides PDF-backed knowledge services with search and compact context
generation that other agents can call (RAG-lite). Keeps knowledge concerns
centralized rather than binding tools into every agent.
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

from logs.logger import setup_logger, log_agent_interaction
from config.config import get_ollama_llm

# Tools
from tools.tools_knowledge import (
    build_pdf_knowledge,
    knowledge_search,
    knowledge_context_for_agents,
    knowledge_list_documents,
)
from tools.tools_pdf import pdf_render_pages


class KnowledgeState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]
    workflow_context: Dict[str, Any]
    active_workflow_id: Optional[str]
    knowledge_results: Dict[str, Any]


SYSTEM = (
    "Central knowledge service for PDF-backed domain content.\n"
    "Capabilities: build_index, search, context, list_documents, render_images.\n"
    "Always prefer returning compact, directly quotable snippets with page spans.\n"
)

logger = setup_logger("knowledge_agent", "logs/knowledge_agent.log")


def build_knowledge_agent():
    llm = get_ollama_llm(agent_name='knowledge_agent', temperature=0.0)
    tools = [
        build_pdf_knowledge,
        knowledge_search,
        knowledge_context_for_agents,
        knowledge_list_documents,
        pdf_render_pages,
    ]
    model_with_tools = llm.bind_tools(tools)

    def call_model(state: KnowledgeState):
        if "workflow_context" not in state:
            state["workflow_context"] = {}
        if "knowledge_results" not in state:
            state["knowledge_results"] = {}
        if "active_workflow_id" not in state:
            state["active_workflow_id"] = None
        messages: List[Dict[str, Any]] = [{"role": "system", "content": SYSTEM}] + state["messages"]
        resp = model_with_tools.invoke(messages)
        return {"messages": [resp]}

    def should_continue(state: KnowledgeState):
        last = state["messages"][-1]
        return "tools" if hasattr(last, 'tool_calls') and last.tool_calls else "end"

    graph = StateGraph(KnowledgeState)
    graph.add_node("agent", call_model)
    graph.add_node("tools", ToolNode(tools))
    graph.set_entry_point("agent")
    graph.add_conditional_edges("agent", should_continue, {"tools": "tools", "end": END})
    graph.add_edge("tools", "agent")
    return graph.compile(), {"recursion_limit": 40}


def run_knowledge_agent():
    app, config = build_knowledge_agent()
    state: KnowledgeState = {
        "messages": [],
        "workflow_context": {},
        "knowledge_results": {},
        "active_workflow_id": None,
    }
    print("Knowledge Agent ready. Type queries; 'exit' to quit.")
    while True:
        try:
            msg = input("You: ").strip()
            if msg.lower() in {"exit", "quit"}:
                break
            state["messages"] = state.get("messages", []) + [{"role": "user", "content": msg}]
            result = app.invoke(state, config=config)
            state = result
            final = state["messages"][-1]
            print("Assistant:", getattr(final, 'content', str(final)))
        except KeyboardInterrupt:
            break


if __name__ == "__main__":
    run_knowledge_agent()

