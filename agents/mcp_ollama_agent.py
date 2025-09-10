#!/usr/bin/env python3
"""
MCP-Compatible Ollama Agent

This agent connects directly to the MCP gateway (like Windsurf does) and can use
all the unified MCP tools through the local-gateway at http://127.0.0.1:8010/sse
"""

import asyncio
import json
import sys
import os
from typing import Any, Dict, List, Optional
from dataclasses import dataclass

try:
    from langchain_ollama import OllamaLLM as Ollama
except ImportError:
    from langchain_community.llms import Ollama
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain.agents import AgentExecutor, create_react_agent
from langchain_core.prompts import PromptTemplate
from langchain_core.tools import BaseTool
from langchain_core.callbacks import CallbackManagerForToolRun

# MCP imports
from mcp.client.sse import sse_client
from mcp import ClientSession

# Import system template loader
from tools.agent_template_loader import get_system_template

@dataclass
class MCPToolInfo:
    """Information about an MCP tool"""
    name: str
    description: str
    parameters: Dict[str, Any]
    required: Optional[List[str]] = None

class MCPTool(BaseTool):
    """LangChain tool wrapper for MCP tools"""
    
    def __init__(self, tool_info: MCPToolInfo, gateway_url: str, **kwargs):
        self._tool_info = tool_info
        self._gateway_url = gateway_url
        super().__init__(
            name=tool_info.name,
            description=tool_info.description,
            **kwargs
        )
    
    def _run(
        self,
        run_manager: Optional[CallbackManagerForToolRun] = None,
        **kwargs: Any,
    ) -> str:
        """Execute the MCP tool synchronously"""
        return asyncio.run(self._arun(**kwargs))
    
    async def _arun(self, **kwargs: Any) -> str:
        """Execute the MCP tool asynchronously"""
        try:
            async with sse_client(self._gateway_url) as (rs, ws):
                async with ClientSession(rs, ws) as session:
                    await session.initialize()
                    result = await session.call_tool(self._tool_info.name, arguments=kwargs)
            
            # Unwrap MCP response
            if hasattr(result, "content"):
                return "".join(getattr(c, "text", str(c)) for c in result.content)
            return str(result)
            
        except Exception as e:
            return f"Error executing {self._tool_info.name}: {str(e)}"

class MCPOllamaAgent:
    """Ollama agent that uses MCP tools through the gateway"""
    
    def __init__(
        self, 
        model_name: str = "llama3.2",
        gateway_url: str = "http://127.0.0.1:8010/sse",
        agent_name: str = "MCP-Ollama Agent"
    ):
        self.model_name = model_name
        self.gateway_url = gateway_url
        self.agent_name = agent_name
        self.llm = Ollama(model=model_name)
        self.tools: List[MCPTool] = []
        self.agent_executor: Optional[AgentExecutor] = None
        
    async def discover_tools(self) -> List[MCPToolInfo]:
        """Discover available tools from the MCP gateway"""
        print(f"Discovering tools from {self.gateway_url}...")
        
        try:
            async with sse_client(self.gateway_url) as (rs, ws):
                async with ClientSession(rs, ws) as session:
                    await session.initialize()
                    response = await session.list_tools()
            
            tools = []
            for tool in response.tools:
                tool_info = MCPToolInfo(
                    name=tool.name,
                    description=tool.description or f"MCP tool: {tool.name}",
                    parameters=tool.inputSchema.get("properties", {}) if tool.inputSchema else {},
                    required=tool.inputSchema.get("required", []) if tool.inputSchema else []
                )
                tools.append(tool_info)
            
            print(f"Discovered {len(tools)} tools: {[t.name for t in tools]}")
            return tools
            
        except Exception as e:
            print(f"Error discovering tools: {e}")
            return []
    
    async def initialize(self):
        """Initialize the agent with MCP tools"""
        # Discover and wrap MCP tools
        tool_infos = await self.discover_tools()
        self.tools = [MCPTool(tool_info, self.gateway_url) for tool_info in tool_infos]
        
        if not self.tools:
            print("No tools available. Agent will operate without tool capabilities.")
            return
        
        # Get system template for MCP Ollama agent
        try:
            system_template = get_system_template("mcp_ollama_agent")
        except FileNotFoundError:
            # Fallback to default template if documentation not found
            system_template = """You are an MCP-Compatible Ollama Agent that connects to the MCP gateway and can use various unified MCP tools.

## Core Capabilities
- Connect to MCP gateway at http://127.0.0.1:8010/sse
- Discover and use available MCP tools dynamically
- Execute tool operations through LangChain integration
- Handle asynchronous MCP operations

## Tool Usage Guidelines
- Format Action Input as valid JSON with proper parameter names
- Use proper tool discovery and initialization
- Handle errors gracefully with informative messages
- Provide clear responses about tool capabilities and results

IMPORTANT: When using tools, format Action Input as valid JSON with proper parameter names."""

        # Create ReAct prompt template with system template
        react_prompt = PromptTemplate.from_template(
            f"""{system_template}

Available tools:
{{tools}}

Examples:
- For echo tool: Action Input: {{"s": "Hello world"}}
- For math_tool: Action Input: {{"action": "add", "a": 5, "b": 3}}
- For web_tool: Action Input: {{"action": "fetch_links", "url": "https://example.com"}}
- For basic_tool: Action Input: {{"action": "system_info"}}

Use this format:

Question: the input question you must answer
Thought: you should always think about what to do
Action: the action to take, should be one of [{{tool_names}}]
Action Input: the input to the action (valid JSON)
Observation: the result of the action
... (this Thought/Action/Action Input/Observation can repeat N times)
Thought: I now know the final answer
Final Answer: the final answer to the original input question

Begin!

Question: {{input}}
{{agent_scratchpad}}"""
        )
        
        # Create agent
        agent = create_react_agent(self.llm, self.tools, react_prompt)
        self.agent_executor = AgentExecutor(
            agent=agent,
            tools=self.tools,
            verbose=True,
            handle_parsing_errors=True,
            max_iterations=10
        )
        
        print(f"Agent initialized with {len(self.tools)} MCP tools")
    
    async def run(self, user_input: str) -> str:
        """Run the agent with user input"""
        if not self.agent_executor:
            await self.initialize()
        
        if not self.agent_executor:
            # Fallback to basic LLM if no tools
            prompt = ChatPromptTemplate.from_messages([
                ("system", f"You are {self.agent_name}, a helpful AI assistant."),
                ("human", "{input}")
            ])
            chain = prompt | self.llm | StrOutputParser()
            response = chain.invoke({"input": user_input})
            return response
        
        try:
            # Prepare tool information for prompt
            formatted_tools = "\n".join([f"- {tool.name}: {tool.description}" for tool in self.tools])
            tool_names = ", ".join([tool.name for tool in self.tools])
            
            result = await self.agent_executor.ainvoke({
                "input": user_input,
                "agent_name": self.agent_name,
                "tools": formatted_tools,
                "tool_names": tool_names
            })
            
            return result.get("output", "No response generated")
            
        except Exception as e:
            return f"Error during agent execution: {str(e)}"
    
    def list_available_tools(self) -> List[str]:
        """List all available tool names"""
        return [tool.name for tool in self.tools]

# Demo and testing functions
async def demo_agent():
    """Demonstrate the MCP Ollama agent"""
    print("=" * 60)
    print("MCP-Compatible Ollama Agent Demo")
    print("=" * 60)
    
    # Initialize agent
    agent = MCPOllamaAgent(
        model_name="llama3.2",  # Change this to your preferred Ollama model
        agent_name="MCP Demo Agent"
    )
    
    # Test cases
    test_queries = [
        "What tools do you have available?",
        "Can you echo the message 'Hello from MCP!'?",
        "What is 15 + 27 using the math tools?",
        "Can you get system information?",
        "Can you fetch links from https://python.org?",
    ]
    
    for query in test_queries:
        print(f"\n🔍 Query: {query}")
        print("-" * 40)
        
        try:
            response = await agent.run(query)
            print(f"📤 Response: {response}")
        except Exception as e:
            print(f"❌ Error: {e}")
        
        print()

async def interactive_mode():
    """Interactive chat mode with the MCP agent"""
    print("=" * 60)
    print("MCP Ollama Agent - Interactive Mode")
    print("Type 'quit', 'exit', or 'bye' to exit")
    print("=" * 60)
    
    agent = MCPOllamaAgent()
    await agent.initialize()
    
    print(f"\nAvailable tools: {', '.join(agent.list_available_tools())}")
    print("\nAgent ready! Start chatting...\n")
    
    while True:
        try:
            user_input = input("You: ").strip()
            if user_input.lower() in ['quit', 'exit', 'bye', 'q']:
                print("Goodbye!")
                break
            
            if not user_input:
                continue
            
            print("Agent: ", end="", flush=True)
            response = await agent.run(user_input)
            print(response)
            print()
            
        except KeyboardInterrupt:
            print("\nGoodbye!")
            break
        except Exception as e:
            print(f"Error: {e}")

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="MCP-Compatible Ollama Agent")
    parser.add_argument("--mode", choices=["demo", "interactive"], default="demo",
                       help="Run mode: demo or interactive")
    parser.add_argument("--model", default="llama3.2", 
                       help="Ollama model to use")
    
    args = parser.parse_args()
    
    if args.mode == "demo":
        asyncio.run(demo_agent())
    else:
        asyncio.run(interactive_mode())
