"""
Strategy Agent for Bittensor Investment Strategy Generation.
Consumes analysis outputs and generates actionable investment strategies.
"""

import os
from typing import Dict, List, Any, TypedDict, Annotated, Optional

# Handle LangChain imports with fallback for testing
try:
    from langchain_core.messages import BaseMessage, AIMessage
    from langgraph.graph import StateGraph, END
    from langgraph.prebuilt import ToolNode
    from langchain_ollama import ChatOllama
    
    def add_messages(left: List[BaseMessage], right: List[BaseMessage]) -> List[BaseMessage]:
        return left + right

except ImportError:
    print("Warning: LangChain not available. Using mock objects for testing.")
    BaseMessage = AIMessage = object  # type: ignore
    def add_messages(x):  # type: ignore
        return x


from tools.tools_strategy import (
    load_analysis_summary, generate_investment_strategy, save_strategy,
    load_strategy, list_available_strategies, evaluate_strategy_performance,
    discover_analysis_files, get_latest_analysis_summary,
    update_strategy_params, save_strategy_as
)
from tools.tools_strategy_automation import (
    select_and_execute_strategy, execute_strategy_now,
    create_conditional_strategy_alerts, list_strategy_executions
)
from tools.tools_strategy_enhanced import (
    backtest_strategy,
    track_strategy_performance,
    compare_strategies
)
from tools.tools_risk import (
    risk_compute_stats,
    risk_correlation_matrix,
    risk_dynamic_position_sizing,
    risk_portfolio_metrics,
    risk_stop_loss_levels,
)
from tools.tools_strategy_ml import (
    ml_predict_subnet_scores,
    ml_optimize_allocation,
)
from tools.tools_file_resolver import (
    resolve_file_reference, list_files_by_type, suggest_files_for_query
)
from tools.tools_services_client import (
    ohlc_run_now_tool,
    ohlc_backfill_tool,
    ohlc_backfill_preset_tool,
    ohlc_list_presets_tool,
)
from logs.logger import log_agent_interaction, strategy_logger, log_tool_call


class StrategyState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]
    workflow_context: Dict[str, Any]  # Persistent workflow state for orchestrator
    active_workflow_id: Optional[str]  # Currently active workflow
    strategy_results: Dict[str, Any]  # Results from strategy operations for downstream agents
    execution_history: List[Dict[str, Any]]  # Audit trail for orchestrator


# Import centralized configuration
from config.config import get_ollama_llm


SYSTEM = (
    "Advanced investment strategy advisor with backtesting, performance tracking, and ML capabilities for Bittensor subnet analysis.\n"
    "\n"
    "🧠 STRATEGY AGENT - INVESTMENT STRATEGY GENERATION & OPTIMIZATION SPECIALIST\n"
    "Capabilities: strategy_generation, backtesting, performance_tracking, risk_assessment, portfolio_optimization\n"
    "Orchestrator Integration: Supports workflow_id, orchestrator_context for multi-agent coordination\n"
    "\n"
    "CORE CAPABILITIES:\n"
    "1. **Strategy Generation**: Create sophisticated investment strategies from analysis\n"
    "2. **Backtesting**: Historical performance validation with comprehensive metrics\n"
    "3. **Performance Tracking**: Real-time strategy monitoring and optimization\n"
    "4. **Strategy Comparison**: Multi-strategy analysis and ranking\n"
    "5. **Risk Management**: Advanced risk assessment and position sizing\n"
    "6. **ML Integration**: Data-driven strategy enhancement (planned)\n"
    "\n"
    "ENHANCED STRATEGY TYPES:\n"
    "- **Conservative**: Low risk, stable returns, high cash reserves (20% max exposure)\n"
    "- **Balanced**: Moderate risk/return, diversified approach (50% max exposure)\n"
    "- **Aggressive**: High risk/return, maximum market exposure (80% max exposure)\n"
    "- **Momentum**: Trend-following with breakout detection and momentum indicators\n"
    "- **Contrarian**: Mean reversion with statistical bounds and value opportunities\n"
    "\n"
    "BACKTESTING CAPABILITIES:\n"
    "- **backtest_strategy()**: Historical performance validation\n"
    "- Comprehensive metrics: total return, Sharpe ratio, max drawdown, win rate\n"
    "- Configurable date ranges and initial capital\n"
    "- Trade-by-trade analysis with entry/exit tracking\n"
    "- Performance comparison against buy-and-hold\n"
    "\n"
    "PERFORMANCE TRACKING:\n"
    "- **track_strategy_performance()**: Real-time monitoring\n"
    "- Integration with stake_agent portfolio status\n"
    "- Performance trend analysis and alerts\n"
    "- Automatic recommendations based on performance\n"
    "- Historical performance database maintenance\n"
    "\n"
    "STRATEGY COMPARISON:\n"
    "- **compare_strategies()**: Multi-strategy analysis\n"
    "- Ranking by multiple metrics (return, risk, consistency)\n"
    "- Best overall strategy identification\n"
    "- Performance attribution analysis\n"
    "\n"
    "ENHANCED WORKFLOW:\n"
    "1. **Discovery**: Use discover_analysis_files() or resolve_file_reference() for user-friendly file access\n"
    "2. **Analysis**: Use load_analysis_summary() to extract insights from 'latest analysis' or specific files\n"
    "3. **Generation**: Use generate_investment_strategy() with enhanced parameters\n"
    "4. **Backtesting**: Use backtest_strategy() for historical validation\n"
    "17. **Save Strategy Copy**: Use save_strategy_as() for creating strategy variants\n"
    "18. **Update Parameters**: Use update_strategy_params() for strategy modifications\n"
    "19. **Automated Execution**: Use select_and_execute_strategy() for immediate or conditional execution\n"
    "20. **Conditional Monitoring**: Use create_conditional_strategy_alerts() for alert-based execution\n"
    "21. **Execution Status**: Use list_strategy_executions() to monitor automated strategies\n"
    "7. **Optimization**: Iterate based on performance feedback\n"
    "\n"
    "USER-FRIENDLY FILE ACCESS:\n"
    "- Use resolve_file_reference() for natural language file requests like 'latest strategy', 'portfolio data'\n"
    "- Use list_files_by_type() to show available analysis files, strategies, or datasets\n"
    "- Use suggest_files_for_query() to recommend relevant files based on user intent\n"
    "\n"
    "RISK MANAGEMENT FRAMEWORK:\n"
    "- Position sizing based on volatility and correlation\n"
    "- Dynamic stop-loss and take-profit levels\n"
    "- Portfolio heat mapping and concentration limits\n"
    "- Drawdown protection and recovery strategies\n"
    "- Liquidity risk assessment and reserve management\n"
    "\n"
    "INTEGRATION WITH STAKE AGENT:\n"
    "- Strategies designed for stake_agent batch operations\n"
    "- Risk limits aligned with portfolio management controls\n"
    "- Real-time performance feedback loop\n"
    "- Automatic rebalancing trigger generation\n"
    "\n"
    "STRATEGY VALIDATION:\n"
    "- Historical backtesting before deployment\n"
    "- Out-of-sample testing and walk-forward analysis\n"
    "- Risk-adjusted return optimization\n"
    "- Stress testing under different market conditions\n"
    "\n"
    "EXECUTION PRIORITY:\n"
    "1. Comprehensive analysis and insight extraction\n"
    "2. Strategy generation with multiple alternatives\n"
    "3. Historical backtesting and validation\n"
    "4. Risk assessment and optimization\n"
    "5. Performance tracking and continuous improvement\n"
    "\n"
    "Always validate strategies through backtesting before deployment and maintain continuous performance monitoring."
)


def build_strategy_agent():
    """Build and configure the Enhanced Strategy Agent"""
    
    llm = get_ollama_llm(agent_name='strategy_agent', temperature=0.1)  # Slightly higher temperature for creative strategy generation
    
    tools = [
        # Enhanced strategy tools
        backtest_strategy,
        track_strategy_performance,
        compare_strategies,
        # Risk engine tools
        risk_compute_stats,
        risk_correlation_matrix,
        risk_dynamic_position_sizing,
        risk_portfolio_metrics,
        risk_stop_loss_levels,
        # ML tools
        ml_predict_subnet_scores,
        ml_optimize_allocation,
        # Quick returns for rapid ranking inputs
        __import__('tools.tools_returns_quick').tools_returns_quick.quick_returns_summary,
        # Core strategy tools
        discover_analysis_files,
        get_latest_analysis_summary,
        load_analysis_summary,
        generate_investment_strategy,
        save_strategy,
        update_strategy_params,
        save_strategy_as,
        load_strategy,
        list_available_strategies,
        evaluate_strategy_performance,
        # Strategy automation tools
        select_and_execute_strategy,
        execute_strategy_now,
        create_conditional_strategy_alerts,
        list_strategy_executions,
        # File resolver tools for user-friendly references
        resolve_file_reference,
        list_files_by_type,
        suggest_files_for_query,
        # Data refresh/backfill helpers (ensure fresh inputs for strategies)
        ohlc_run_now_tool,
        ohlc_backfill_tool,
        ohlc_backfill_preset_tool,
        ohlc_list_presets_tool,
    ]
    model_with_tools = llm.bind_tools(tools)

    def call_model(state: StrategyState):
        # Initialize state fields if missing (for orchestrator compatibility)
        if "workflow_context" not in state:
            state["workflow_context"] = {}
        if "strategy_results" not in state:
            state["strategy_results"] = {}
        if "execution_history" not in state:
            state["execution_history"] = []
        if "active_workflow_id" not in state:
            state["active_workflow_id"] = None
        
        messages: List[Dict[str, Any]] = [{"role": "system", "content": SYSTEM}] + state["messages"]
        
        # Enhanced logging for strategy agent operations
        strategy_logger.info("Strategy Agent processing request")
        
        # Add workflow context awareness to the system message if active workflow
        if state.get("active_workflow_id"):
            workflow_info = f"\nACTIVE WORKFLOW: {state['active_workflow_id']}\n"
            workflow_info += f"WORKFLOW CONTEXT: {state.get('workflow_context', {})}\n"
            messages[0]["content"] += workflow_info
        
        resp = model_with_tools.invoke(messages)
        
        # Enhanced tool call logging with workflow context
        if hasattr(resp, 'tool_calls') and resp.tool_calls:
            for tool_call in resp.tool_calls:
                tool_name = tool_call['name']
                tool_args = tool_call['args']
                
                strategy_logger.info(f"Strategy Agent calling tool: {tool_name}")
                strategy_logger.debug(f"Tool args: {tool_args}")
                
                # Log strategy-specific operations
                if 'strategy' in tool_name.lower():
                    strategy_type = tool_args.get('strategy_type', 'unknown')
                    strategy_logger.info(f"Strategy operation: {tool_name}, type={strategy_type}")
                elif 'analysis' in tool_name.lower():
                    analysis_file = tool_args.get('analysis_file', 'unknown')
                    strategy_logger.info(f"Analysis operation: {tool_name}, file={analysis_file}")
                elif 'backtest' in tool_name.lower():
                    strategy_file = tool_args.get('strategy_file', 'unknown')
                    strategy_logger.info(f"Backtest operation: {tool_name}, strategy={strategy_file}")
                
                # Track execution history for orchestrator
                if state.get("active_workflow_id"):
                    from datetime import datetime
                    execution_entry = {
                        "workflow_id": state["active_workflow_id"],
                        "tool_name": tool_name,
                        "tool_args": tool_args,
                        "timestamp": datetime.now().isoformat()
                    }
                    state["execution_history"].append(execution_entry)
        
        return {"messages": [resp]}

    def should_continue(state: StrategyState):
        last = state["messages"][-1]
        return "tools" if hasattr(last, 'tool_calls') and last.tool_calls else "end"

    # Build the graph
    workflow = StateGraph(StrategyState)
    workflow.add_node("agent", call_model)
    workflow.add_node("tools", ToolNode(tools))
    workflow.set_entry_point("agent")
    workflow.add_conditional_edges("agent", should_continue, {"tools": "tools", "end": END})
    workflow.add_edge("tools", "agent")

    return workflow.compile(), {"recursion_limit": 50}  # Support for complex orchestrator workflows


def run_strategy_agent():
    """Interactive Strategy Agent runner"""
    
    print("=" * 60)
    print("BITTENSOR STRATEGY AGENT")
    print("=" * 60)
    print("Investment strategy generation from analysis outputs")
    print("Supports multiple strategy types and risk profiles")
    print("All strategies saved to data/strategies/ directory")
    print("=" * 60)
    print()
    
    app, config = build_strategy_agent()
    state: StrategyState = {
        "messages": [],
        "workflow_context": {},
        "strategy_results": {},
        "execution_history": [],
        "active_workflow_id": None
    }
    
    strategy_logger.info("Starting Strategy Agent CLI")
    
    print("Strategy Agent (Ollama). Type 'exit' to quit.")
    print()
    print("Available strategy capabilities:")
    print("- Load analysis summaries and generate investment strategies")
    print("- Support for conservative, balanced, aggressive, momentum, and contrarian strategies")
    print("- Risk assessment and position sizing recommendations")
    print("- Strategy persistence and performance evaluation")
    print("- Integration with analysis outputs (charts and statistical summaries)")
    print()
    
    while True:
        try:
            user_input = input("You: ").strip()
            if user_input.lower() in ['exit', 'quit', 'bye']:
                print("Goodbye!")
                break
            
            if not user_input:
                continue
            
            # Log user request
            strategy_logger.info(f"User request: {user_input}")
            
            # Log the interaction
            log_agent_interaction("strategy_agent", user_input, "user_input")
            
            try:
                # Update state with user message
                state["messages"] = state.get("messages", []) + [{"role": "user", "content": user_input}]
                
                # Run the agent with retry logic for orchestrator reliability
                max_retries = 3
                for attempt in range(max_retries):
                    try:
                        result = app.invoke(state, config=config)
                        state = result  # Update state with results
                        break
                    except Exception as e:
                        strategy_logger.warning(f"Strategy Agent attempt {attempt + 1} failed: {str(e)}")
                        if attempt == max_retries - 1:
                            raise
                        continue
                
                # Get the final response
                if state.get("messages"):
                    final_message = state["messages"][-1]
                    if hasattr(final_message, 'content'):
                        response = final_message.content
                    else:
                        response = str(final_message)
                else:
                    response = "No response generated"
                
                print("Assistant:", response)
                print()
                
                # Enhanced interaction logging with tool tracking
                tool_calls = []
                if state.get("messages") and hasattr(state["messages"][-1], 'tool_calls') and state["messages"][-1].tool_calls:
                    tool_calls = [{"name": tc.get("name"), "args": tc.get("args")} for tc in state["messages"][-1].tool_calls]
                    strategy_logger.info(f"Executed {len(tool_calls)} tool calls")
                
                # Update workflow context if active workflow
                if state.get("active_workflow_id"):
                    from datetime import datetime
                    state["workflow_context"]["last_interaction"] = {
                        "user_input": user_input,
                        "ai_response": response,
                        "timestamp": datetime.now().isoformat(),
                        "tool_calls_count": len(tool_calls)
                    }
                
                log_agent_interaction("strategy_agent", user_input, response, tool_calls)
                
            except Exception as e:
                error_msg = f"Strategy Agent error: {str(e)}"
                strategy_logger.error(error_msg)
                print(f"❌ Error: {error_msg}")
                print()
            
        except KeyboardInterrupt:
            print("\nGoodbye!")
            strategy_logger.info("Strategy Agent CLI terminated by user")
            break


if __name__ == "__main__":
    run_strategy_agent()
