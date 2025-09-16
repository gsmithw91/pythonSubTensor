"""
Strategy Agent for Bittensor Investment Strategy Generation.
Consumes analysis outputs and generates actionable investment strategies.


Documentation: strategy_agent.md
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
    load_analysis_summary, _generate_investment_strategy_tool, save_strategy,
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
from config.logging_config import get_logger
from logs.logger import log_agent_interaction, log_tool_call
strategy_logger = get_logger("strategy_agent", extra={"agent": "strategy"})


class StrategyState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]
    workflow_context: Dict[str, Any]  # Persistent workflow state for orchestrator
    active_workflow_id: Optional[str]  # Currently active workflow
    strategy_results: Dict[str, Any]  # Results from strategy operations for downstream agents
    execution_history: List[Dict[str, Any]]  # Audit trail for orchestrator


# Import centralized configuration
from config.config import get_ollama_llm
from tools.agent_template_loader import get_system_template


SYSTEM = get_system_template('strategy_agent')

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
        _generate_investment_strategy_tool,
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
        # Keep the agent thin: provide the system prompt and delegate to tools
        messages: List[Dict[str, Any]] = [{"role": "system", "content": SYSTEM}] + state["messages"]
        strategy_logger.info("Strategy Agent processing request")
        resp = model_with_tools.invoke(messages)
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

    # Return compiled agent (single object) for orchestrator compatibility
    return workflow.compile()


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
    
    app = build_strategy_agent()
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
                        result = app.invoke(state)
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
