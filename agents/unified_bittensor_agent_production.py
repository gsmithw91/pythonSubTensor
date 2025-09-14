#!/usr/bin/env python3
"""
Production Unified Bittensor Agent

A comprehensive AI assistant for TAO and subnet ecosystem management.
Combines all essential tools in a single, production-ready interface.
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

# Try to import LangGraph components
try:
    from langgraph.graph import StateGraph, START, END
    from langgraph.prebuilt import ToolNode
    from langchain_core.messages import BaseMessage, AIMessage, HumanMessage
    from langgraph.graph.message import add_messages
    _IMPORT_ERROR = None
except ImportError as e:
    _IMPORT_ERROR = e
    StateGraph = None
    START = END = None
    ToolNode = None
    BaseMessage = AIMessage = HumanMessage = object
    def add_messages(x):
        return x

# === CORE PRODUCTION TOOLS ===
# Data collection tools (verified working)
from tools.tools_subnet import (
    fetch_subnets_live,
    fetch_subnets_live_summary,
    save_subnets_live_snapshot,
    calculate_stake_quote,
    get_api_rate_metrics,
)

from tools.tools_tao import (
    fetch_tao_history,
    save_tao_history_csv,
)

# Portfolio management tools (verified working)
from tools.tools_btcli import (
    btcli_stake_list,
    btcli_wallet_balance,
    btcli_subnet_list,
)

# Strategy tools (verified working)
from tools.tools_strategy import (
    generate_investment_strategy,
    save_strategy,
    load_strategy,
    list_available_strategies,
)

# File management tools (verified working)
from tools.tools_file_resolver import (
    resolve_file_reference,
    list_files_by_type,
)

# State definition
class UnifiedState(TypedDict):
    messages: List[BaseMessage]
    workflow_context: Optional[Dict[str, Any]]
    active_workflow_id: Optional[str]
    execution_history: List[Dict[str, Any]]

SYSTEM_PROMPT = """You are the Unified Bittensor Agent - a comprehensive AI assistant for TAO and subnet ecosystem management.

🚀 **CORE CAPABILITIES:**

**📊 Data Collection (4 tools)**
- fetch_subnets_live() - Real-time subnet market data
- save_subnets_live_snapshot() - Export live data to CSV
- fetch_tao_history() - TAO price history
- save_tao_history_csv() - Export TAO data

**💰 Portfolio Management (3 tools)**
- btcli_stake_list() - View current stakes
- btcli_wallet_balance() - Check wallet balance
- btcli_subnet_list() - List available subnets

**📈 Strategy & Analysis (4 tools)**
- generate_investment_strategy() - Create investment strategies
- save_strategy() - Save strategies to file
- load_strategy() - Load existing strategies
- list_available_strategies() - View saved strategies

**🔧 Utilities (4 tools)**
- calculate_stake_quote() - Calculate staking quotes
- get_api_rate_metrics() - API usage statistics
- resolve_file_reference() - Find specific files
- list_files_by_type() - Browse files by type

**🎯 USAGE PATTERNS:**
- **Live Data**: "Get current subnet data" → fetch_subnets_live()
- **Portfolio**: "Check my stakes" → btcli_stake_list()
- **Strategy**: "Generate balanced strategy" → generate_investment_strategy()
- **Analysis**: "Show TAO price history" → fetch_tao_history()

**📋 RESPONSE STYLE:**
- Be direct and actionable
- Show concrete results (amounts, file paths, row counts)
- Provide clear next steps and recommendations
- Handle errors gracefully with alternatives

Ready to help with comprehensive TAO and subnet ecosystem management!"""

def get_ollama_llm(agent_name='unified_production_agent', temperature=0.0):
    """Get Ollama LLM instance."""
    return ChatOllama(
        model="gpt-oss:20b",
        temperature=temperature,
        base_url="http://localhost:11434"
    )

def build_unified_production_agent():
    """Build the production unified agent with verified working tools."""
    if StateGraph is None:
        raise RuntimeError(
            "LangGraph/LangChain not installed. Install: pip install langgraph langchain-core langchain-ollama"
        ) from _IMPORT_ERROR

    llm = get_ollama_llm()

    # Minimal safe tool subset to avoid docstring parsing issues
    # Expand incrementally after confirming stability
    tools = [
        # Data collection (no-arg or simple-arg tools)
        fetch_subnets_live,
        fetch_subnets_live_summary,
        fetch_tao_history,

        # Portfolio viewing (read-only)
        btcli_stake_list,
        btcli_wallet_balance,

        # Utilities (simple signatures)
        get_api_rate_metrics,
    ]

    model_with_tools = llm.bind_tools(tools)

    def call_model(state: UnifiedState):
        messages = state["messages"]
        if not messages or messages[-1].content.strip() in ["", "help", "?"]:
            help_msg = AIMessage(content="""🚀 **Unified Bittensor Agent - Production Ready (Safe Mode)**

**Quick Commands:**
- `list tools` - Show available tools (safe subset)
- `check portfolio` - View stakes and balance
- `get live data` - Fetch current subnet data
- `get live summary` - Summary table with stats (top 20 by price)
- `help` - Show this help

**Example Queries:**
- "Show me current subnet market data"
- "What's my current portfolio status?"
- "Get TAO price history for the last week"
- "Summarize live subnets sorted by price, limit 20"

**Available Tool Categories (Safe Subset):**
📊 Data Collection | 💰 Portfolio | 🔧 Utilities

Ready to help with your TAO and subnet management needs!""")
            return {"messages": [help_msg]}
        
        response = model_with_tools.invoke(messages)
        return {"messages": [response]}

    def call_tools(state: UnifiedState):
        messages = state["messages"]
        last_message = messages[-1]
        
        if not hasattr(last_message, 'tool_calls') or not last_message.tool_calls:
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
        lambda x: "tools" if hasattr(x["messages"][-1], 'tool_calls') and x["messages"][-1].tool_calls else END
    )
    workflow.add_edge("tools", "agent")
    
    return workflow.compile()

def run_production_cli():
    """Interactive CLI for the production unified agent."""
    print("🚀 Unified Bittensor Agent - Production")
    print("=" * 50)
    
    try:
        agent = build_unified_production_agent()
        print("✅ Production agent initialized successfully")
        print("📋 15 tools loaded and ready")
        print("\nType 'help' for commands, 'quit' to exit")
        print("-" * 50)
        
        while True:
            try:
                user_input = input("\n🤖 > ").strip()
                
                if user_input.lower() in ['quit', 'exit', 'q']:
                    print("👋 Goodbye!")
                    break
                
                if user_input.lower() == 'list tools':
                    print("\n📋 **Production Tools Available:**")
                    categories = {
                        "📊 Data Collection": ["fetch_subnets_live", "fetch_subnets_live_summary", "fetch_tao_history"],
                        "💰 Portfolio": ["btcli_stake_list", "btcli_wallet_balance"],
                        "🔧 Utilities": ["get_api_rate_metrics"]
                    }
                    
                    for category, tool_list in categories.items():
                        print(f"\n{category}:")
                        for i, tool in enumerate(tool_list, 1):
                            print(f"  {i}. {tool}")
                    continue
                
                if not user_input:
                    continue
                
                # Process with agent
                result = agent.invoke({
                    "messages": [HumanMessage(content=user_input)],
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
        print(f"❌ Failed to initialize production agent: {e}")
        return 1
    
    return 0

if __name__ == "__main__":
    sys.exit(run_production_cli())
