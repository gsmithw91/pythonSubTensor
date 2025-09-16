"""
Unified Bittensor Agent - Complete TAO/Subnet Management System

A comprehensive agent that combines all necessary tools for:
- Live and historical data collection (subnets, TAO, OHLC)
- Portfolio management and staking operations
- Strategy generation and backtesting
- Risk assessment and decision making
- Database operations and CSV exports
- API management and monitoring

This replaces the need for multiple specialized agents with one unified interface.
"""

from __future__ import annotations

from typing import Annotated, List, Dict, Any
import os
import sys
from pathlib import Path

# Ensure project root is on sys.path when running directly
try:
    project_root = Path(__file__).parent.parent
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))
except Exception:
    pass
try:
    from typing_extensions import TypedDict
except Exception:
    from typing import TypedDict

from config.config import get_ollama_llm
from tools.agent_template_loader import get_system_template
from config.logging_config import get_logger
unified_logger = get_logger("unified_bittensor_agent", extra={"agent":"unified"})

try:
    from langgraph.graph import StateGraph, START, END
    from langgraph.graph.message import add_messages
    from langgraph.prebuilt import ToolNode
    from langchain_core.runnables import RunnableConfig
    from langchain_core.utils.function_calling import convert_to_openai_tool
    from langchain_core.messages import BaseMessage, AIMessage
except Exception as e:
    _IMPORT_ERROR = e
    StateGraph = None
    START = END = None
    ToolNode = None
    BaseMessage = AIMessage = object
    def add_messages(x):
        return x

# === DATA COLLECTION TOOLS ===
from tools.tools_subnet import (
    fetch_subnets_live,
    fetch_subnet_pool_history,
    fetch_subnet_ohlc,
    fetch_subnet_ohlc_last_hours,
    save_subnet_ohlc_csv,
    save_subnet_ohlc_last_hours_csv,
    save_multi_subnet_pool_history_csv,
    save_multi_subnet_ohlc_last_hours_csv,
    save_subnets_live_snapshot,
    upsert_subnet_ohlc_last_hours_to_db,
    upsert_multi_subnet_ohlc_last_hours_to_db,
    upsert_subnet_ohlc_natural_time_to_db,
    upsert_multi_subnet_ohlc_natural_time_to_db_async,
    upsert_subnet_ohlc_window_to_db,
    calculate_stake_quote,
    get_api_rate_metrics,
    configure_api_rate_limits,
    probe_api_limits,
    handle_ohlc_request,
    calculate_unstake_quote,
)

from tools.tools_tao import (
    fetch_tao_history,
    fetch_tao_ohlc,
    fetch_tao_ohlc_last_hours,
    save_tao_history_csv,
    save_tao_ohlc_csv,
)

# === STRATEGY & ANALYSIS TOOLS ===
from tools.tools_strategy import (
    _generate_investment_strategy_tool as generate_investment_strategy_tool,
    save_strategy,
    load_strategy,
    list_available_strategies,
    evaluate_strategy_performance,
    load_analysis_summary,
    discover_analysis_files
)

from tools.tools_analysis import (
    load_csv_data,
    describe_dataset,
    correlation_analysis,
    time_series_analysis,
    comparative_analysis,
    outlier_detection,
    export_analysis_results,
)

# === DECISION & RISK TOOLS ===
from tools.tools_decision import (
    evaluate_investment_opportunity,
    generate_decision_report,
    validate_decision_criteria,
    execute_investment_decision,
)

from tools.tools_risk import (
    assess_portfolio_risk,
    calculate_risk_metrics,
    generate_risk_report,
)

# === DATABASE & REGISTRY TOOLS ===
from tools.tools_subnet_registry_db import (
    upsert_subnet_rows,
    get_subnet_registry,
    get_subnet_by_netuid,
    get_subnet_name_map,
    refresh_subnet_registry_from_live,
)

from tools.tools_database import (
    execute_sql_query,
    get_table_schema,
    backup_database,
)

# === UTILITY TOOLS ===
from tools.tools_file_resolver import (
    discover_available_files,
    smart_file_selector,
)

from tools.tools_timeparse import parse_time_window
from tools.tools_services_client import (
    ohlc_run_now_tool,
    ohlc_backfill_tool,
    ohlc_backfill_preset_tool,
    ohlc_list_presets_tool,
    discord_send_file_tool,
    server_health_tool,
    server_health_checklist_tool,
    server_status_tool,
)

from logs.logger import log_agent_interaction

# === STAKING & PORTFOLIO TOOLS ===
from tools.tools_btcli import (
    btcli_stake_list,
    btcli_wallet_balance,
    btcli_stake_add,
    btcli_stake_remove,
)
from tools.tools_stake_enhanced import (
    get_portfolio_status,
    batch_stake_operations,
    batch_stake_add,
    stake_add_by_identifier,
    stake_remove_by_identifier,
    batch_stake_remove,
    validate_batch_risk_limits,
    auto_rebalance_portfolio,
    get_risk_config,
    update_risk_config,
)


class UnifiedBittensorState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]


def get_unified_system_prompt():
    """Comprehensive system prompt for the unified agent."""
    return """You are the Unified Bittensor Agent, a comprehensive AI assistant for TAO and subnet ecosystem management.

CORE CAPABILITIES:
🔸 **Data Collection**: Live subnet data, historical OHLC, TAO prices, market snapshots
🔸 **Portfolio Management**: Staking operations, portfolio analysis, balance tracking
🔸 **Strategy Development**: Investment strategies, backtesting, performance evaluation
🔸 **Risk Assessment**: Portfolio risk analysis, decision validation, risk metrics
🔸 **Database Operations**: SQL queries, data upserts, registry management
🔸 **Analysis & Insights**: Statistical analysis, correlations, trend detection

TOOL CATEGORIES:

**Data Collection (20+ tools)**
- fetch_subnets_live(), fetch_tao_live() - Real-time market data
- fetch_subnet_ohlc_last_hours() - Historical OHLC data
- save_subnets_live_snapshot() - CSV exports
- upsert_subnet_ohlc_last_hours_to_db() - Database operations

**Portfolio & Staking (10+ tools)**
- get_portfolio_status() - Current holdings and balances
- btcli_stake_add(), btcli_stake_remove() - Staking operations
- btcli_stake_list(), btcli_wallet_balance() - Portfolio view
- stake_add_by_identifier(), stake_remove_by_identifier() - Convenience ops
- batch_stake_add(), batch_stake_remove(), batch_stake_operations() - Multi-subnet ops
- validate_batch_risk_limits(), get_risk_config(), update_risk_config(), auto_rebalance_portfolio() - Risk mgmt

**Strategy & Analysis (12+ tools)**
- generate_investment_strategy() - Strategy creation
- backtest_strategy() - Historical performance testing
- load_csv_data(), correlation_analysis() - Data analysis
- time_series_analysis() - Trend analysis

**Decision & Risk (8+ tools)**
- evaluate_investment_opportunity() - Investment evaluation
- assess_portfolio_risk() - Risk assessment
- generate_decision_report() - Decision documentation
- calculate_risk_metrics() - Risk quantification

**Database & Registry (8+ tools)**
- execute_sql_query() - Direct database access
- refresh_subnet_registry_from_live() - Registry updates
- get_subnet_by_netuid() - Subnet lookups

USAGE PATTERNS:
- For data requests: Use fetch/save tools for live data, OHLC operations
- For portfolio tasks: Use stake tools for operations, analysis tools for insights
- For strategy work: Combine analysis → strategy → decision → execution
- For database tasks: Use registry and SQL tools for data management

RESPONSE STYLE:
- Be direct and actionable
- Show progress with concrete results (row counts, file paths, amounts)
- Use tables for data presentation
- Provide next steps and recommendations
- Handle errors gracefully with alternatives

You have access to the complete Bittensor ecosystem toolkit. Execute operations efficiently and provide comprehensive insights."""


def _print_unified_tools_list():
    """Display comprehensive tool capabilities."""
    print("🚀 Unified Bittensor Agent - Complete Toolkit\n")
    
    print("📊 **DATA COLLECTION** (20+ tools)")
    print("  Live Data: fetch_subnets_live, fetch_tao_live")
    print("  OHLC: fetch_subnet_ohlc_last_hours, save_subnet_ohlc_last_hours_csv")
    print("  Exports: save_subnets_live_snapshot, save_tao_history_csv")
    print("  Database: upsert_subnet_ohlc_last_hours_to_db, handle_ohlc_request")
    print("  API: get_api_rate_metrics, configure_api_rate_limits\n")
    
    print("🛰️ **SERVICE ROUTES**")
    print("  OHLC: ohlc_run_now_tool, ohlc_backfill_tool, ohlc_backfill_preset_tool, ohlc_list_presets_tool")
    print("  Health: server_health_tool, server_health_checklist_tool, server_status_tool")
    print("  Discord: discord_send_file_tool\n")
    
    print("💰 **PORTFOLIO & STAKING** (10+ tools)")
    print("  Status: get_portfolio_status, btcli_stake_list, btcli_wallet_balance")
    print("  Operations: btcli_stake_add, btcli_stake_remove, stake_add_by_identifier, stake_remove_by_identifier")
    print("  Batch: batch_stake_add, batch_stake_operations, batch_stake_remove")
    print("  Risk: validate_batch_risk_limits, get_risk_config, update_risk_config, auto_rebalance_portfolio\n")
    
    print("📈 **STRATEGY & ANALYSIS** (12+ tools)")
    print("  Strategy: generate_investment_strategy, backtest_strategy")
    print("  Data: load_csv_data, describe_dataset")
    print("  Analysis: correlation_analysis, time_series_analysis")
    print("  Export: export_analysis_results\n")
    
    print("⚖️ **DECISION & RISK** (8+ tools)")
    print("  Decisions: evaluate_investment_opportunity, generate_decision_report")
    print("  Risk: assess_portfolio_risk, calculate_risk_metrics\n")
    
    print("🗄️ **DATABASE & REGISTRY** (8+ tools)")
    print("  SQL: execute_sql_query, get_table_schema")
    print("  Registry: refresh_subnet_registry_from_live, get_subnet_by_netuid\n")
    
    print("🔧 **UTILITIES**")
    print("  Files: discover_available_files, smart_file_selector")
    print("  Time: parse_time_window")
    print("")


def _collect_all_tools():
    """Assemble the complete list of tool callables the unified agent aims to bind.

    This is factored out so tests and CLI can enumerate consistently with the
    builder logic. Note: some tools may be skipped later if they fail schema
    conversion; see get_unified_toolset_summary().
    """
    return [
        # === DATA COLLECTION ===
        # Live data
        fetch_subnets_live,
        fetch_subnet_pool_history,
        fetch_tao_history,

        # OHLC operations
        fetch_subnet_ohlc,
        fetch_subnet_ohlc_last_hours,
        fetch_tao_ohlc,
        fetch_tao_ohlc_last_hours,

        # CSV exports
        save_subnet_ohlc_csv,
        save_subnet_ohlc_last_hours_csv,
        save_multi_subnet_pool_history_csv,
        save_multi_subnet_ohlc_last_hours_csv,
        save_subnets_live_snapshot,
        save_tao_history_csv,
        save_tao_ohlc_csv,

        # Database operations
        upsert_subnet_ohlc_last_hours_to_db,
        upsert_multi_subnet_ohlc_last_hours_to_db,
        upsert_subnet_ohlc_window_to_db,
        upsert_subnet_ohlc_natural_time_to_db,
        handle_ohlc_request,

        # Quotes and API management
        calculate_stake_quote,
        calculate_unstake_quote,
        get_api_rate_metrics,
        configure_api_rate_limits,
        probe_api_limits,

        # === BACKEND SERVICE ROUTES ===
        ohlc_run_now_tool,
        ohlc_backfill_tool,
        ohlc_backfill_preset_tool,
        ohlc_list_presets_tool,
        discord_send_file_tool,
        server_health_tool,
        server_health_checklist_tool,
        server_status_tool,

        # === PORTFOLIO & STAKING ===
        # Portfolio & balances
        get_portfolio_status,
        btcli_stake_list,
        btcli_wallet_balance,
        # Direct staking ops
        btcli_stake_add,
        btcli_stake_remove,
        # Identifier-aware helpers and batch ops
        stake_add_by_identifier,
        stake_remove_by_identifier,
        batch_stake_operations,
        batch_stake_add,
        batch_stake_remove,
        validate_batch_risk_limits,
        auto_rebalance_portfolio,
        get_risk_config,
        update_risk_config,

        # === STRATEGY & ANALYSIS ===
        generate_investment_strategy_tool,
        save_strategy,
        load_strategy,
        list_available_strategies,
        evaluate_strategy_performance,
        load_analysis_summary,
        discover_analysis_files,

        load_csv_data,
        describe_dataset,
        correlation_analysis,
        time_series_analysis,
        comparative_analysis,
        outlier_detection,
        export_analysis_results,

        # === DECISION & RISK ===
        evaluate_investment_opportunity,
        generate_decision_report,
        validate_decision_criteria,
        execute_investment_decision,
        assess_portfolio_risk,
        calculate_risk_metrics,
        generate_risk_report,

        # === DATABASE & REGISTRY ===
        upsert_subnet_rows,
        get_subnet_registry,
        get_subnet_by_netuid,
        get_subnet_name_map,
        refresh_subnet_registry_from_live,
        execute_sql_query,
        get_table_schema,
        backup_database,

        # === UTILITIES ===
        discover_available_files,
        smart_file_selector,
        parse_time_window,
    ]


def get_unified_toolset_summary():
    """Return a summary of which tools are bindable by LangChain and which were skipped.

    Returns dict with keys: included_names, skipped_names, included_count, total_count.
    """
    # Local import to avoid issues if the module-level import path is missing
    try:
        from langchain_core.utils.function_calling import convert_to_openai_tool as _cto  # type: ignore
    except Exception as _e:  # pragma: no cover
        raise RuntimeError("LangChain core not installed for tool schema conversion") from _e

    tools = _collect_all_tools()
    included = []
    skipped = []
    for t in tools:
        try:
            _cto(t)
            name = getattr(t, 'name', None) or getattr(t, '__name__', str(t))
            included.append(name)
        except Exception:
            try:
                name = getattr(t, 'name', None) or getattr(t, '__name__', str(t))
            except Exception:
                name = str(t)
            skipped.append(name)
    return {
        "included_names": included,
        "skipped_names": skipped,
        "included_count": len(included),
        "total_count": len(tools),
    }


def build_unified_bittensor_agent():
    """Build the comprehensive unified agent with all tools."""
    if StateGraph is None:
        raise RuntimeError(
            "LangGraph/LangChain not installed. Install: pip install langgraph langchain-core langchain-ollama"
        ) from _IMPORT_ERROR

    llm = get_ollama_llm(agent_name='unified_bittensor_agent', temperature=0.0)

    # Comprehensive tool collection - all major capabilities
    tools = [
        # === DATA COLLECTION ===
        # Live data
        fetch_subnets_live,
        fetch_subnet_pool_history,
        fetch_tao_history,
        
        # OHLC operations
        fetch_subnet_ohlc,
        fetch_subnet_ohlc_last_hours,
        fetch_tao_ohlc,
        fetch_tao_ohlc_last_hours,
        
        # CSV exports
        save_subnet_ohlc_csv,
        save_subnet_ohlc_last_hours_csv,
        save_multi_subnet_pool_history_csv,
        save_multi_subnet_ohlc_last_hours_csv,
        save_subnets_live_snapshot,
        save_tao_history_csv,
        save_tao_ohlc_csv,
        
        # Database operations
        upsert_subnet_ohlc_last_hours_to_db,
        upsert_multi_subnet_ohlc_last_hours_to_db,
        upsert_subnet_ohlc_window_to_db,
        upsert_subnet_ohlc_natural_time_to_db,
        handle_ohlc_request,
        
        # Quotes and API management
        calculate_stake_quote,
        calculate_unstake_quote,
        get_api_rate_metrics,
        configure_api_rate_limits,
        probe_api_limits,
        
        # === BACKEND SERVICE ROUTES ===
        ohlc_run_now_tool,
        ohlc_backfill_tool,
        ohlc_backfill_preset_tool,
        ohlc_list_presets_tool,
        discord_send_file_tool,
        server_health_tool,
        server_health_checklist_tool,
        server_status_tool,
        
        # === PORTFOLIO & STAKING ===
        # Portfolio & balances
        get_portfolio_status,
        btcli_stake_list,
        btcli_wallet_balance,
        # Direct staking ops
        btcli_stake_add,
        btcli_stake_remove,
        # Identifier-aware helpers and batch ops
        stake_add_by_identifier,
        stake_remove_by_identifier,
        batch_stake_operations,
        batch_stake_add,
        batch_stake_remove,
        validate_batch_risk_limits,
        auto_rebalance_portfolio,
        get_risk_config,
        update_risk_config,
        
        # === STRATEGY & ANALYSIS ===
        generate_investment_strategy_tool,
        save_strategy,
        load_strategy,
        list_available_strategies,
        evaluate_strategy_performance,
        load_analysis_summary,
        discover_analysis_files,
        
        load_csv_data,
        describe_dataset,
        correlation_analysis,
        time_series_analysis,
        comparative_analysis,
        outlier_detection,
        export_analysis_results,
        
        # === DECISION & RISK ===
        evaluate_investment_opportunity,
        generate_decision_report,
        validate_decision_criteria,
        execute_investment_decision,
        assess_portfolio_risk,
        calculate_risk_metrics,
        generate_risk_report,
        
        # === DATABASE & REGISTRY ===
        upsert_subnet_rows,
        get_subnet_registry,
        get_subnet_by_netuid,
        get_subnet_name_map,
        refresh_subnet_registry_from_live,
        execute_sql_query,
        get_table_schema,
        backup_database,
        
        # === UTILITIES ===
        discover_available_files,
        smart_file_selector,
        parse_time_window,
    ]

    # Some tools have docstrings that confuse the schema generator. Pre-validate
    # each tool and skip ones that fail conversion to avoid hard crashes.
    good_tools = []
    skipped = []
    for t in tools:
        try:
            # Attempt conversion; if it raises, we skip this tool
            convert_to_openai_tool(t)
            good_tools.append(t)
        except Exception as e:
            try:
                name = getattr(t, 'name', None) or getattr(t, '__name__', str(t))
            except Exception:
                name = str(t)
            unified_logger.warning(f"Skipping tool due to schema conversion error: {name}: {e}")
            skipped.append(name)

    if skipped:
        unified_logger.info(f"Enabled {len(good_tools)} tools; skipped {len(skipped)} tools: {skipped[:10]}")

    # Bind tools without 'strict' to avoid incompatibility with certain ollama client versions
    model_with_tools = llm.bind_tools(good_tools)

    def call_model(state: UnifiedBittensorState):
        messages: List[Dict[str, Any]] = (
            [{"role": "system", "content": get_unified_system_prompt()}] + state["messages"]
        )
        unified_logger.info("Unified Bittensor Agent processing request")
        # Compatibility fallback: route common requests to tools directly if LLM tool-calls fail
        def _safe_tool_invoke(tool, kwargs: Dict[str, Any] | None = None):
            try:
                if hasattr(tool, 'invoke'):
                    return tool.invoke(kwargs or {})
                if kwargs:
                    return tool(**kwargs)
                return tool()
            except Exception as e:
                return {"success": False, "error": str(e)}

        def _fallback_router(user_text: str) -> str:
            t = (user_text or "").strip().lower()
            if any(k in t for k in ["live", "price", "prices"]) and any(k in t for k in ["subnet", "subnets", "market"]):
                res = _safe_tool_invoke(fetch_subnets_live)
                if isinstance(res, dict) and res.get("success") is False:
                    return f"Failed to fetch live subnets: {res.get('error')}"
                try:
                    rows = res if isinstance(res, list) else res.get("rows") or res.get("data") or []
                    top = rows[:15]
                    lines = ["Live subnets (top 15):"]
                    for r in top:
                        if not isinstance(r, dict):
                            continue
                        netuid = r.get('netuid')
                        price = r.get('price_tao_per_alpha')
                        if netuid is not None and price is not None:
                            lines.append(f"- subnet {netuid}: {float(price):.6f} TAO/α")
                    if len(lines) == 1:
                        return "Fetched live data but no price fields were found."
                    return "\n".join(lines)
                except Exception:
                    return "Fetched live subnet data. Use 'save_subnets_live_snapshot' to export CSV."
            if any(k in t for k in ["portfolio", "stake list", "stakes", "positions"]):
                res = _safe_tool_invoke(get_portfolio_status, {"include_risk_metrics": False, "include_performance": False})
                if isinstance(res, dict) and res.get("success"):
                    p = (((res.get("data") or {}).get("portfolio")) or (res.get("portfolio"))) or {}
                    staked = (p or {}).get("staked_amount")
                    free = (p or {}).get("free_balance")
                    count = len((p or {}).get("positions", []))
                    return f"Portfolio: {staked} TAO staked across {count} positions; free balance {free} TAO."
                res2 = _safe_tool_invoke(btcli_stake_list)
                if isinstance(res2, dict) and 'stake_info' in res2:
                    total = 0.0
                    for _, stakes in (res2.get('stake_info') or {}).items():
                        for s in stakes or []:
                            try:
                                total += float(s.get('value') or 0.0)
                            except Exception:
                                pass
                    return f"Stake positions loaded. Estimated total TAO value: {total:.3f}."
                return f"Failed to get portfolio."
            if "tao" in t and any(k in t for k in ["history", "ohlc", "price"]):
                res = _safe_tool_invoke(fetch_tao_history)
                if isinstance(res, dict) and res.get("success"):
                    return f"Fetched TAO history: {len(res.get('data', []))} points."
                return "Fetched TAO price history."
            return (
                "I'm in compatibility mode. Try: 'fetch live subnet prices', 'check portfolio', or run ./run_unified_agent.sh."
            )

        try:
            resp = model_with_tools.invoke(messages)
        except TypeError as e:
            if 'strict' in str(e):
                user_text = state["messages"][-1].get("content", "")
                fallback_text = _fallback_router(user_text)
                try:
                    from langchain_core.messages import AIMessage as _AIM
                    return {"messages": [_AIM(content=fallback_text)]}
                except Exception:
                    return {"messages": [{"role": "assistant", "content": fallback_text}]}
            raise
        
        # Log tool calls for debugging
        try:
            if hasattr(resp, 'tool_calls') and resp.tool_calls:
                for tc in resp.tool_calls:
                    tname = tc.get('name')
                    targs = tc.get('args')
                    unified_logger.info(f"Tool: {tname}")
                    unified_logger.debug(f"Args: {targs}")
        except Exception:
            pass
            
        return {"messages": [resp]}

    def should_continue(state: UnifiedBittensorState):
        last = state["messages"][-1]
        if isinstance(last, AIMessage) and last.tool_calls:
            return "tools"
        return "end"

    graph = StateGraph(UnifiedBittensorState)
    graph.add_node("model", call_model)
    graph.add_node("tools", ToolNode(good_tools))
    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", should_continue, {"tools": "tools", "end": END})
    graph.add_edge("tools", "model")
    
    return graph.compile()


def run_unified_cli():
    """Interactive CLI for the unified agent."""
    try:
        from config.loader import load_config
        cfg = load_config()
    except Exception:
        cfg = {}
    
    # Setup environment
    try:
        generic_db = (cfg.get('database') or {}).get('generic_db_path') or os.getenv('GENERIC_DB_PATH') or 'data/system.db'
        os.environ['GENERIC_DB_PATH'] = generic_db
    except Exception:
        generic_db = os.getenv('GENERIC_DB_PATH') or 'data/system.db'

    agent = build_unified_bittensor_agent()
    state: UnifiedBittensorState = {"messages": []}
    
    # Display startup info
    app_env = os.getenv('APP_ENV', 'development')
    ohlc_db = (cfg.get('database') or {}).get('ohlc_db_path') if isinstance(cfg.get('database'), dict) else None
    data_root = (cfg.get('data') or {}).get('host_dir') if isinstance(cfg.get('data'), dict) else None
    
    print("🚀 Unified Bittensor Agent - Complete TAO/Subnet Management System")
    print("Type 'exit' to quit, 'tools' to list capabilities, 'help' for examples.\n")
    print("📋 Configuration:")
    print(f"- Environment: {app_env}")
    print(f"- Database: {generic_db}")
    if ohlc_db:
        print(f"- OHLC DB: {ohlc_db}")
    if data_root:
        print(f"- Data Directory: {data_root}")
    print("")
    
    while True:
        try:
            user = input("🤖 You: ")
        except (EOFError, KeyboardInterrupt):
            print("\n👋 Goodbye!")
            break
            
        if user.strip().lower() in {"exit", "quit", "bye"}:
            print("👋 Goodbye!")
            break
            
        # Handle utility commands
        txt = user.strip().lower()
        if txt in {"tools", "list tools", "capabilities"}:
            _print_unified_tools_list()
            # Also show which tools are actually bindable right now
            try:
                summary = get_unified_toolset_summary()
                print(f"Included tools: {summary['included_count']} of {summary['total_count']}")
                for n in sorted(summary['included_names']):
                    print(f"- {n}")
                if summary['skipped_names']:
                    print("\nSkipped tools (schema issues):")
                    for n in sorted(summary['skipped_names']):
                        print(f"- {n}")
                print("")
            except Exception:
                pass
            continue
            
        if txt in {"help", "examples"}:
            print("💡 **Example Commands:**")
            print("• 'fetch live data for all subnets'")
            print("• 'get my portfolio status'")
            print("• 'generate investment strategy for 1000 TAO'")
            print("• 'get OHLC data for subnet 83 last 24 hours'")
            print("• 'analyze correlation between top 5 subnets'")
            print("• 'assess portfolio risk'")
            print("• 'stake 100 TAO on subnet 121'")
            print("• 'export subnet data to CSV'")
            print("")
            continue
            
        if txt in {"config", "show config"}:
            print("⚙️ **Current Configuration:**")
            print(f"Environment: {app_env}")
            print(f"Database: {os.getenv('GENERIC_DB_PATH')}")
            if ohlc_db:
                print(f"OHLC DB: {ohlc_db}")
            if data_root:
                print(f"Data Root: {data_root}")
            print("")
            continue

        # Fast-path: natural OHLC requests (sync by default for immediate feedback)
        try:
            if any(k in txt for k in ["ohlc", "backfill", "upsert ohlc", "candles"]):
                from tools.tools_subnet import handle_ohlc_request as _ohlc_req
                # handle_ohlc_request is a LangChain tool (@tool). Use .invoke with a dict
                # to avoid BaseTool.__call__ keyword-arg mismatches.
                res = _ohlc_req.invoke({"request": user, "async_op": False}) if hasattr(_ohlc_req, 'invoke') else _ohlc_req(request=user, async_op=False)
                if isinstance(res, dict):
                    if res.get("success") and res.get("inserted") is not None:
                        print(f"✅ OHLC upsert completed: inserted {res.get('inserted')} rows into {res.get('table')}\n")
                    elif res.get("success") and res.get("task_id"):
                        print(f"🟡 Background OHLC task started: {res.get('task_id')} (results in data/background_tasks/)\n")
                    else:
                        # Provide structured feedback
                        msg = res.get("message") or ("OK" if res.get("success") else (res.get("error") or "failed"))
                        print(f"ℹ️ OHLC request: {msg}\n")
                else:
                    print("ℹ️ OHLC request processed.\n")
                continue
        except Exception as e:
            print(f"❌ OHLC handling error: {e}\n")
            # Fall through to LLM

        if txt.startswith("log "):
            level = txt.split()[1].upper()
            try:
                unified_logger.setLevel(level)
                print(f"✅ Log level set to {level}\n")
            except Exception:
                print("❌ Invalid log level. Use: DEBUG, INFO, WARNING, ERROR\n")
            continue
        
        # Process with agent
        try:
            result = agent.invoke({"messages": state["messages"] + [{"role": "user", "content": user}]})
            msg = result.get("messages", [])[-1]
            content = getattr(msg, 'content', str(msg))
            print(f"🤖 Assistant: {content}\n")
            log_agent_interaction(user, content, [])
            state["messages"] = result.get("messages", [])
        except Exception as e:
            print(f"❌ Error: {e}\n")
            log_agent_interaction(user, f"Error: {e}", [])


if __name__ == "__main__":
    run_unified_cli()
