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
    generate_investment_strategy,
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

from logs.logger import log_agent_interaction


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

**Portfolio & Staking (8+ tools)**
- get_portfolio_status() - Current holdings and balances
- stake_add_exec(), stake_remove_exec() - Staking operations
- batch_stake_operations() - Multi-subnet operations
- calculate_portfolio_summary() - Portfolio analytics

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
    
    print("💰 **PORTFOLIO & STAKING** (8+ tools)")
    print("  Status: get_portfolio_status, get_stake_list")
    print("  Operations: stake_add_exec, stake_remove_exec")
    print("  Batch: batch_stake_operations")
    print("  Analysis: calculate_portfolio_summary\n")
    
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
        
        # === PORTFOLIO & STAKING ===
        get_portfolio_status,
        stake_add,
        stake_remove,
        batch_stake_operations,
        stake_list,
        get_balance,
        
        # === STRATEGY & ANALYSIS ===
        generate_investment_strategy,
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

    model_with_tools = llm.bind_tools(tools)

    def call_model(state: UnifiedBittensorState):
        messages: List[Dict[str, Any]] = (
            [{"role": "system", "content": get_unified_system_prompt()}] + state["messages"]
        )
        unified_logger.info("Unified Bittensor Agent processing request")
        resp = model_with_tools.invoke(messages)
        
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
    graph.add_node("tools", ToolNode(tools))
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
