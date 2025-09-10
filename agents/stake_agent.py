"""
Stake Agent – advanced staking, portfolio, and risk management for Bittensor.

Purpose: Execute btcli stake operations, batch staking, auto‑rebalance, and
decision plan execution with risk controls.

Core tools:
- btcli_* (balance, subnet_list/show, stake_list/add/remove/move/transfer)
- Decision helpers: list_pending_stake_decisions, get_immediate_stake_actions,
  validate_stake_command, mark_action_executed
- Portfolio/Risk: get_portfolio_status, batch_stake_add, validate_batch_risk_limits,
  auto_rebalance_portfolio, get_risk_config, update_risk_config

Tip: Always validate risk limits and fetch portfolio status before executing.


Documentation: stake_agent.md
"""

from __future__ import annotations

import os
from typing import Annotated, List, Dict, Any

# Use centralized configuration loading
from config.config import config_manager, get_ollama_llm

# Ensure configuration is loaded
config_manager.load_environment()

try:
    from typing_extensions import TypedDict
except Exception:  # py3.11 has typing.TypedDict, but keep compat
    from typing import TypedDict  # type: ignore


# get_ollama_llm is now imported from config.config


try:
    from langgraph.graph import StateGraph, START, END
    from langgraph.graph.message import add_messages
    from langgraph.prebuilt import ToolNode
    from langchain_core.messages import BaseMessage, AIMessage
except Exception as e:  # pragma: no cover - optional dependency
    # Provide a helpful error at import time for the runner.
    _IMPORT_ERROR = e
    StateGraph = None  # type: ignore
    START = END = None  # type: ignore
    ToolNode = None  # type: ignore
    BaseMessage = AIMessage = object  # type: ignore
    def add_messages(x):  # type: ignore
        return x


from tools.tools_btcli import (
    btcli_wallet_balance,
    btcli_subnet_list,
    btcli_subnet_show,
    btcli_stake_list,
    btcli_stake_add,
    btcli_stake_remove,
    btcli_stake_move,
    btcli_stake_transfer,
)
from tools.tools_stake_decisions import (
    list_pending_stake_decisions,
    load_stake_decision,
    get_immediate_stake_actions,
    mark_action_executed,
    get_scheduled_actions_due,
    validate_stake_command,
    get_decision_execution_summary,
)
from tools.tools_stake_enhanced import (
    batch_stake_add,
    get_portfolio_status,
    validate_batch_risk_limits,
    auto_rebalance_portfolio,
    get_risk_config,
    update_risk_config,
)
from tools.response_formatter import ResponseFormatter
from logs.logger import log_agent_interaction
from config.logging_config import get_logger
stake_agent_logger = get_logger("stake_agent", extra={"agent":"stake"})

from tools.agent_template_loader import get_system_template

class StakeState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]


SYSTEM = get_system_template('stake_agent')


def build_stake_agent():
    if StateGraph is None:  # missing deps
        raise RuntimeError(
            "LangGraph/LangChain not installed. Install: pip install langgraph langchain-core langchain-ollama"
        ) from _IMPORT_ERROR

    llm = get_ollama_llm(agent_name='stake_agent', temperature=0.0)

    tools = [
        # Enhanced portfolio management tools
        get_portfolio_status,
        batch_stake_add,
        validate_batch_risk_limits,
        auto_rebalance_portfolio,
        get_risk_config,
        update_risk_config,
        # Decision execution tools
        list_pending_stake_decisions,
        load_stake_decision,
        get_immediate_stake_actions,
        mark_action_executed,
        get_scheduled_actions_due,
        validate_stake_command,
        get_decision_execution_summary,
        # Manual staking tools
        btcli_wallet_balance,
        btcli_subnet_list,
        btcli_subnet_show,
        btcli_stake_list,
        btcli_stake_add,
        btcli_stake_remove,
        btcli_stake_move,
        btcli_stake_transfer,
    ]
    model_with_tools = llm.bind_tools(tools)

    def call_model(state: StakeState):
        messages: List[Dict[str, Any]] = [{"role": "system", "content": SYSTEM}] + state["messages"]
        resp = model_with_tools.invoke(messages)
        return {"messages": [resp]}

    def should_continue(state: StakeState):
        last = state["messages"][-1]
        if isinstance(last, AIMessage) and last.tool_calls:
            return "tools"
        return "end"

    graph = StateGraph(StakeState)
    graph.add_node("model", call_model)
    graph.add_node("tools", ToolNode(tools))

    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", should_continue, {"tools": "tools", "end": END})
    graph.add_edge("tools", "model")

    return graph.compile()


def run_cli():
    agent = build_stake_agent()
    state: StakeState = {"messages": []}
    print("Stake Agent (Ollama). Type 'exit' to quit.\n")
    while True:
        try:
            user = input("You: ")
        except (EOFError, KeyboardInterrupt):
            print("\nBye")
            break
        if user.strip().lower() in {"exit", "quit"}:
            print("Bye")
            break
        state["messages"] = state.get("messages", []) + [{"role": "user", "content": user}]
        state = agent.invoke(state)
        if state.get("messages"):
            ai_response = state['messages'][-1].content
            print(f"Assistant: {ai_response}\n")
            
            # Log the interaction
            tool_calls = []
            if hasattr(state['messages'][-1], 'tool_calls') and state['messages'][-1].tool_calls:
                tool_calls = [{"name": tc.get("name"), "args": tc.get("args")} for tc in state['messages'][-1].tool_calls]
            
            log_agent_interaction(user, ai_response, tool_calls)
