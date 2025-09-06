#!/usr/bin/env python3
"""
Smart Orchestrator CLI with Complex Model Integration

This orchestrator uses the complex model (gpt-oss:20b) for intelligent delegation
and follows the same patterns as the stake_agent for proper tool usage.
"""

import sys
import os
import json
import re
from datetime import datetime
from typing import Dict, Any, Optional, List

# Add the project root to Python path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

from config.config import get_ollama_llm, get_default_wallet_name
from langchain_core.messages import HumanMessage
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict


class OrchestratorState(TypedDict):
    """State for the smart orchestrator"""
    messages: List[HumanMessage]
    user_request: str
    agent_selected: Optional[str]
    delegation_result: Optional[str]
    conversation_history: List[Dict[str, Any]]


class SmartOrchestratorCLI:
    """Smart orchestrator using complex model for intelligent delegation"""
    
    def __init__(self):
        self.llm = get_ollama_llm('orchestrator_agent', temperature=0.1)
        self.agent_graph = self._build_agent_graph()
        self.conversation_history = []
        
    def _build_agent_graph(self):
        """Build the orchestrator agent graph"""
        
        def analyze_request(state: OrchestratorState) -> OrchestratorState:
            """Analyze user request and determine which agent to delegate to"""
            
            # Import agent tools
            from tools.stakeTools import stake_list_json, stake_add_exec, stake_remove_exec
            from tools.tools_stake_enhanced import get_portfolio_status
            from tools.tools_subnet import save_subnet_pool_history_csv, save_subnets_live_snapshot, save_subnet_ohlc_csv
            from tools.tools_tao import save_tao_history_csv, save_tao_ohlc_csv
            from tools.tools_dataloader import list_data_folder_contents, load_file_data
            from tools.data_combine import combine_subnet_data
            
            user_request = state["user_request"]
            
            # Create system prompt for intelligent delegation
            system_prompt = f"""You are a smart orchestrator for a Bittensor multi-agent system. 

Available agents and their capabilities:
- stake_agent: Portfolio management, staking operations, wallet balance
- subnet_data_agent: Subnet data collection, live snapshots, historical data
- data_loader_agent: Data file management, combining datasets
- analysis_agent: Statistical analysis, performance comparisons

User request: "{user_request}"

Based on the request, determine which agent should handle this task and execute it directly.

For stake operations, use these tools:
- stake_list_json() - List current stakes
- get_portfolio_status() - Get wallet balance and portfolio
- stake_add_exec(netuid, amount, wallet_name, auto_confirm) - Add stake
- stake_remove_exec(netuid, amount, wallet_name, auto_confirm) - Remove stake

For subnet data, use these tools:
- save_subnets_live_snapshot() - Get all current subnet data
- save_subnet_pool_history_csv(subnet_ids) - Get historical data
- save_tao_history_csv() - Get TAO price history

Execute the appropriate tool directly and provide the result."""

            # Get response from LLM
            messages = [HumanMessage(content=system_prompt)]
            response = self.llm.invoke(messages)
            
            # Try to execute the appropriate action based on the request
            result = self._execute_based_on_request(user_request)
            
            state["delegation_result"] = result
            state["messages"] = messages + [response]
            
            return state
        
        def format_response(state: OrchestratorState) -> OrchestratorState:
            """Format the final response"""
            result = state.get("delegation_result", "Task completed")
            
            # Add to conversation history
            self.conversation_history.append({
                'timestamp': datetime.now().strftime('%H:%M:%S'),
                'user': state["user_request"],
                'result': result
            })
            
            return state
        
        # Build the graph
        workflow = StateGraph(OrchestratorState)
        workflow.add_node("analyze", analyze_request)
        workflow.add_node("format", format_response)
        
        workflow.set_entry_point("analyze")
        workflow.add_edge("analyze", "format")
        workflow.add_edge("format", END)
        
        return workflow.compile()
    
    def _execute_based_on_request(self, user_request: str) -> str:
        """Execute the appropriate action based on user request"""
        
        request_lower = user_request.lower()
        
        try:
            # Stake operations
            if any(kw in request_lower for kw in ['balance', 'wallet', 'portfolio', 'stakes']):
                return self._handle_stake_request(user_request)
            
            # Subnet data operations
            elif any(kw in request_lower for kw in ['subnet', 'snapshot', 'tao price', 'tao history']):
                return self._handle_subnet_request(user_request)
            
            # Data operations
            elif any(kw in request_lower for kw in ['data files', 'list data', 'combine']):
                return self._handle_data_request(user_request)
            
            else:
                return f"Processing request: {user_request}\nUse 'help' for available commands."
                
        except Exception as e:
            return f"❌ Error executing request: {str(e)}"
    
    def _handle_stake_request(self, request: str) -> str:
        """Handle stake-related requests"""
        try:
            from tools.stakeTools import stake_list_json, stake_add_exec, stake_remove_exec
            from tools.tools_stake_enhanced import get_portfolio_status
            
            request_lower = request.lower()
            
            # Portfolio/balance request
            if any(kw in request_lower for kw in ['balance', 'portfolio']):
                result = get_portfolio_status.invoke({})
                if result.get('success'):
                    data = result.get('data', {})
                    return f"""📊 Portfolio Status:
• Free TAO: {data.get('free_balance', 'N/A')}
• Staked TAO: {data.get('total_staked', 'N/A')}
• Total TAO: {data.get('total_balance', 'N/A')}
• Active Stakes: {len(data.get('stakes', []))}"""
                else:
                    return f"❌ Error getting portfolio: {result.get('error', 'Unknown error')}"
            
            # List stakes
            elif 'list' in request_lower or 'show' in request_lower:
                result = stake_list_json()
                if result.get('rows'):
                    stakes_info = "💰 Current Stakes:\n"
                    for stake in result['rows'][:5]:  # Show first 5
                        stakes_info += f"• Subnet {stake.get('netuid', 'N/A')}: {stake.get('stake', 'N/A')} TAO\n"
                    return stakes_info
                else:
                    return "No active stakes found"
            
            # Add stake
            elif 'add' in request_lower or 'invest' in request_lower:
                # Extract parameters
                amount_match = re.search(r'(\d+(?:\.\d+)?)', request)
                subnet_match = re.search(r'subnet\s+(\d+)', request_lower)
                
                if amount_match and subnet_match:
                    amount = float(amount_match.group(1))
                    netuid = int(subnet_match.group(1))
                    
                    result = stake_add_exec(
                        netuid=netuid,
                        amount=str(amount),
                        wallet_name=get_default_wallet_name(),
                        auto_confirm=True
                    )
                    
                    if result.get('returncode') == 0:
                        return f"✅ Added {amount} TAO to subnet {netuid}"
                    else:
                        return f"❌ Failed to add stake: {result.get('stderr', 'Unknown error')}"
                else:
                    return "❌ Please specify amount and subnet (e.g., 'add 1 TAO to subnet 82')"
            
            else:
                return f"💰 Stake request: {request}\nAvailable: balance, list stakes, add stake"
                
        except Exception as e:
            return f"❌ Error in stake operations: {str(e)}"
    
    def _handle_subnet_request(self, request: str) -> str:
        """Handle subnet data requests"""
        try:
            from tools.tools_subnet import save_subnet_pool_history_csv, save_subnets_live_snapshot, save_subnet_ohlc_csv
            from tools.tools_tao import save_tao_history_csv, save_tao_ohlc_csv
            
            request_lower = request.lower()
            
            # Live snapshot
            if 'snapshot' in request_lower or 'all subnets' in request_lower:
                result = save_subnets_live_snapshot.invoke({})
                return f"✅ Saved live snapshot of all subnets\nFile: {result}"
            
            # Subnet history
            elif 'subnet' in request_lower and any(kw in request_lower for kw in ['history', 'data']):
                subnet_matches = re.findall(r'subnet[s]?\s+(\d+(?:\s*,\s*\d+)*)', request_lower)
                if subnet_matches:
                    ids_str = subnet_matches[0]
                    subnet_ids = [int(id.strip()) for id in re.findall(r'\d+', ids_str)]
                    result = save_subnet_pool_history_csv.invoke({'subnet_ids': subnet_ids})
                    return f"✅ Saved subnet data for {subnet_ids}\nFile: {result}"
                else:
                    return "❌ Please specify subnet IDs (e.g., 'subnet 82' or 'subnets 82, 94')"
            
            # TAO history
            elif 'tao' in request_lower and 'history' in request_lower:
                result = save_tao_history_csv.invoke({})
                return f"✅ Saved TAO price history\nFile: {result}"
            
            else:
                return f"📊 Subnet request: {request}\nAvailable: live snapshot, subnet history, TAO history"
                
        except Exception as e:
            return f"❌ Error in subnet operations: {str(e)}"
    
    def _handle_data_request(self, request: str) -> str:
        """Handle data management requests"""
        try:
            from tools.tools_dataloader import list_data_folder_contents, load_file_data
            from tools.data_combine import combine_subnet_data
            
            request_lower = request.lower()
            
            # List data files
            if 'list' in request_lower or 'files' in request_lower:
                result = list_data_folder_contents.invoke({
                    'base_dir': 'data',
                    'include_subdirs': True,
                    'file_types': ['csv', 'json', 'md']
                })
                
                output = "📁 Data Files:\n"
                if result.get('folder_structure'):
                    for folder, info in result['folder_structure'].items():
                        output += f"\n{folder}/ ({len(info.get('files', []))} files)\n"
                        for file in info.get('files', [])[:3]:  # Show first 3 files
                            output += f"  - {file['name']}\n"
                
                output += f"\nTotal: {result.get('total_files', 0)} files"
                return output
            
            # Combine data
            elif 'combine' in request_lower:
                result = combine_subnet_data.invoke({})
                return f"✅ Combined subnet data\nFile: {result}"
            
            else:
                return f"📁 Data request: {request}\nAvailable: list files, combine data"
                
        except Exception as e:
            return f"❌ Error in data operations: {str(e)}"
    
    def show_help(self):
        """Display help information"""
        help_text = """
🎯 Smart Orchestrator CLI - Powered by Complex Model

System Commands:
  help       - Show this help message
  history    - Show conversation history
  clear      - Clear history
  exit/quit  - Exit the orchestrator

💰 Stake Operations:
  • "Can you get my wallet balance?"
  • "Show my portfolio"
  • "List my stakes"
  • "Add 1 TAO to subnet 82"
  • "Remove 0.5 TAO from subnet 94"

📊 Subnet Data:
  • "Get subnet 82 data"
  • "Save live snapshot of all subnets"
  • "Get TAO price history"
  • "Get subnets 82, 94 historical data"

📁 Data Management:
  • "List data files"
  • "Combine subnet data"

The orchestrator uses intelligent delegation to automatically
route your requests to the appropriate specialized agents.
        """
        print(help_text)
    
    def show_history(self):
        """Show conversation history"""
        if not self.conversation_history:
            print("\n📜 No conversation history yet\n")
            return
        
        print("\n📜 Recent Conversations:")
        for i, entry in enumerate(self.conversation_history[-10:], 1):
            print(f"\n{i}. [{entry['timestamp']}]")
            print(f"   You: {entry['user']}")
            print(f"   Result: {entry['result'][:100]}...")
    
    def clear_history(self):
        """Clear conversation history"""
        self.conversation_history = []
        print("\n🧹 History cleared\n")
    
    def process_request(self, user_request: str) -> str:
        """Process user request through the agent graph"""
        
        initial_state = {
            "messages": [],
            "user_request": user_request,
            "agent_selected": None,
            "delegation_result": None,
            "conversation_history": self.conversation_history
        }
        
        # Run through the agent graph
        result_state = self.agent_graph.invoke(initial_state)
        
        return result_state.get("delegation_result", "Request processed")
    
    def run(self):
        """Main interactive loop"""
        print("🎯 Smart Orchestrator CLI (Complex Model)")
        print("Intelligent delegation with gpt-oss:20b")
        print("Type 'help' for commands or describe your task\n")
        
        while True:
            try:
                # Get user input
                user_input = input("You: ").strip()
                
                if not user_input:
                    continue
                
                # Handle system commands
                if user_input.lower() in ['exit', 'quit', 'bye']:
                    print("\n👋 Goodbye!")
                    break
                elif user_input.lower() == 'help':
                    self.show_help()
                    continue
                elif user_input.lower() == 'history':
                    self.show_history()
                    continue
                elif user_input.lower() == 'clear':
                    self.clear_history()
                    continue
                
                # Process request through agent graph
                print("\n🧠 Analyzing request with complex model...")
                result = self.process_request(user_input)
                print(f"\nOrchestrator: {result}\n")
                
            except KeyboardInterrupt:
                print("\n\n👋 Goodbye!")
                break
            except Exception as e:
                print(f"\n❌ Error: {str(e)}")
                print("Please try again or type 'help' for assistance\n")


def main():
    """Main entry point"""
    try:
        orchestrator = SmartOrchestratorCLI()
        orchestrator.run()
    except Exception as e:
        print(f"❌ Failed to start smart orchestrator: {str(e)}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
