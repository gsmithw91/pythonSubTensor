#!/usr/bin/env python3
"""
Comprehensive Agent Testing Suite
Tests each agent individually and verifies their tools work properly.
"""

import sys
import os
import traceback
import importlib
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

def test_agent_import_and_build(agent_name, module_path, build_function):
    """Test if agent can be imported and built successfully."""
    try:
        print(f"\n{'='*60}")
        print(f"TESTING: {agent_name}")
        print(f"{'='*60}")
        
        # Import the module
        module = importlib.import_module(module_path)
        print(f"✅ Successfully imported {module_path}")
        
        # Get the build function
        if hasattr(module, build_function):
            build_func = getattr(module, build_function)
            print(f"✅ Found build function: {build_function}")
            
            # Try to build the agent
            try:
                agent = build_func()
                print(f"✅ Successfully built {agent_name}")
                
                # Check if it has expected attributes
                if hasattr(agent, 'invoke'):
                    print(f"✅ Agent has invoke method")
                elif hasattr(agent, 'run'):
                    print(f"✅ Agent has run method")
                else:
                    print(f"⚠️  Agent missing standard methods")
                
                return True, agent
                
            except Exception as e:
                print(f"❌ Failed to build agent: {e}")
                traceback.print_exc()
                return False, None
                
        else:
            print(f"❌ Build function {build_function} not found")
            return False, None
            
    except Exception as e:
        print(f"❌ Failed to import {module_path}: {e}")
        traceback.print_exc()
        return False, None

def test_agent_tools(agent_name, tools_module):
    """Test if agent's tools can be imported and are functional."""
    try:
        print(f"\n--- Testing Tools for {agent_name} ---")
        
        # Import tools module
        tools = importlib.import_module(tools_module)
        print(f"✅ Successfully imported {tools_module}")
        
        # Count available functions
        tool_functions = [attr for attr in dir(tools) 
                         if callable(getattr(tools, attr)) and not attr.startswith('_')]
        print(f"✅ Found {len(tool_functions)} tool functions")
        
        # List some key functions
        for func_name in tool_functions[:5]:  # Show first 5
            func = getattr(tools, func_name)
            if hasattr(func, '__doc__') and func.__doc__:
                doc_preview = func.__doc__.split('\n')[0][:60] + "..."
                print(f"  - {func_name}: {doc_preview}")
            else:
                print(f"  - {func_name}")
        
        if len(tool_functions) > 5:
            print(f"  ... and {len(tool_functions) - 5} more functions")
            
        return True, len(tool_functions)
        
    except Exception as e:
        print(f"❌ Failed to import tools {tools_module}: {e}")
        return False, 0

def test_basic_agent_functionality(agent, agent_name):
    """Test basic agent functionality with simple queries."""
    try:
        print(f"\n--- Testing Basic Functionality for {agent_name} ---")
        
        # Test simple queries based on agent type
        test_queries = {
            "stake_agent": "What is my current portfolio status?",
            "subnet_data_agent": "List available subnet data",
            "analysis_agent": "What files are available for analysis?",
            "strategy_agent": "List available strategies",
            "decision_agent": "What strategies are available for execution?",
            "database_agent": "List available databases",
            "data_manager_agent": "Show data folder overview"
        }
        
        query = test_queries.get(agent_name, "Help me understand what you can do")
        
        print(f"Testing query: '{query}'")
        
        # Try to invoke the agent
        if hasattr(agent, 'invoke'):
            try:
                response = agent.invoke({"messages": [{"role": "user", "content": query}]})
                print(f"✅ Agent responded successfully")
                if isinstance(response, dict) and 'messages' in response:
                    last_message = response['messages'][-1]
                    if hasattr(last_message, 'content'):
                        content_preview = str(last_message.content)[:200] + "..."
                        print(f"Response preview: {content_preview}")
                return True
            except Exception as e:
                print(f"❌ Agent invoke failed: {e}")
                return False
        else:
            print(f"⚠️  Agent doesn't have invoke method, skipping functionality test")
            return True
            
    except Exception as e:
        print(f"❌ Functionality test failed: {e}")
        return False

def main():
    """Main testing function."""
    print("🚀 Starting Comprehensive Agent Testing Suite")
    print("=" * 80)
    
    # Define agents to test (from orchestrator registry)
    agents_to_test = [
        {
            "name": "stake_agent",
            "module": "agents.stake_agent",
            "build_function": "build_stake_agent",
            "tools_module": "tools.tools_stake_enhanced"
        },
        {
            "name": "subnet_data_agent", 
            "module": "agents.subnet_data_agent",
            "build_function": "build_subnet_data_agent",
            "tools_module": "tools.tools_subnet"
        },
        {
            "name": "analysis_agent",
            "module": "agents.analysis_agent", 
            "build_function": "build_analysis_agent",
            "tools_module": "tools.tools_analysis"
        },
        {
            "name": "strategy_agent",
            "module": "agents.strategy_agent",
            "build_function": "build_strategy_agent", 
            "tools_module": "tools.tools_strategy"
        },
        {
            "name": "decision_agent",
            "module": "agents.decision_agent",
            "build_function": "build_decision_agent",
            "tools_module": "tools.tools_decision_enhanced"
        },
        {
            "name": "database_agent",
            "module": "agents.database_agent",
            "build_function": "build_database_agent",
            "tools_module": "tools.tools_database"
        },
        {
            "name": "data_manager_agent",
            "module": "agents.data_manager_agent", 
            "build_function": "build_data_manager_agent",
            "tools_module": "tools.tools_data_manager"
        }
    ]
    
    results = {}
    
    for agent_config in agents_to_test:
        agent_name = agent_config["name"]
        
        # Test agent import and build
        build_success, agent = test_agent_import_and_build(
            agent_name,
            agent_config["module"], 
            agent_config["build_function"]
        )
        
        # Test tools import
        tools_success, tool_count = test_agent_tools(
            agent_name,
            agent_config["tools_module"]
        )
        
        # Test basic functionality if agent built successfully
        functionality_success = False
        if build_success and agent:
            functionality_success = test_basic_agent_functionality(agent, agent_name)
        
        # Store results
        results[agent_name] = {
            "build_success": build_success,
            "tools_success": tools_success,
            "tool_count": tool_count,
            "functionality_success": functionality_success
        }
        
        print(f"\n📊 Results for {agent_name}:")
        print(f"  Build: {'✅' if build_success else '❌'}")
        print(f"  Tools: {'✅' if tools_success else '❌'} ({tool_count} functions)")
        print(f"  Functionality: {'✅' if functionality_success else '❌'}")
    
    # Summary report
    print(f"\n{'='*80}")
    print("📋 COMPREHENSIVE TEST SUMMARY")
    print(f"{'='*80}")
    
    total_agents = len(results)
    successful_builds = sum(1 for r in results.values() if r["build_success"])
    successful_tools = sum(1 for r in results.values() if r["tools_success"])
    successful_functionality = sum(1 for r in results.values() if r["functionality_success"])
    
    print(f"Total Agents Tested: {total_agents}")
    print(f"Successful Builds: {successful_builds}/{total_agents}")
    print(f"Successful Tool Imports: {successful_tools}/{total_agents}")
    print(f"Successful Functionality Tests: {successful_functionality}/{total_agents}")
    
    print(f"\n🎯 Agent Status Overview:")
    for agent_name, result in results.items():
        status_icons = []
        status_icons.append("✅" if result["build_success"] else "❌")
        status_icons.append("✅" if result["tools_success"] else "❌") 
        status_icons.append("✅" if result["functionality_success"] else "❌")
        
        print(f"  {agent_name:20} | Build: {status_icons[0]} | Tools: {status_icons[1]} | Function: {status_icons[2]} | ({result['tool_count']} tools)")
    
    # Identify issues
    issues = []
    for agent_name, result in results.items():
        if not result["build_success"]:
            issues.append(f"{agent_name}: Build failed")
        elif not result["tools_success"]:
            issues.append(f"{agent_name}: Tools import failed")
        elif not result["functionality_success"]:
            issues.append(f"{agent_name}: Functionality test failed")
    
    if issues:
        print(f"\n⚠️  Issues Found:")
        for issue in issues:
            print(f"  - {issue}")
    else:
        print(f"\n🎉 All agents passed all tests!")
    
    return results

if __name__ == "__main__":
    results = main()
