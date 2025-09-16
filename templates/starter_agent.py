"""
Starter Agent (LangGraph + LangChain Tools)

Minimal, portable agent skeleton you can copy into a new project.
Features:
- Clear separation of tools (see templates/starter_tools.py)
- Tool schema validation and summary
- CLI with 'tools' listing and simple fallbacks
- Optional HTTP tool for calling your own backend services

Requires:
- pip install langgraph langchain-core
"""

from __future__ import annotations

from typing import Annotated, List, Dict, Any, Optional

try:
    from langgraph.graph import StateGraph, START, END
    from langgraph.graph.message import add_messages
    from langgraph.prebuilt import ToolNode
    from langchain_core.messages import BaseMessage, AIMessage
    from langchain_core.utils.function_calling import convert_to_openai_tool
except Exception as e:  # pragma: no cover - template remains importable without LC
    StateGraph = None  # type: ignore
    START = END = None  # type: ignore
    ToolNode = None  # type: ignore
    BaseMessage = AIMessage = object  # type: ignore
    def add_messages(x):  # type: ignore
        return x
    _IMPORT_ERROR = e

# Bring in example tools; replace with your own tools module(s)
from templates.starter_tools import ping_tool, add_numbers, http_get_json


class StarterState(dict):
    messages: Annotated[List[BaseMessage], add_messages]  # type: ignore[assignment]


def get_llm():
    """Return an LLM-like object. In a fresh template, you can:
    - Plug in your own get_ollama_llm()
    - Use OpenAI or other providers via LangChain wrappers
    For now, we import lazily to avoid hard dependency surfacing.
    """
    try:
        # Example with Ollama (uncomment and adapt if you use it)
        # from langchain_ollama import ChatOllama
        # return ChatOllama(model="llama3.1", temperature=0.0)
        from langchain_core.language_models.chat_models import BaseChatModel
        class DummyLLM(BaseChatModel):  # pragma: no cover - template only
            def _generate(self, messages, stop=None, **kwargs):  # type: ignore[override]
                from langchain_core.outputs import ChatResult, ChatGeneration
                from langchain_core.messages import AIMessage
                return ChatResult(generations=[ChatGeneration(message=AIMessage(content="(Demo) Try calling add_numbers or ping_tool."))])
        return DummyLLM()
    except Exception as e:  # pragma: no cover
        raise RuntimeError("Please configure an LLM for your agent.") from e


def _collect_tools():
    return [
        ping_tool,
        add_numbers,
        http_get_json,
    ]


def get_toolset_summary():
    tools = _collect_tools()
    included, skipped = [], []
    for t in tools:
        try:
            convert_to_openai_tool(t)
            name = getattr(t, 'name', None) or getattr(t, '__name__', str(t))
            included.append(name)
        except Exception:
            name = getattr(t, 'name', None) or getattr(t, '__name__', str(t))
            skipped.append(name)
    return {
        "included_names": included,
        "skipped_names": skipped,
        "included_count": len(included),
        "total_count": len(tools),
    }


SYSTEM = (
    "Starter Agent. Keep responses concise. Prefer calling tools when the user asks for facts, data, or operations."
)


def build_starter_agent():
    if StateGraph is None:
        raise RuntimeError(
            "LangGraph/LangChain not installed. Install: pip install langgraph langchain-core"
        ) from _IMPORT_ERROR

    llm = get_llm()
    tools = _collect_tools()

    # Validate tool schemas to avoid runtime surprises
    good_tools, skipped = [], []
    for t in tools:
        try:
            convert_to_openai_tool(t)
            good_tools.append(t)
        except Exception as e:  # pragma: no cover
            skipped.append(getattr(t, 'name', None) or getattr(t, '__name__', str(t)))

    model_with_tools = llm.bind_tools(good_tools)

    def call_model(state: StarterState):
        messages: List[Dict[str, Any]] = (
            [{"role": "system", "content": SYSTEM}] + state["messages"]
        )
        resp = model_with_tools.invoke(messages)
        return {"messages": [resp]}

    def should_continue(state: StarterState):
        last = state["messages"][-1]
        if isinstance(last, AIMessage) and getattr(last, 'tool_calls', None):
            return "tools"
        return "end"

    graph = StateGraph(StarterState)
    graph.add_node("model", call_model)
    graph.add_node("tools", ToolNode(good_tools))
    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", should_continue, {"tools": "tools", "end": END})
    graph.add_edge("tools", "model")
    return graph.compile(), {"recursion_limit": 20}


def run_cli():  # pragma: no cover - interactive helper
    agent, _cfg = build_starter_agent()
    state: StarterState = {"messages": []}  # type: ignore[assignment]
    print("🚀 Starter Agent. Type 'tools' to list, 'exit' to quit.\n")
    while True:
        try:
            user = input("You: ")
        except (EOFError, KeyboardInterrupt):
            print("\nBye")
            break
        if user.strip().lower() in {"exit", "quit"}:
            print("Bye")
            break
        if user.strip().lower() in {"tools", "list tools"}:
            s = get_toolset_summary()
            print(f"Included tools: {s['included_count']} of {s['total_count']}")
            for n in sorted(s["included_names"]):
                print(f"- {n}")
            if s["skipped_names"]:
                print("\nSkipped (schema issues):")
                for n in sorted(s["skipped_names"]):
                    print(f"- {n}")
            print("")
            continue
        result = agent.invoke({"messages": [{"role": "user", "content": user}]})
        msg = result.get("messages", [])[-1]
        content = getattr(msg, 'content', str(msg))
        print(f"Assistant: {content}\n")


if __name__ == "__main__":  # pragma: no cover
    run_cli()

