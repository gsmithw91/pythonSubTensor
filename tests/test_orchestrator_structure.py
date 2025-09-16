#!/usr/bin/env python3
"""
Test Orchestrator Structure and Configuration

This script tests the orchestrator's structure, prompt, and agent registry
without invoking the LLM to avoid hanging issues.
"""

import sys
import os
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

def test_orchestrator_prompt_content():
    """Test that orchestrator has the enhanced system prompt"""
    
    print("🎯 TESTING ORCHESTRATOR SYSTEM PROMPT")
    print("=" * 50)
    
    try:
        from agents.orchestrator_agent import SYSTEM
        
        # Check for key sections in the enhanced prompt
        required_sections = [
            "AGENT COORDINATION EXPERTISE",
            "AGENT USAGE GUIDE", 
            "SUBNET_DATA_AGENT",
            "STAKE_AGENT",
            "ANALYSIS_AGENT",
            "STRATEGY_AGENT",
            "DECISION_AGENT",
            "DATABASE_AGENT",
            "DATA_MANAGER_AGENT",
            "COMMON WORKFLOW PATTERNS",
            "AGENT SELECTION LOGIC"
        ]
        
        missing_sections = []
        for section in required_sections:
            if section not in SYSTEM:
                missing_sections.append(section)
        
        if not missing_sections:
            print("✅ All required sections found in system prompt")
            print(f"📊 Prompt length: {len(SYSTEM)} characters")
            return True
        else:
            print(f"❌ Missing sections: {missing_sections}")
            return False
            
    except Exception as e:
        print(f"❌ Error loading system prompt: {e}")
        return False

def test_orchestrator_tools():
    """Test orchestrator tools configuration"""
    
    print("\n🔧 TESTING ORCHESTRATOR TOOLS")
    print("=" * 50)
    
    try:
        from agents.orchestrator_agent import get_orchestrator_tools
        
        # Test minimal tools (default)
        minimal_tools = get_orchestrator_tools(include_extra_tools=False)
        print(f"✅ Minimal tools loaded: {len(minimal_tools)} tools")
        
        # Test with extra tools
        extended_tools = get_orchestrator_tools(include_extra_tools=True)
        print(f"✅ Extended tools loaded: {len(extended_tools)} tools")
        
        # Check for core tools
        tool_names = [getattr(tool, 'name', getattr(tool, '__name__', str(tool))) for tool in minimal_tools]
        
        core_tools = [
            'list_available_agents',
            'execute_agent_command',
            'get_agent_capabilities'
        ]
        
        missing_core = [tool for tool in core_tools if tool not in str(tool_names)]
        
        if not missing_core:
            print("✅ All core orchestrator tools present")
            return True
        else:
            print(f"❌ Missing core tools: {missing_core}")
            return False
            
    except Exception as e:
        print(f"❌ Error loading orchestrator tools: {e}")
        return False

def test_orchestrator_build():
    """Test orchestrator agent builds without invoking"""
    
    print("\n🏗️ TESTING ORCHESTRATOR BUILD")
    print("=" * 50)
    
    try:
        from agents.orchestrator_agent import build_orchestrator_agent
        
        # Build orchestrator (returns tuple of agent and config)
        orchestrator, config = build_orchestrator_agent()
        
        print("✅ Orchestrator agent built successfully")
        print(f"📋 Config: {config}")
        
        # Check if it has the expected structure
        if hasattr(orchestrator, 'invoke'):
            print("✅ Orchestrator has invoke method")
        else:
            print("❌ Orchestrator missing invoke method")
            return False
            
        return True
        
    except Exception as e:
        print(f"❌ Error building orchestrator: {e}")
        return False

def test_agent_registry_integration():
    """Test orchestrator's knowledge of available agents"""
    
    print("\n📋 TESTING AGENT REGISTRY INTEGRATION")
    print("=" * 50)
    
    try:
        # Check if orchestrator tools can access agent registry
        from tools.tools_orchestrator import list_available_agents
        
        # This should work without LLM invocation
        agents_info = list_available_agents.invoke({})
        
        if isinstance(agents_info, dict) and 'agents' in agents_info:
            agent_count = len(agents_info['agents'])
            print(f"✅ Agent registry accessible: {agent_count} agents found")
            
            # Check for core agents
            agent_names = [agent.get('name', '') for agent in agents_info['agents']]
            core_agents = [
                'stake_agent',
                'subnet_data_agent', 
                'analysis_agent',
                'strategy_agent',
                'decision_agent',
                'database_agent',
                'data_manager_agent'
            ]
            
            found_agents = [agent for agent in core_agents if agent in agent_names]
            print(f"✅ Core agents found: {len(found_agents)}/{len(core_agents)}")
            
            if len(found_agents) >= 5:  # At least 5 of 7 core agents
                return True
            else:
                print(f"❌ Too few core agents found: {found_agents}")
                return False
        else:
            print(f"❌ Invalid agent registry response: {agents_info}")
            return False
            
    except Exception as e:
        print(f"❌ Error accessing agent registry: {e}")
        return False

def test_workflow_templates():
    """Test orchestrator's workflow template access"""
    
    print("\n🔄 TESTING WORKFLOW TEMPLATES")
    print("=" * 50)
    
    try:
        from tools.tools_orchestrator import list_workflow_templates
        
        # This should work without LLM invocation
        workflows_info = list_workflow_templates.invoke({})
        
        if isinstance(workflows_info, dict) and 'workflows' in workflows_info:
            workflow_count = len(workflows_info['workflows'])
            print(f"✅ Workflow templates accessible: {workflow_count} workflows found")
            
            # Check for key workflows
            workflow_names = [wf.get('name', '') for wf in workflows_info['workflows']]
            key_workflows = [
                'complete_investment_pipeline',
                'portfolio_review',
                'strategy_development'
            ]
            
            found_workflows = [wf for wf in key_workflows if wf in workflow_names]
            print(f"✅ Key workflows found: {len(found_workflows)}/{len(key_workflows)}")
            
            return len(found_workflows) >= 2  # At least 2 key workflows
        else:
            print(f"❌ Invalid workflow templates response: {workflows_info}")
            return False
            
    except Exception as e:
        print(f"❌ Error accessing workflow templates: {e}")
        return False

def main():
    """Run all orchestrator structure tests"""
    
    print("🎯 ORCHESTRATOR STRUCTURE TEST SUITE")
    print("=" * 60)
    
    # Run all test suites
    test_results = []
    
    # Test 1: System Prompt Content
    test_results.append(test_orchestrator_prompt_content())
    
    # Test 2: Tools Configuration
    test_results.append(test_orchestrator_tools())
    
    # Test 3: Agent Build
    test_results.append(test_orchestrator_build())
    
    # Test 4: Agent Registry Integration
    test_results.append(test_agent_registry_integration())
    
    # Test 5: Workflow Templates
    test_results.append(test_workflow_templates())
    
    # Final Summary
    passed_tests = sum(test_results)
    total_tests = len(test_results)
    
    print(f"\n🎯 ORCHESTRATOR STRUCTURE TEST RESULTS")
    print("=" * 60)
    print(f"Tests Passed: {passed_tests}/{total_tests}")
    print(f"Success Rate: {passed_tests/total_tests*100:.1f}%")
    
    if passed_tests == total_tests:
        print("🎉 ALL ORCHESTRATOR STRUCTURE TESTS PASSED!")
        print("✅ Orchestrator is properly configured for multi-agent coordination")
    else:
        print("⚠️  Some orchestrator structure tests failed")
        print("🔧 Review failed tests and fix configuration issues")
    
    return passed_tests == total_tests

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
