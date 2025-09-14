#!/usr/bin/env python3
"""
Test script to verify orchestrator delegation to agents
"""

import sys
import os

# Add the project root to Python path
project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_root)

from tools.tools_orchestrator import execute_agent_command

def test_subnet_data_agent():
    """Test delegation to subnet_data_agent"""
    print("\n📊 Testing Subnet Data Agent delegation...")
    
    # Test getting subnet info
    result = execute_agent_command.invoke({
        'agent_name': 'subnet_data_agent',
        'command': 'Get information for subnet 82',
        'parameters': {'subnet_id': 82},
        'timeout': 30
    })
    
    print(f"Result: {result}")
    assert isinstance(result, dict)

def test_stake_agent():
    """Test delegation to stake_agent"""
    print("\n💰 Testing Stake Agent delegation...")
    
    # Test listing stakes
    result = execute_agent_command.invoke({
        'agent_name': 'stake_agent',
        'command': 'List my current stakes',
        'parameters': {},
        'timeout': 30
    })
    
    print(f"Result: {result}")
    assert isinstance(result, dict)

def test_interactive_flow():
    """Test interactive back-and-forth flow"""
    print("\n🔄 Testing Interactive Flow...")
    
    # First request - get subnet data
    print("\n1. User: Show me subnet 82 data")
    subnet_result = execute_agent_command.invoke({
        'agent_name': 'subnet_data_agent',
        'command': 'Save subnet 82 historical data',
        'parameters': {'subnet_ids': [82]},
        'timeout': 30
    })
    print(f"   Orchestrator: {subnet_result.get('message', subnet_result)}")
    
    # Second request - analyze the data
    print("\n2. User: Now analyze that data")
    analysis_result = execute_agent_command.invoke({
        'agent_name': 'analysis_agent',
        'command': 'Analyze the subnet 82 data',
        'parameters': {'subnet_ids': [82]},
        'timeout': 30
    })
    print(f"   Orchestrator: {analysis_result.get('message', analysis_result)}")
    
    # Third request - check stakes
    print("\n3. User: Show my current stakes")
    stake_result = execute_agent_command.invoke({
        'agent_name': 'stake_agent',
        'command': 'Show portfolio status',
        'parameters': {},
        'timeout': 30
    })
    print(f"   Orchestrator: {stake_result.get('message', stake_result)}")
    
    print("\n✅ Interactive flow test complete")

if __name__ == "__main__":
    print("🎯 Testing Orchestrator Agent Delegation\n")
    
    try:
        # Test individual agents
        test_subnet_data_agent()
        test_stake_agent()
        
        # Test interactive flow
        test_interactive_flow()
        
        print("\n✅ All tests completed!")
        
    except Exception as e:
        print(f"\n❌ Error during testing: {str(e)}")
        import traceback
        traceback.print_exc()
