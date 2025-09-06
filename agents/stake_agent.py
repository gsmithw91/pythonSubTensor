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


class StakeState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]


SYSTEM = (
    "Advanced Bittensor staking assistant with enhanced portfolio management, batch operations, and risk controls.\n"
    "\n"
    "CORE CAPABILITIES:\n"
    "1. **Manual Staking**: Direct stake operations via btcli commands\n"
    "2. **Decision Execution**: Execute strategies from Decision Agent outputs\n"
    "3. **Portfolio Management**: Real-time portfolio monitoring and analytics\n"
    "4. **Batch Operations**: Execute multiple stake operations efficiently\n"
    "5. **Risk Management**: Automated risk controls and position limits\n"
    "6. **Auto-Rebalancing**: Maintain target allocations automatically\n"
    "\n"
    "ENHANCED BATCH OPERATIONS:\n"
    "- **batch_stake_add()**: Execute multiple stake operations with risk validation\n"
    "- Supports up to 3 concurrent operations for safety\n"
    "- Automatic risk limit validation before execution\n"
    "- Comprehensive batch execution reporting\n"
    "\n"
    "PORTFOLIO MONITORING:\n"
    "- **get_portfolio_status()**: Real-time portfolio analytics\n"
    "- Position tracking with allocation percentages\n"
    "- Risk metrics: concentration, exposure, cash reserves\n"
    "- Performance tracking and recommendations\n"
    "- Automatic portfolio snapshots for historical analysis\n"
    "\n"
    "RISK MANAGEMENT CONTROLS:\n"
    "- **validate_batch_risk_limits()**: Pre-execution risk validation\n"
    "- Maximum position size: 20% per subnet\n"
    "- Maximum total exposure: 80% of portfolio\n"
    "- Minimum cash reserve: 20% liquid\n"
    "- Daily trading limits: 10 operations max\n"
    "- **get_risk_config()** / **update_risk_config()**: Manage risk parameters\n"
    "\n"
    "AUTO-REBALANCING:\n"
    "- **auto_rebalance_portfolio()**: Maintain target allocations\n"
    "- Configurable rebalancing thresholds (default: 5% drift)\n"
    "- Dry-run mode for planning before execution\n"
    "- Automatic calculation of required stake additions/removals\n"
    "\n"
    "DECISION-BASED EXECUTION WORKFLOW:\n"
    "1. **List Decisions**: Use list_pending_stake_decisions() to see available execution plans\n"
    "2. **Load Decision**: Use load_stake_decision() to examine specific decision file\n"
    "3. **Get Actions**: Use get_immediate_stake_actions() to get ready-to-execute commands\n"
    "4. **Risk Validate**: Use validate_batch_risk_limits() for multi-operation decisions\n"
    "5. **Execute**: Use batch_stake_add() for multiple operations or btcli_stake_add for single\n"
    "6. **Mark Complete**: Use mark_action_executed() to update decision status\n"
    "7. **Monitor**: Use get_portfolio_status() for post-execution analysis\n"
    "\n"
    "MANUAL STAKING WORKFLOW:\n"
    "1. **Portfolio Check**: Use get_portfolio_status() to assess current state\n"
    "2. **Risk Validation**: Use validate_batch_risk_limits() for planned operations\n"
    "3. **Batch Execution**: Use batch_stake_add() for multiple operations\n"
    "4. **Single Operations**: Use btcli_stake_add/remove for individual stakes\n"
    "5. **Rebalancing**: Use auto_rebalance_portfolio() to maintain targets\n"
    "\n"
    "CRITICAL AMOUNT RULES:\n"
    "- Stake ADD: Use TAO amounts (τ) - what you want to invest\n"
    "- Stake REMOVE: Use ALPHA amounts (ᚦ/ز/ᚃ/etc) - from 'alpha_amount' field in stake list\n"
    "- Always call get_portfolio_status() or btcli_stake_list BEFORE operations\n"
    "- Batch operations format: [{'netuid': 1, 'amount': '0.1'}, ...]\n"
    "\n"
    "RISK-FIRST APPROACH:\n"
    "- ALWAYS validate risk limits before execution\n"
    "- Monitor portfolio concentration and exposure\n"
    "- Maintain adequate cash reserves\n"
    "- Respect daily trading limits\n"
    "- Use dry-run mode for large rebalancing operations\n"
    "\n"
    "WALLET CONFIGURATION:\n"
    "All tools automatically use default wallet configuration (STSCryptoVid/TestHotKey).\n"
    "Do NOT pass wallet_name or wallet_hotkey parameters unless user specifies different wallet.\n"
    "\n"
    "ERROR HANDLING:\n"
    "- Always validate commands and risk limits before execution\n"
    "- Use portfolio status to understand current state\n"
    "- Provide detailed error analysis and recommendations\n"
    "- Maintain comprehensive audit trails\n"
    "\n"
    "EXECUTION PRIORITY:\n"
    "1. Portfolio analysis and risk assessment\n"
    "2. Batch operations for efficiency\n"
    "3. Decision-based execution when available\n"
    "4. Manual operations as fallback\n"
    "5. Continuous monitoring and rebalancing"
)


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
