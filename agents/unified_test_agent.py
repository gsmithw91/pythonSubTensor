#!/usr/bin/env python3
"""
Unified Test Agent - Minimal working version for testing

A basic version of the unified agent with core tools that are known to work.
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

# Import only working tools
from tools.tools_subnet import (
    fetch_subnets_live,
    save_subnets_live_snapshot,
)

from tools.tools_tao import (
    fetch_tao_history,
)

# State definition
class UnifiedState(TypedDict):
    messages: List[BaseMessage]

def get_ollama_llm(agent_name='unified_test_agent', temperature=0.0):
    """Get Ollama LLM instance."""
    return ChatOllama(
        model="gpt-oss:20b",
        temperature=temperature,
        base_url="http://localhost:11434"
    )

def build_unified_test_agent():
    """Build a minimal test version of the unified agent."""
    if StateGraph is None:
        raise RuntimeError(
            "LangGraph/LangChain not installed. Install: pip install langgraph langchain-core langchain-ollama"
        ) from _IMPORT_ERROR

    llm = get_ollama_llm()

    # Minimal working tools
    tools = [
        fetch_subnets_live,
        save_subnets_live_snapshot,
        fetch_tao_history,
    ]

    model_with_tools = llm.bind_tools(tools)

    def call_model(state: UnifiedState):
        messages = state["messages"]
        if not messages:
            return {"messages": [AIMessage(content="Hello! I'm the Unified Test Agent. How can I help you?")]}
        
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

def test_unified_agent():
    """Test the unified agent functionality."""
    print("🧪 Testing Unified Bittensor Agent")
    print("=" * 40)
    
    try:
        agent = build_unified_test_agent()
        print("✅ Agent built successfully")
        
        # Test basic functionality
        test_queries = [
            "Hello",
            "Get live subnet data",
            "Fetch TAO history"
        ]
        
        for query in test_queries:
            print(f"\n🔍 Testing: {query}")
            try:
                result = agent.invoke({
                    "messages": [HumanMessage(content=query)]
                })
                
                if result and "messages" in result:
                    last_msg = result["messages"][-1]
                    if hasattr(last_msg, 'content'):
                        print(f"✅ Response: {last_msg.content[:100]}...")
                    else:
                        print(f"✅ Response received")
                else:
                    print("❌ No response")
                    
            except Exception as e:
                print(f"❌ Error: {e}")
        
        return True
        
    except Exception as e:
        print(f"❌ Failed to build agent: {e}")
        return False

if __name__ == "__main__":
    success = test_unified_agent()
    sys.exit(0 if success else 1)
