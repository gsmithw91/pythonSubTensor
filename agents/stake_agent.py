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



REWORKED 9/11/2025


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
    # Identifier-aware convenience tools
    stake_add_by_identifier,
    stake_remove_by_identifier,
    batch_stake_remove,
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
        # Identifier-aware staking helpers
        stake_add_by_identifier,
        stake_remove_by_identifier,
        batch_stake_remove,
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
        # Always delegate to the model + tools (disable deterministic intercepts)
        try:
            state["messages"].append({"role": "user", "content": user})
            result = agent.invoke(state)
            state = {**state, **result}
            last_msg = state["messages"][-1]
            content = getattr(last_msg, "content", None) if not isinstance(last_msg, dict) else last_msg.get("content")
            print(f"Assistant: {content if content else '(no content response)'}")
            continue
        except Exception as e:
            print(f"Assistant: ❌ Error: {e}\n")
            log_agent_interaction(user, f"Error: {e}", [])
            continue
        # Intercept batch stake removals across multiple subnets: e.g.,
        # "remove 10% from CliqueAI, 5% from 62 and 7.5 alpha from 83"
        try:
            u = user.strip()
            if u.lower().startswith("remove ") and ("," in u or " and " in u.lower()):
                plan_text = u[len("remove "):].strip()
                import re
                parts = re.split(r",|\band\b", plan_text, flags=re.IGNORECASE)
                reqs = []
                for p in parts:
                    s = p.strip()
                    if not s:
                        continue
                    m_pct = re.search(r"(?P<pct>\d+(?:\.\d+)?)\s*%\s*(?:from|in|on|for)?\s*(?P<ident>.+)$", s, re.IGNORECASE)
                    m_alpha = re.search(r"(?P<alpha>\d+(?:\.\d+)?)\s*(?:alpha|a|ᚦ)?\s*(?:from|in|on|for)?\s*(?P<ident>.+)$", s, re.IGNORECASE)
                    if m_pct:
                        reqs.append({"type": "percent", "value": float(m_pct.group("pct")), "identifier": m_pct.group("ident").strip()})
                    elif m_alpha:
                        reqs.append({"type": "alpha", "value": float(m_alpha.group("alpha")), "identifier": m_alpha.group("ident").strip()})
                if reqs:
                    # Resolve identifiers and prepare preview by computing alpha for %
                    from tools.subnetTools import resolve_subnet_identifier as _res
                    from tools.tools_btcli import btcli_stake_list as _stake_list
                    try:
                        stake_info = _stake_list.invoke({}) if hasattr(_stake_list, 'invoke') else _stake_list()
                    except Exception:
                        stake_info = {}
                    def _alpha_for(netuid: int) -> float:
                        try:
                            si = (stake_info or {}).get('stake_info') or {}
                            for _, stakes in si.items():
                                for st in stakes or []:
                                    if int(st.get('netuid')) == int(netuid):
                                        return float(st.get('stake_value') or st.get('alpha_amount') or 0.0)
                        except Exception:
                            pass
                        return 0.0
                    ops = []
                    preview = []
                    unresolved = []
                    for r in reqs:
                        try:
                            rr = _res(r["identifier"])  # name or id
                            if isinstance(rr, dict) and rr.get("success"):
                                netuid = int(rr.get("netuid"))
                                if r["type"] == "percent":
                                    pct = float(r["value"]) / 100.0
                                    curr_alpha = _alpha_for(netuid)
                                    comp_alpha = round(curr_alpha * pct, 3)
                                    preview.append({"netuid": netuid, "identifier": r["identifier"], "alpha": comp_alpha, "percent": pct})
                                    ops.append({"netuid": netuid, "alpha": f"{r['value']}%"})  # let tool compute internally
                                else:
                                    preview.append({"netuid": netuid, "identifier": r["identifier"], "alpha": float(r["value"])})
                                    ops.append({"netuid": netuid, "alpha": float(r["value"])})
                            else:
                                unresolved.append({"identifier": r["identifier"], "matches": (rr or {}).get("matches") if isinstance(rr, dict) else None})
                        except Exception:
                            unresolved.append({"identifier": r["identifier"], "matches": None})
                    if not ops:
                        # Fall through to model
                        pass
                    else:
                        print("Assistant: Batch removal plan:")
                        for p in preview:
                            if "percent" in p:
                                print(f"  - Remove ~{p['alpha']} α ({p['percent']*100:.2f}%) from netuid {p['netuid']} (identifier: {p['identifier']})")
                            else:
                                print(f"  - Remove {p['alpha']} α from netuid {p['netuid']} (identifier: {p['identifier']})")
                        if unresolved:
                            print("  ! Unresolved identifiers:")
                            for uo in unresolved:
                                print(f"    * {uo['identifier']} (candidates: {uo.get('matches')})")
                        confirm = input("Proceed with batch removal? [yes/no]: ").strip().lower()
                        if confirm in {"y", "yes"}:
                            try:
                                from tools.tools_stake_enhanced import batch_stake_remove as _batch_rm
                                payload_ops = []
                                for o in ops:
                                    entry = {"netuid": o["netuid"]}
                                    if isinstance(o["alpha"], str) and o["alpha"].endswith("%"):
                                        entry["alpha"] = o["alpha"]  # percent string
                                    else:
                                        entry["alpha"] = float(o["alpha"])
                                    payload_ops.append(entry)
                                payload = {"operations": payload_ops}
                                resr = _batch_rm.invoke(payload) if hasattr(_batch_rm, 'invoke') else _batch_rm(**payload)
                                msg = (resr or {}).get("message") or ("Completed" if (resr or {}).get("success") else "Failed")
                                print(f"Assistant: {msg}\n")
                                log_agent_interaction(user, msg, [("batch_stake_remove", payload)])
                                continue
                            except Exception:
                                # Fall back to model
                                pass
                        else:
                            print("Assistant: Cancelled.\n")
                            log_agent_interaction(user, "Cancelled by user", [])
                            continue
        except Exception:
            pass
        # Intercept batch stake add across multiple subnets: e.g.,
        # "stake 0.5 tao in 83, 0.3 in CliqueAI, 0.2 in 62"
        try:
            u = user.strip()
            if u.lower().startswith("stake ") and ("," in u or " and " in u.lower()):
                plan_text = u[len("stake "):].strip()
                # Split by commas or ' and '
                import re
                parts = re.split(r",|\band\b", plan_text, flags=re.IGNORECASE)
                ops_raw = []
                for p in parts:
                    s = p.strip()
                    if not s:
                        continue
                    m = re.search(r"(?P<amt>\d+(?:\.\d+)?)\s*(?:tao|τ)?\s*(?:in|to|on|into|for)?\s*(?P<ident>.+)$", s, re.IGNORECASE)
                    if not m:
                        continue
                    amt = float(m.group("amt"))
                    ident = m.group("ident").strip()
                    ops_raw.append({"amount": amt, "identifier": ident})
                if ops_raw:
                    # Resolve identifiers
                    from tools.subnetTools import resolve_subnet_identifier as _res
                    ops = []
                    unresolved = []
                    for op in ops_raw:
                        try:
                            r = _res(op["identifier"])
                            if isinstance(r, dict) and r.get("success"):
                                ops.append({"netuid": int(r.get("netuid")), "amount": float(op["amount"]), "identifier": op["identifier"]})
                            else:
                                unresolved.append({"identifier": op["identifier"], "matches": (r or {}).get("matches") if isinstance(r, dict) else None})
                        except Exception:
                            unresolved.append({"identifier": op["identifier"], "matches": None})
                    if not ops:
                        # Fall through to model if nothing resolved
                        pass
                    else:
                        total_amt = sum(o["amount"] for o in ops)
                        print("Assistant: Batch stake plan:")
                        for o in ops:
                            print(f"  - {o['amount']} TAO -> netuid {o['netuid']} (identifier: {o['identifier']})")
                        if unresolved:
                            print("  ! Unresolved identifiers:")
                            for uo in unresolved:
                                print(f"    * {uo['identifier']} (candidates: {uo.get('matches')})")
                        print(f"  Total: {total_amt} TAO")
                        confirm = input("Proceed with batch? [yes/no]: ").strip().lower()
                        if confirm in {"y", "yes"}:
                            try:
                                from tools.tools_stake_enhanced import batch_stake_operations as _batch
                                # Build stake_operations payload
                                stake_ops = [{"netuid": o["netuid"], "amount": float(o["amount"])} for o in ops]
                                payload = {"stake_operations": stake_ops, "validate_before_execution": True}
                                resb = _batch.invoke(payload) if hasattr(_batch, 'invoke') else _batch(**payload)
                                msg = (resb or {}).get("message") or ("Completed" if (resb or {}).get("success") else "Failed")
                                print(f"Assistant: {msg}\n")
                                log_agent_interaction(user, msg, [("batch_stake_operations", payload)])
                                continue
                            except Exception:
                                # Fall back to model
                                pass
                        else:
                            print("Assistant: Cancelled.\n")
                            log_agent_interaction(user, "Cancelled by user", [])
                            continue
        except Exception:
            pass
        # Intercept stake add to provide explicit confirmation ("stake X tao in <identifier>")
        try:
            import re
            m_add = re.search(r"stake\s+(?P<amt>\d+(?:\.\d+)?)\s*(?:tao|τ)?\s*(?:in|to|on|into|for)\s+(?P<ident>.+)$", user.strip(), re.IGNORECASE)
            if m_add:
                amt = float(m_add.group("amt"))
                identifier = m_add.group("ident").strip()
                # Resolve identifier for display (not required for execution)
                try:
                    from tools.subnetTools import resolve_subnet_identifier as _res
                    r = _res(identifier)
                    if isinstance(r, dict) and r.get("success"):
                        netuid = r.get("netuid")
                    else:
                        netuid = None
                except Exception:
                    netuid = None
                if netuid is not None:
                    print(f"Assistant: Plan to stake {amt} TAO into netuid {netuid} (identifier: {identifier}).")
                else:
                    print(f"Assistant: Plan to stake {amt} TAO into identifier '{identifier}'.")
                confirm = input("Proceed? [yes/no]: ").strip().lower()
                if confirm in {"y", "yes"}:
                    try:
                        from tools.tools_stake_enhanced import stake_add_by_identifier as _add
                        payload = {"identifier": identifier, "tao_amount": amt}
                        res2 = _add.invoke(payload) if hasattr(_add, 'invoke') else _add(**payload)
                        msg = (res2 or {}).get("message") or ("Completed" if (res2 or {}).get("success") else "Failed")
                        print(f"Assistant: {msg}\n")
                        log_agent_interaction(user, msg, [("stake_add_by_identifier", payload)])
                        continue
                    except Exception:
                        # Fall through to model on error
                        pass
                else:
                    print("Assistant: Cancelled.\n")
                    log_agent_interaction(user, "Cancelled by user", [])
                    continue
        except Exception:
            pass
        # Intercept percent-based removal to provide explicit confirmation
        try:
            import re
            # Accept '%' or '$' as percent markers, and allow words like percent/pct
            pattern = r"remove\s+(?P<pct>\d+(?:\.\d+)?)\s*(?:%|\$|percent|pct)?\s*.*?(?:from|in|on|for)\s+(?P<ident>.+)$"
            m = re.search(pattern, user.strip(), re.IGNORECASE)
            if m:
                pct_value = float(m.group("pct"))
                identifier = m.group("ident").strip()
                # Normalize to fraction for tool (0-1)
                pct_fraction = pct_value / 100.0 if pct_value > 1 else pct_value
                # Compute plan via dry-run
                try:
                    from tools.tools_stake_enhanced import stake_remove_by_identifier as _rm
                    payload = {"identifier": identifier, "percent": pct_fraction, "dry_run": True}
                    res = _rm.invoke(payload) if hasattr(_rm, 'invoke') else _rm(**payload)
                    if not isinstance(res, dict) or not res.get("success"):
                        print(f"Assistant: Unable to compute removal plan. {res if isinstance(res, dict) else ''}\n")
                        # Fall through to model
                    else:
                        plan = res.get("plan", {})
                        netuid = plan.get("netuid")
                        alpha = plan.get("alpha")
                        print(f"Assistant: Plan to remove {alpha} α ({pct_value:.2f}%) from netuid {netuid} (identifier: {identifier}).")
                        confirm = input("Proceed? [yes/no]: ").strip().lower()
                        if confirm in {"y", "yes"}:
                            exec_payload = {"identifier": identifier, "percent": pct_fraction}
                            res2 = _rm.invoke(exec_payload) if hasattr(_rm, 'invoke') else _rm(**exec_payload)
                            msg = (res2 or {}).get("message") or ("Completed" if (res2 or {}).get("success") else "Failed")
                            print(f"Assistant: {msg}\n")
                            # Skip LLM turn for this command
                            log_agent_interaction(user, msg, [("stake_remove_by_identifier", exec_payload)])
                            continue
                        else:
                            print("Assistant: Cancelled.\n")
                            log_agent_interaction(user, "Cancelled by user", [])
                            continue
                except Exception as _e:
                    # If any error, fall back to model processing
                    pass
        except Exception:
            pass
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


def run_cli_pure():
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
        try:
            result = agent.invoke({"messages": state["messages"] + [{"role": "user", "content": user}]})
            messages = result.get("messages", [])
            content = None
            if messages:
                last = messages[-1]
                try:
                    content = getattr(last, "content", None)
                except Exception:
                    content = None
                if content is None and isinstance(last, dict):
                    content = last.get("content")
            print(f"Assistant: {content if content else '(no content response)'}\n")
            log_agent_interaction(user, content or "(no content)", [])
            state["messages"] = messages
        except Exception as e:
            print(f"Assistant: ❌ Error: {e}\n")
            log_agent_interaction(user, f"Error: {e}", [])
            continue

# Backward-compatible alias: ensure all callers use the pure CLI
run_cli = run_cli_pure
