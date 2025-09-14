"""
Decision Agent for Bittensor Investment Strategy Execution.
Bridges Strategy Agent outputs with Stake Agent execution.


Documentation: decision_agent.md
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
from config.logging_config import get_logger
from logs.logger import log_agent_interaction, log_tool_call
decision_logger = get_logger("decision_agent", extra={"agent": "decision"})


class DecisionState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]
    workflow_context: Dict[str, Any]  # Persistent workflow state for orchestrator
    active_workflow_id: Optional[str]  # Currently active workflow
    decision_results: Dict[str, Any]  # Results from decision operations for downstream agents
    execution_history: List[Dict[str, Any]]  # Audit trail for orchestrator


# Import centralized configuration
from config.config import get_ollama_llm
from tools.agent_template_loader import get_system_template


SYSTEM = get_system_template('decision_agent')

def build_decision_agent():
    """Build and configure the Enhanced Decision Agent"""
    
    llm = get_ollama_llm(agent_name='decision_agent', temperature=0.0)
    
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
        # Keep the agent thin: provide the system prompt and delegate to tools
        messages: List[Dict[str, Any]] = [{"role": "system", "content": SYSTEM}] + state["messages"]
        decision_logger.info("Decision Agent processing request")
        resp = model_with_tools.invoke(messages)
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

    # Return compiled agent (single object) to align with orchestrator expectations
    return workflow.compile()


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
    
    app = build_decision_agent()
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
                        result = app.invoke(state)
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
