#!/usr/bin/env python3
"""
Enhanced Interactive Orchestrator CLI

This script provides an interactive command-line interface for the Multi-Agent Orchestrator
with proper delegation to specialized agents like subnet_data_agent and stake_agent.

Usage:
    python3 scripts/run_interactive_orchestrator.py

Features:
    - Interactive back-and-forth conversation
    - Proper delegation to specialized agents
    - Direct agent function calls for better integration
    - Real-time response handling
"""

import sys
import os
import json
from datetime import datetime
from typing import Dict, Any, Optional

# Add the project root to Python path
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, project_root)

# Import orchestrator tools
from tools.tools_orchestrator import (
    execute_agent_command,
    list_available_agents,
    get_agent_capabilities,
    create_workflow_state,
    AGENT_REGISTRY
)

# Import logging
from logs import orchestrator_logger


class InteractiveOrchestrator:
    """Interactive orchestrator for handling multi-agent coordination"""
    
    def __init__(self):
        self.conversation_history = []
        self.active_workflow_id = None
        self.context = {}
        
    def parse_user_request(self, user_input: str) -> Dict[str, Any]:
        """Parse user input to determine agent and command"""
        
        # Convert to lowercase for matching
        input_lower = user_input.lower()
        
        # Check for special commands
        if input_lower in ['agents', 'list agents']:
            return {'type': 'list_agents'}
        elif input_lower in ['help', '?']:
            return {'type': 'help'}
        elif input_lower in ['exit', 'quit', 'bye']:
            return {'type': 'exit'}
        elif input_lower in ['status', 'workflow status']:
            return {'type': 'workflow_status'}
        
        # Determine which agent to delegate to based on keywords
        agent_mapping = {
            'subnet_data_agent': [
                'subnet data', 'subnet info', 'subnet information', 'subnet history',
                'save subnet', 'export subnet', 'get subnet', 'fetch subnet',
                'subnet pool', 'subnet ohlc', 'subnet snapshot', 'live snapshot',
                'tao history', 'tao price', 'tao ohlc'
            ],
            'stake_agent': [
                'stake', 'staking', 'unstake', 'portfolio', 'my stakes',
                'list stakes', 'add stake', 'remove stake', 'stake status',
                'investment', 'invest', 'withdraw', 'balance'
            ],
            'data_loader_agent': [
                'combine data', 'load data', 'merge data', 'process data',
                'data files', 'list data', 'data folder'
            ],
            'analysis_agent': [
                'analyze', 'analysis', 'correlation', 'statistics', 'report',
                'visualize', 'chart', 'graph', 'compare', 'performance'
            ]
        }
        
        # Find matching agent
        for agent, keywords in agent_mapping.items():
            for keyword in keywords:
                if keyword in input_lower:
                    return {
                        'type': 'agent_command',
                        'agent': agent,
                        'command': user_input,
                        'parameters': self._extract_parameters(user_input)
                    }
        
        # Default to orchestrator handling
        return {
            'type': 'orchestrator',
            'command': user_input
        }
    
    def _extract_parameters(self, user_input: str) -> Dict[str, Any]:
        """Extract parameters from user input"""
        parameters = {}
        
        # Extract subnet IDs
        import re
        subnet_matches = re.findall(r'subnet[s]?\s+(\d+(?:\s*,\s*\d+)*)', user_input.lower())
        if subnet_matches:
            subnet_ids = [int(id.strip()) for id in subnet_matches[0].split(',')]
            parameters['subnet_ids'] = subnet_ids
        
        # Extract single subnet ID
        single_subnet = re.search(r'subnet\s+(\d+)', user_input.lower())
        if single_subnet and 'subnet_ids' not in parameters:
            parameters['subnet_id'] = int(single_subnet.group(1))
        
        # Extract amounts
        amount_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:tao|TAO)', user_input)
        if amount_match:
            parameters['amount'] = float(amount_match.group(1))
        
        # Extract wallet name
        wallet_match = re.search(r'wallet[:\s]+(\w+)', user_input.lower())
        if wallet_match:
            parameters['wallet_name'] = wallet_match.group(1)
        
        # Extract hotkey
        hotkey_match = re.search(r'hotkey[:\s]+(\w+)', user_input.lower())
        if hotkey_match:
            parameters['hotkey'] = hotkey_match.group(1)
        
        return parameters
    
    def execute_agent_request(self, agent: str, command: str, parameters: Dict[str, Any]) -> str:
        """Execute a request on a specific agent"""
        
        print(f"\n🔄 Delegating to {agent}...")
        
        try:
            # Use the orchestrator's execute_agent_command
            result = execute_agent_command.invoke({
                'agent_name': agent,
                'command': command,
                'parameters': parameters,
                'timeout': 300
            })
            
            if isinstance(result, dict):
                if result.get('status') == 'completed':
                    return result.get('result', 'Command executed successfully')
                elif result.get('error'):
                    return f"❌ Error: {result.get('error')}"
                else:
                    return json.dumps(result, indent=2)
            else:
                return str(result)
                
        except Exception as e:
            return f"❌ Error executing {agent}: {str(e)}"
    
    def show_help(self):
        """Display help information"""
        help_text = """
📚 Interactive Orchestrator Help

Commands:
  agents          - List available agents and their capabilities
  status          - Show current workflow status
  help            - Show this help message
  exit/quit       - Exit the orchestrator

Agent-Specific Requests:
  
  📊 Subnet Data Agent:
    - "Get subnet 82 data"
    - "Save live snapshot of all subnets"
    - "Export TAO price history"
    - "Get subnet 82 and 94 historical data"
  
  💰 Stake Agent:
    - "Show my portfolio"
    - "List my stakes"
    - "Add 1 TAO to subnet 82"
    - "Remove 0.5 TAO from subnet 94"
  
  📁 Data Loader Agent:
    - "List data files"
    - "Combine subnet data"
    - "Load analysis results"
  
  📈 Analysis Agent:
    - "Analyze subnet 82 performance"
    - "Compare subnets 82 and 94"
    - "Generate correlation report"
    - "Create performance charts"

Multi-Agent Workflows:
  - "Find best performing subnets and invest 1 TAO"
  - "Analyze my portfolio and suggest optimizations"
  - "Compare subnet 82 vs 94 and create investment strategy"
        """
        print(help_text)
    
    def list_agents(self):
        """List available agents and their capabilities"""
        print("\n🤖 Available Agents:\n")
        
        agents = list_available_agents.invoke({})
        
        if isinstance(agents, dict) and 'agents' in agents:
            for agent_info in agents['agents']:
                print(f"📌 {agent_info['name']}")
                print(f"   Description: {agent_info['description']}")
                print(f"   Capabilities: {', '.join(agent_info['capabilities'][:3])}...")
                print()
        else:
            # Fallback to registry
            for agent_name, agent_info in AGENT_REGISTRY.items():
                print(f"📌 {agent_name}")
                print(f"   Description: {agent_info['description']}")
                print(f"   Capabilities: {', '.join(agent_info['capabilities'][:3])}...")
                print()
    
    def run(self):
        """Run the interactive orchestrator"""
        print("🎯 Interactive Multi-Agent Orchestrator")
        print("Type 'help' for commands or describe your task\n")
        
        while True:
            try:
                # Get user input
                user_input = input("You: ").strip()
                
                if not user_input:
                    continue
                
                # Parse the request
                parsed = self.parse_user_request(user_input)
                
                # Handle based on type
                if parsed['type'] == 'exit':
                    print("\n👋 Goodbye!")
                    break
                    
                elif parsed['type'] == 'help':
                    self.show_help()
                    
                elif parsed['type'] == 'list_agents':
                    self.list_agents()
                    
                elif parsed['type'] == 'workflow_status':
                    if self.active_workflow_id:
                        print(f"Active workflow: {self.active_workflow_id}")
                    else:
                        print("No active workflow")
                        
                elif parsed['type'] == 'agent_command':
                    # Execute on specific agent
                    response = self.execute_agent_request(
                        parsed['agent'],
                        parsed['command'],
                        parsed.get('parameters', {})
                    )
                    print(f"\nOrchestrator: {response}\n")
                    
                    # Log the interaction
                    self.conversation_history.append({
                        'timestamp': datetime.now().isoformat(),
                        'user': user_input,
                        'agent': parsed['agent'],
                        'response': response
                    })
                    
                else:
                    # Handle as general orchestrator command
                    print("\nOrchestrator: I'll help you with that multi-agent task.")
                    
                    # For complex workflows, we could create a workflow here
                    # For now, we'll provide guidance
                    if 'invest' in user_input.lower() and 'best' in user_input.lower():
                        print("This requires a multi-agent workflow:")
                        print("1. Using subnet_data_agent to gather performance data")
                        print("2. Using analysis_agent to identify best performers")
                        print("3. Using stake_agent to execute investments")
                        print("\nWould you like me to execute this workflow? (yes/no)")
                        
                        confirm = input().strip().lower()
                        if confirm == 'yes':
                            # Execute workflow steps
                            print("\n📊 Step 1: Gathering subnet data...")
                            data_response = self.execute_agent_request(
                                'subnet_data_agent',
                                'Save live snapshot of all subnets',
                                {}
                            )
                            print(f"Data Agent: {data_response}")
                            
                            print("\n📈 Step 2: Analyzing performance...")
                            analysis_response = self.execute_agent_request(
                                'analysis_agent',
                                'Analyze subnet performance and rank by returns',
                                {}
                            )
                            print(f"Analysis Agent: {analysis_response}")
                            
                            print("\n💰 Step 3: Ready for investment")
                            print("Use 'add X TAO to subnet Y' to invest in specific subnets")
                    else:
                        print(f"Processing: {user_input}")
                        print("Use 'help' to see specific agent commands")
                    
            except KeyboardInterrupt:
                print("\n\n👋 Goodbye!")
                break
            except Exception as e:
                print(f"\n❌ Error: {str(e)}")
                print("Please try again or type 'help' for assistance\n")


def main():
    """Main entry point"""
    try:
        orchestrator = InteractiveOrchestrator()
        orchestrator.run()
    except Exception as e:
        print(f"❌ Failed to start orchestrator: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
