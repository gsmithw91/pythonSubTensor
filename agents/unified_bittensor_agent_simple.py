#!/usr/bin/env python3
"""
Simplified Unified Bittensor Agent

A streamlined version of the comprehensive Bittensor management agent
focusing on core working tools for TAO/subnet ecosystem management.
"""

import os
import sys
from typing import Dict, Any, List, Optional, TypedDict
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

# Import Ollama LLM
try:
    from langchain_ollama import ChatOllama
except ImportError:
    from langchain_community.chat_models import ChatOllama

def get_ollama_llm(agent_name='unified_agent', temperature=0.0):
    """Get Ollama LLM instance."""
    return ChatOllama(
        model="gpt-oss:20b",
        temperature=temperature,
        base_url="http://localhost:11434"
    )

# Try to import LangGraph components
try:
    from langgraph.graph import StateGraph, START, END
    from langgraph.prebuilt import ToolNode
    from langchain_core.messages import BaseMessage, AIMessage
    from langgraph.graph.message import add_messages
    _IMPORT_ERROR = None
except ImportError as e:
    _IMPORT_ERROR = e
    StateGraph = None
    START = END = None
    ToolNode = None
    BaseMessage = AIMessage = object
    def add_messages(x):
        return x

# === CORE WORKING TOOLS ===
from tools.tools_subnet import (
    fetch_subnets_live,
    fetch_subnet_ohlc_last_hours,
    save_subnets_live_snapshot,
    calculate_stake_quote,
    get_api_rate_metrics,
)

from tools.tools_tao import (
    fetch_tao_history,
    save_tao_history_csv,
)

from tools.tools_btcli import (
    btcli_stake_add,
    btcli_stake_remove,
    btcli_stake_list,
    btcli_wallet_balance
)

from tools.tools_strategy import (
    generate_investment_strategy,
    save_strategy,
    load_strategy,
    list_available_strategies,
)

from tools.tools_file_resolver import (
    resolve_file_reference,
    list_files_by_type
)

# State definition
class UnifiedState(TypedDict):
    messages: List[BaseMessage]
    workflow_context: Optional[Dict[str, Any]]
    active_workflow_id: Optional[str]
    execution_history: List[Dict[str, Any]]

SYSTEM_PROMPT = """You are the Unified Bittensor Agent - a comprehensive AI assistant for TAO and subnet ecosystem management.

CORE CAPABILITIES:
**Data Collection (5 tools)**
- fetch_subnets_live() - Real-time subnet data
- fetch_subnet_ohlc_last_hours() - Historical OHLC data  
- save_subnets_live_snapshot() - CSV exports
- fetch_tao_history() - TAO price history
- save_tao_history_csv() - TAO data exports

**Portfolio & Staking (4 tools)**
- stake_add() - Add stake to subnets
- stake_remove() - Remove stake from subnets
- stake_list() - View current stakes
- get_balance() - Check wallet balance

**Strategy & Analysis (4 tools)**
- generate_investment_strategy() - Create investment strategies
- save_strategy() - Save strategies to file
- load_strategy() - Load existing strategies
- list_available_strategies() - View available strategies

**Utilities (3 tools)**
- discover_available_files() - Find data files
- smart_file_selector() - Select relevant files
- calculate_stake_quote() - Calculate staking quotes

USAGE PATTERNS:
- For live data: Use fetch_subnets_live(), fetch_tao_history()
- For portfolio: Use stake_list() to check, stake_add()/stake_remove() to modify
- For strategy: Use generate_investment_strategy() → save_strategy()
- For analysis: Use discover_available_files() → load relevant data

RESPONSE STYLE:
- Be direct and actionable
- Show concrete results (amounts, file paths, row counts)
- Provide clear next steps
- Handle errors gracefully

Execute operations efficiently and provide comprehensive insights for the Bittensor ecosystem."""

def build_unified_bittensor_agent():
    """Build the simplified unified agent with core working tools."""
    if StateGraph is None:
        raise RuntimeError(
            "LangGraph/LangChain not installed. Install: pip install langgraph langchain-core langchain-ollama"
        ) from _IMPORT_ERROR

    llm = get_ollama_llm(agent_name='unified_bittensor_agent_simple', temperature=0.0)

    # Core working tools only
    tools = [
        # Data collection
        fetch_subnets_live,
        fetch_subnet_ohlc_last_hours,
        save_subnets_live_snapshot,
        fetch_tao_history,
        save_tao_history_csv,
        
        # Portfolio & staking
        btcli_stake_add,
        btcli_stake_remove,
        btcli_stake_list,
        btcli_wallet_balance,
        
        # Strategy
        generate_investment_strategy,
        save_strategy,
        load_strategy,
        list_available_strategies,
        
        # Utilities
        resolve_file_reference,
        list_files_by_type,
        calculate_stake_quote,
        get_api_rate_metrics,
    ]

    model_with_tools = llm.bind_tools(tools)

    def call_model(state: UnifiedState):
        messages = state["messages"]
        if not messages or messages[-1].content.strip() in ["", "help", "?"]:
            # Provide help if no input or help requested
            help_msg = AIMessage(content="""🚀 **Unified Bittensor Agent - Core Tools**

**Available Commands:**
- `list tools` - Show all available tools
- `fetch live data` - Get current subnet data
- `check portfolio` - View current stakes and balance
- `generate strategy` - Create investment strategy
- `help` - Show this help

**Example Queries:**
- "Get live data for all subnets"
- "Show my current portfolio status"
- "Generate a balanced investment strategy"
- "Find available data files"

Ready to help with TAO and subnet management!""")
            return {"messages": [help_msg]}
        
        response = model_with_tools.invoke(messages)
        return {"messages": [response]}

    def call_tools(state: UnifiedState):
        messages = state["messages"]
        last_message = messages[-1]
        tool_calls = last_message.tool_calls
        
        if not tool_calls:
            return {"messages": []}
        
        tool_node = ToolNode(tools)
        return tool_node.invoke(state)

    # Build the graph
    workflow = StateGraph(UnifiedState)
    workflow.add_node("agent", call_model)
    workflow.add_node("tools", call_tools)
    
    workflow.add_edge(START, "agent")
    workflow.add_conditional_edges(
        "agent",
        lambda x: "tools" if x["messages"][-1].tool_calls else END
    )
    workflow.add_edge("tools", "agent")
    
    return workflow.compile()

def run_unified_cli():
    """Interactive CLI for the unified agent."""
    print("🚀 Unified Bittensor Agent (Simplified)")
    print("=" * 50)
    
    try:
        agent = build_unified_bittensor_agent()
        print("✅ Agent initialized successfully")
        print("\nType 'help' for commands, 'quit' to exit")
        print("-" * 50)
        
        while True:
            try:
                user_input = input("\n🤖 > ").strip()
                
                if user_input.lower() in ['quit', 'exit', 'q']:
                    print("👋 Goodbye!")
                    break
                
                if user_input.lower() == 'list tools':
                    print("\n📋 **Available Tools:**")
                    tools = [
                        "fetch_subnets_live", "fetch_subnet_ohlc_last_hours", 
                        "save_subnets_live_snapshot", "fetch_tao_history",
                        "stake_add", "stake_remove", "stake_list", "get_balance",
                        "generate_investment_strategy", "save_strategy", 
                        "discover_available_files", "calculate_stake_quote"
                    ]
                    for i, tool in enumerate(tools, 1):
                        print(f"  {i:2d}. {tool}")
                    continue
                
                if not user_input:
                    continue
                
                # Process with agent
                result = agent.invoke({
                    "messages": [{"role": "user", "content": user_input}],
                    "workflow_context": None,
                    "active_workflow_id": None,
                    "execution_history": []
                })
                
                # Display response
                if result and "messages" in result:
                    last_msg = result["messages"][-1]
                    if hasattr(last_msg, 'content'):
                        print(f"\n{last_msg.content}")
                    else:
                        print(f"\n{last_msg}")
                
            except KeyboardInterrupt:
                print("\n👋 Goodbye!")
                break
            except Exception as e:
                print(f"\n❌ Error: {e}")
                print("Try 'help' for available commands")
    
    except Exception as e:
        print(f"❌ Failed to initialize agent: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    sys.exit(run_unified_cli())
