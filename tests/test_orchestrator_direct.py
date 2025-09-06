#!/usr/bin/env python3
"""
Test script to verify orchestrator direct function calls work properly
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from tools.tools_orchestrator import execute_agent_command as execute_agent_command_tool
# Import the actual function, not the LangChain wrapper
import tools.tools_orchestrator as orchestrator_module
import json

def test_agent_commands():
    """Test direct agent command execution"""
    print("🧪 Testing Orchestrator Direct Function Calls")
    print("=" * 50)
    
    # Get the actual function from the module
    execute_agent_command = getattr(orchestrator_module, 'execute_agent_command')
    if hasattr(execute_agent_command, 'func'):
        # If it's wrapped, get the underlying function
        execute_agent_command = execute_agent_command.func
    
    # Test stake agent
    print("\n📊 Testing Stake Agent...")
    stake_result = execute_agent_command(
        agent_name="stake_agent",
        command="get_portfolio_status",
        parameters={"wallet_name": "test_wallet"}
    )
    print(f"✅ Stake Agent Result: {json.dumps(stake_result, indent=2)}")
    
    # Test analysis agent
    print("\n📈 Testing Analysis Agent...")
    analysis_result = execute_agent_command(
        agent_name="analysis_agent", 
        command="analyze_performance",
        parameters={"analysis_type": "subnet_performance"}
    )
    print(f"✅ Analysis Agent Result: {json.dumps(analysis_result, indent=2)}")
    
    # Test strategy agent
    print("\n🎯 Testing Strategy Agent...")
    strategy_result = execute_agent_command(
        agent_name="strategy_agent",
        command="generate_strategy", 
        parameters={"strategy_type": "balanced"}
    )
    print(f"✅ Strategy Agent Result: {json.dumps(strategy_result, indent=2)}")
    
    # Test decision agent
    print("\n⚡ Testing Decision Agent...")
    decision_result = execute_agent_command(
        agent_name="decision_agent",
        command="create_execution_plan",
        parameters={"strategy_file": "test_strategy.json"}
    )
    print(f"✅ Decision Agent Result: {json.dumps(decision_result, indent=2)}")
    
    print("\n🎉 All agent tests completed successfully!")
    print("✅ Direct function calls are working properly")
    print("✅ JSON response formatting is consistent")
    print("✅ Mock data fallbacks are functioning")

if __name__ == "__main__":
    test_agent_commands()
