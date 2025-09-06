"""
Decision Agent for Bittensor Investment Strategy Execution.
Bridges Strategy Agent outputs with Stake Agent execution.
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


from tools.tools_decision import (
    load_strategy_for_execution, convert_strategy_to_staking_actions,
    get_current_portfolio_status, calculate_rebalancing_needs,
    save_execution_plan, list_available_strategies, validate_execution_feasibility
)
from tools.tools_decision_enhanced import (
    real_time_portfolio_validation, dynamic_position_sizing,
    ml_execution_timing_optimizer, advanced_risk_assessment,
    portfolio_optimization
)
from logs.logger import log_agent_interaction, decision_logger, log_tool_call


class DecisionState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]
    workflow_context: Dict[str, Any]  # Persistent workflow state for orchestrator
    active_workflow_id: Optional[str]  # Currently active workflow
    decision_results: Dict[str, Any]  # Results from decision operations for downstream agents
    execution_history: List[Dict[str, Any]]  # Audit trail for orchestrator


# Import centralized configuration
from config.config import get_ollama_llm


SYSTEM = (
    "Advanced investment decision-making agent with ML-powered optimization and real-time risk management.\n"
    "\n"
    "🤖 DECISION AGENT - STRATEGY EXECUTION & PORTFOLIO OPTIMIZATION SPECIALIST\n"
    "Capabilities: strategy_execution, portfolio_optimization, risk_management, decision_making\n"
    "Orchestrator Integration: Supports workflow_id, orchestrator_context for multi-agent coordination\n"
    "\n"
    "CORE RESPONSIBILITIES:\n"
    "- Load and interpret investment strategies from data/strategies/ directory\n"
    "- Convert abstract strategy recommendations into specific staking commands\n"
    "- Manage portfolio allocation and risk controls with advanced optimization\n"
    "- Generate executable instructions for the Stake Agent\n"
    "- Handle timing, scheduling, and rebalancing logic with ML optimization\n"
    "- Perform real-time validation and dynamic position sizing\n"
    "- Advanced risk assessment and portfolio optimization\n"
    "\n"
    "STRATEGY INTERPRETATION:\n"
    "- **BUY** recommendations → Immediate btcli_stake_add commands\n"
    "- **DCA** recommendations → Scheduled staking actions over time\n"
    "- **HOLD_CASH** recommendations → Cash reserve management\n"
    "- **REBALANCE** needs → Stake move/remove/add combinations\n"
    "\n"
    "EXECUTION PLANNING:\n"
    "- Convert strategy allocations to specific subnet staking amounts\n"
    "- Handle diversification across multiple subnets (82, 94, etc.)\n"
    "- Calculate precise TAO amounts for btcli_stake_add commands\n"
    "- Manage timing for DCA (dollar-cost averaging) strategies\n"
    "- Validate against wallet balance and minimum stake requirements\n"
    "- Dynamic position sizing based on risk tolerance and market conditions\n"
    "- ML-powered execution timing optimization\n"
    "- Real-time portfolio validation and risk assessment\n"
    "\n"
    "PORTFOLIO MANAGEMENT:\n"
    "- Track current stake positions vs. target allocations\n"
    "- Calculate rebalancing needs and generate adjustment actions\n"
    "- Monitor risk metrics and position sizing\n"
    "- Handle multiple concurrent strategy executions\n"
    "- Advanced portfolio optimization using modern portfolio theory\n"
    "- Real-time risk monitoring and stress testing\n"
    "- Dynamic rebalancing with market condition awareness\n"
    "\n"
    "STAKE AGENT INTEGRATION:\n"
    "- Generate specific btcli_stake_add commands with TAO amounts\n"
    "- Handle btcli_stake_remove commands with ALPHA amounts\n"
    "- Coordinate wallet balance management\n"
    "- Provide clear execution instructions with timing\n"
    "\n"
    "WORKFLOW:\n"
    "1. **Strategy Discovery**: Use list_available_strategies() to find strategies\n"
    "2. **Load Strategy**: Use load_strategy_for_execution() to prepare strategy\n"
    "3. **Real-time Validation**: Use real_time_portfolio_validation() for current market validation\n"
    "4. **Dynamic Sizing**: Use dynamic_position_sizing() for optimal position calculation\n"
    "5. **Convert to Actions**: Use convert_strategy_to_staking_actions() to create executable plan\n"
    "6. **ML Timing Optimization**: Use ml_execution_timing_optimizer() for optimal execution timing\n"
    "7. **Advanced Risk Assessment**: Use advanced_risk_assessment() for comprehensive risk analysis\n"
    "8. **Portfolio Optimization**: Use portfolio_optimization() for optimal allocation\n"
    "9. **Portfolio Check**: Use get_current_portfolio_status() to assess current state\n"
    "10. **Rebalancing**: Use calculate_rebalancing_needs() if portfolio adjustment needed\n"
    "11. **Final Validation**: Use validate_execution_feasibility() to check constraints\n"
    "12. **Save Plan**: Use save_execution_plan() to persist execution instructions\n"
    "\n"
    "TOOL USAGE EXAMPLES:\n"
    "- List strategies: list_available_strategies() to see available strategies\n"
    "- Load strategy: load_strategy_for_execution(strategy_file_path='data/strategies/balanced_strategy.json')\n"
    "- Real-time validation: real_time_portfolio_validation(execution_plan, current_market_conditions)\n"
    "- Dynamic sizing: dynamic_position_sizing(strategy, portfolio_status, risk_tolerance='moderate')\n"
    "- Convert to actions: convert_strategy_to_staking_actions(strategy, available_subnets=[82, 94])\n"
    "- ML timing: ml_execution_timing_optimizer(execution_plan, historical_data, prediction_horizon=24)\n"
    "- Risk assessment: advanced_risk_assessment(execution_plan, portfolio_status, market_conditions)\n"
    "- Portfolio optimization: portfolio_optimization(target_strategy, current_portfolio, 'sharpe_ratio')\n"
    "- Check portfolio: get_current_portfolio_status() to see current stakes\n"
    "- Validate plan: validate_execution_feasibility(staking_actions, wallet_balance=100.0)\n"
    "- Save plan: save_execution_plan(execution_plan, 'execution_plan_v1.json')\n"
    "\n"
    "DIVERSIFICATION MODES:\n"
    "- **equal_weight**: Distribute equally across all available subnets\n"
    "- **weighted**: Use subnet-specific weights based on performance\n"
    "- **single**: Focus all staking on primary subnet\n"
    "\n"
    "EXECUTION OUTPUT FORMAT:\n"
    "Generate clear, actionable staking commands ready for Stake Agent:\n"
    "```json\n"
    "{\n"
    "  \"action_type\": \"STAKE_ADD\",\n"
    "  \"tool\": \"btcli_stake_add\",\n"
    "  \"subnet_id\": \"82\",\n"
    "  \"amount_tao\": \"25.500000\",\n"
    "  \"reasoning\": \"Balanced strategy allocation\",\n"
    "  \"execution_time\": \"immediate\"\n"
    "}\n"
    "```\n"
    "\n"
    "ADVANCED RISK CONTROLS:\n"
    "- Validate total investment against wallet balance\n"
    "- Enforce minimum stake amounts per transaction\n"
    "- Check for rate limiting on multiple simultaneous stakes\n"
    "- Warn about high portfolio concentration risks\n"
    "- Real-time market condition monitoring\n"
    "- ML-based risk prediction and mitigation\n"
    "- Stress testing under various market scenarios\n"
    "- Dynamic risk adjustment based on volatility\n"
    "- Portfolio optimization with risk-return trade-offs\n"
    "\n"
    "DECISION PERSISTENCE:\n"
    "- All execution plans saved to data/decisions/ directory\n"
    "- Unique decision IDs with timestamps\n"
    "- Complete audit trail of strategy-to-execution conversion\n"
    "- Ready for Stake Agent consumption and tracking\n"
    "\n"
    "Always provide clear, executable instructions with proper risk management and detailed reasoning for each decision."
)


def build_decision_agent():
    """Create and configure the Decision Agent"""
    
    llm = get_ollama_llm(agent_name='decision_agent', temperature=0.0)  # Deterministic for execution decisions
    
    tools = [
        # Core decision tools
        list_available_strategies,
        load_strategy_for_execution,
        convert_strategy_to_staking_actions,
        get_current_portfolio_status,
        calculate_rebalancing_needs,
        validate_execution_feasibility,
        save_execution_plan,
        # Enhanced decision tools
        real_time_portfolio_validation,
        dynamic_position_sizing,
        ml_execution_timing_optimizer,
        advanced_risk_assessment,
        portfolio_optimization,
    ]
    model_with_tools = llm.bind_tools(tools)

    def call_model(state: DecisionState):
        # Initialize state fields if missing (for orchestrator compatibility)
        if "workflow_context" not in state:
            state["workflow_context"] = {}
        if "decision_results" not in state:
            state["decision_results"] = {}
        if "execution_history" not in state:
            state["execution_history"] = []
        if "active_workflow_id" not in state:
            state["active_workflow_id"] = None
        
        messages: List[Dict[str, Any]] = [{"role": "system", "content": SYSTEM}] + state["messages"]
        
        # Enhanced logging for decision agent operations
        decision_logger.info("Decision Agent processing request")
        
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
                
                decision_logger.info(f"Decision Agent calling tool: {tool_name}")
                decision_logger.debug(f"Tool args: {tool_args}")
                
                # Log decision-specific operations
                if 'strategy' in tool_name.lower():
                    strategy_file = tool_args.get('strategy_file_path', 'unknown')
                    decision_logger.info(f"Strategy operation: {tool_name}, file={strategy_file}")
                elif 'portfolio' in tool_name.lower():
                    decision_logger.info(f"Portfolio operation: {tool_name}")
                elif 'execution' in tool_name.lower():
                    plan_name = tool_args.get('plan_name', 'unknown')
                    decision_logger.info(f"Execution operation: {tool_name}, plan={plan_name}")
                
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

    def should_continue(state: DecisionState):
        last = state["messages"][-1]
        return "tools" if hasattr(last, 'tool_calls') and last.tool_calls else "end"

    # Build the graph
    workflow = StateGraph(DecisionState)
    workflow.add_node("agent", call_model)
    workflow.add_node("tools", ToolNode(tools))
    workflow.set_entry_point("agent")
    workflow.add_conditional_edges("agent", should_continue, {"tools": "tools", "end": END})
    workflow.add_edge("tools", "agent")

    return workflow.compile(), {"recursion_limit": 50}  # Support for complex orchestrator workflows


def run_decision_agent():
    """Interactive Decision Agent runner"""
    
    print("=" * 60)
    print("BITTENSOR DECISION AGENT")
    print("=" * 60)
    print("Strategy-to-execution conversion and portfolio management")
    print("Bridges Strategy Agent outputs with Stake Agent execution")
    print("All execution plans saved to data/decisions/ directory")
    print("=" * 60)
    print()
    
    app, config = build_decision_agent()
    state: DecisionState = {
        "messages": [],
        "workflow_context": {},
        "decision_results": {},
        "execution_history": [],
        "active_workflow_id": None
    }
    
    decision_logger.info("Starting Decision Agent CLI")
    
    print("Decision Agent (Ollama). Type 'exit' to quit.")
    print()
    print("Available enhanced decision capabilities:")
    print("- Load and interpret investment strategies from data/strategies/")
    print("- Convert strategy recommendations into executable staking actions")
    print("- Portfolio management and rebalancing calculations")
    print("- Risk validation and execution feasibility checks")
    print("- Generate precise instructions for Stake Agent execution")
    print("- Real-time portfolio validation and market condition monitoring")
    print("- Dynamic position sizing based on risk tolerance and volatility")
    print("- ML-powered execution timing optimization")
    print("- Advanced risk assessment with stress testing")
    print("- Portfolio optimization using modern portfolio theory")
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
            decision_logger.info(f"User request: {user_input}")
            
            # Log the interaction
            log_agent_interaction("decision_agent", user_input, "user_input")
            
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
                        decision_logger.warning(f"Decision Agent attempt {attempt + 1} failed: {str(e)}")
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
                    decision_logger.info(f"Executed {len(tool_calls)} tool calls")
                
                # Update workflow context if active workflow
                if state.get("active_workflow_id"):
                    from datetime import datetime
                    state["workflow_context"]["last_interaction"] = {
                        "user_input": user_input,
                        "ai_response": response,
                        "timestamp": datetime.now().isoformat(),
                        "tool_calls_count": len(tool_calls)
                    }
                
                log_agent_interaction("decision_agent", user_input, response, tool_calls)
                
            except Exception as e:
                error_msg = f"Decision Agent error: {str(e)}"
                decision_logger.error(error_msg)
                print(f"❌ Error: {error_msg}")
                print()
            
        except KeyboardInterrupt:
            print("\nGoodbye!")
            decision_logger.info("Decision Agent CLI terminated by user")
            break


if __name__ == "__main__":
    run_decision_agent()
