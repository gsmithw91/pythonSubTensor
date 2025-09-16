#!/usr/bin/env python3
"""
Test Orchestrator Coordination with All Agents

This script tests the orchestrator's ability to:
1. Properly route requests to appropriate agents
2. Execute multi-agent workflows
3. Understand when to use each agent
4. Coordinate complex operations
"""

import sys
import os
import asyncio
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from agents.orchestrator_agent import build_orchestrator_agent
from langchain_core.messages import HumanMessage

def test_orchestrator_agent_routing():
    """Test orchestrator's ability to route requests to appropriate agents"""
    
    print("🎯 TESTING ORCHESTRATOR AGENT ROUTING")
    print("=" * 60)
    
    # Build orchestrator agent
    try:
        orchestrator, config = build_orchestrator_agent()
        print("✅ Orchestrator agent built successfully")
    except Exception as e:
        print(f"❌ Failed to build orchestrator agent: {e}")
        return False
    
    # Test cases for agent routing
    test_cases = [
        {
            "query": "What's my current portfolio status?",
            "expected_agent": "stake_agent",
            "description": "Portfolio status query should route to stake_agent"
        },
        {
            "query": "Get current subnet data for subnet 18",
            "expected_agent": "subnet_data_agent", 
            "description": "Subnet data request should route to subnet_data_agent"
        },
        {
            "query": "Analyze the performance of my portfolio",
            "expected_agent": "analysis_agent",
            "description": "Analysis request should route to analysis_agent"
        },
        {
            "query": "Create a balanced investment strategy",
            "expected_agent": "strategy_agent",
            "description": "Strategy creation should route to strategy_agent"
        },
        {
            "query": "Execute this investment plan",
            "expected_agent": "decision_agent",
            "description": "Execution planning should route to decision_agent"
        },
        {
            "query": "Store this data in the database",
            "expected_agent": "database_agent",
            "description": "Database operations should route to database_agent"
        },
        {
            "query": "Find available data files",
            "expected_agent": "data_manager_agent",
            "description": "File discovery should route to data_manager_agent"
        }
    ]
    
    results = []
    
    for i, test_case in enumerate(test_cases, 1):
        print(f"\n📋 Test {i}: {test_case['description']}")
        print(f"Query: '{test_case['query']}'")
        
        try:
            # Create initial state
            initial_state = {
                "messages": [HumanMessage(content=test_case['query'])],
                "workflow_context": {},
                "active_workflow_id": None,
                "agent_results": {},
                "execution_history": []
            }
            
            # Invoke orchestrator (just first step to see routing decision)
            response = orchestrator.invoke(initial_state)
            
            # Check if orchestrator mentions the expected agent
            response_text = str(response.get('messages', []))
            expected_agent = test_case['expected_agent']
            
            if expected_agent in response_text.lower():
                print(f"✅ PASS: Orchestrator correctly identified {expected_agent}")
                results.append(True)
            else:
                print(f"❌ FAIL: Expected {expected_agent}, but response was: {response_text[:200]}...")
                results.append(False)
                
        except Exception as e:
            print(f"❌ ERROR: {e}")
            results.append(False)
    
    # Summary
    passed = sum(results)
    total = len(results)
    print(f"\n🎯 ORCHESTRATOR ROUTING TEST RESULTS")
    print(f"Passed: {passed}/{total} ({passed/total*100:.1f}%)")
    
    return passed == total

def test_orchestrator_workflow_coordination():
    """Test orchestrator's multi-agent workflow coordination"""
    
    print("\n🔄 TESTING ORCHESTRATOR WORKFLOW COORDINATION")
    print("=" * 60)
    
    try:
        orchestrator, config = build_orchestrator_agent()
        print("✅ Orchestrator agent ready for workflow testing")
    except Exception as e:
        print(f"❌ Failed to build orchestrator agent: {e}")
        return False
    
    # Test workflow scenarios
    workflow_tests = [
        {
            "scenario": "Market Analysis Workflow",
            "query": "I want to analyze the current market and generate investment insights",
            "expected_sequence": ["subnet_data_agent", "analysis_agent", "strategy_agent"],
            "description": "Should coordinate data collection → analysis → strategy generation"
        },
        {
            "scenario": "Portfolio Review Workflow", 
            "query": "Review my portfolio performance and suggest improvements",
            "expected_sequence": ["stake_agent", "subnet_data_agent", "analysis_agent"],
            "description": "Should get portfolio → market data → performance analysis"
        },
        {
            "scenario": "Investment Execution Workflow",
            "query": "Execute a conservative investment strategy with 5 TAO",
            "expected_sequence": ["strategy_agent", "decision_agent", "stake_agent"],
            "description": "Should create strategy → validate execution → execute stakes"
        }
    ]
    
    results = []
    
    for i, test in enumerate(workflow_tests, 1):
        print(f"\n🔄 Workflow Test {i}: {test['scenario']}")
        print(f"Query: '{test['query']}'")
        print(f"Expected sequence: {' → '.join(test['expected_sequence'])}")
        
        try:
            # Create workflow state
            initial_state = {
                "messages": [HumanMessage(content=test['query'])],
                "workflow_context": {"workflow_type": "multi_agent"},
                "active_workflow_id": f"test_workflow_{i}",
                "agent_results": {},
                "execution_history": []
            }
            
            # Invoke orchestrator
            response = orchestrator.invoke(initial_state)
            response_text = str(response.get('messages', []))
            
            # Check if orchestrator mentions workflow coordination
            workflow_indicators = ["workflow", "coordinate", "sequence", "multi-agent", "pipeline"]
            has_workflow_awareness = any(indicator in response_text.lower() for indicator in workflow_indicators)
            
            # Check if expected agents are mentioned
            agents_mentioned = sum(1 for agent in test['expected_sequence'] 
                                 if agent in response_text.lower())
            
            if has_workflow_awareness and agents_mentioned >= 2:
                print(f"✅ PASS: Orchestrator shows workflow coordination awareness")
                print(f"   Mentioned {agents_mentioned}/{len(test['expected_sequence'])} expected agents")
                results.append(True)
            else:
                print(f"❌ FAIL: Limited workflow coordination detected")
                print(f"   Workflow awareness: {has_workflow_awareness}")
                print(f"   Agents mentioned: {agents_mentioned}/{len(test['expected_sequence'])}")
                results.append(False)
                
        except Exception as e:
            print(f"❌ ERROR: {e}")
            results.append(False)
    
    # Summary
    passed = sum(results)
    total = len(results)
    print(f"\n🔄 WORKFLOW COORDINATION TEST RESULTS")
    print(f"Passed: {passed}/{total} ({passed/total*100:.1f}%)")
    
    return passed == total

def test_orchestrator_agent_selection_logic():
    """Test orchestrator's agent selection logic and reasoning"""
    
    print("\n🧠 TESTING ORCHESTRATOR AGENT SELECTION LOGIC")
    print("=" * 60)
    
    try:
        orchestrator, config = build_orchestrator_agent()
        print("✅ Orchestrator agent ready for selection logic testing")
    except Exception as e:
        print(f"❌ Failed to build orchestrator agent: {e}")
        return False
    
    # Test complex scenarios requiring agent selection reasoning
    selection_tests = [
        {
            "query": "I have 10 TAO and want to optimize my portfolio for maximum returns",
            "primary_agents": ["stake_agent", "strategy_agent", "analysis_agent"],
            "description": "Complex portfolio optimization requiring multiple agents"
        },
        {
            "query": "Show me which subnets are performing best and why",
            "primary_agents": ["subnet_data_agent", "analysis_agent"],
            "description": "Data collection + analysis combination"
        },
        {
            "query": "I want to backup my trading data and clean up old files",
            "primary_agents": ["data_manager_agent", "database_agent"],
            "description": "Data management and organization tasks"
        },
        {
            "query": "Create and execute a momentum-based strategy for subnet 18",
            "primary_agents": ["strategy_agent", "decision_agent", "stake_agent"],
            "description": "Full strategy creation to execution pipeline"
        }
    ]
    
    results = []
    
    for i, test in enumerate(selection_tests, 1):
        print(f"\n🧠 Selection Test {i}: {test['description']}")
        print(f"Query: '{test['query']}'")
        print(f"Expected agents: {', '.join(test['primary_agents'])}")
        
        try:
            # Create state
            initial_state = {
                "messages": [HumanMessage(content=test['query'])],
                "workflow_context": {},
                "active_workflow_id": None,
                "agent_results": {},
                "execution_history": []
            }
            
            # Invoke orchestrator
            response = orchestrator.invoke(initial_state)
            response_text = str(response.get('messages', []))
            
            # Check agent selection reasoning
            agents_mentioned = sum(1 for agent in test['primary_agents'] 
                                 if agent in response_text.lower())
            
            # Check for reasoning indicators
            reasoning_indicators = ["because", "since", "first", "then", "coordinate", "workflow"]
            has_reasoning = any(indicator in response_text.lower() for indicator in reasoning_indicators)
            
            if agents_mentioned >= len(test['primary_agents']) * 0.6 and has_reasoning:
                print(f"✅ PASS: Good agent selection with reasoning")
                print(f"   Agents mentioned: {agents_mentioned}/{len(test['primary_agents'])}")
                results.append(True)
            else:
                print(f"❌ FAIL: Poor agent selection or reasoning")
                print(f"   Agents mentioned: {agents_mentioned}/{len(test['primary_agents'])}")
                print(f"   Has reasoning: {has_reasoning}")
                results.append(False)
                
        except Exception as e:
            print(f"❌ ERROR: {e}")
            results.append(False)
    
    # Summary
    passed = sum(results)
    total = len(results)
    print(f"\n🧠 AGENT SELECTION LOGIC TEST RESULTS")
    print(f"Passed: {passed}/{total} ({passed/total*100:.1f}%)")
    
    return passed == total

def main():
    """Run all orchestrator coordination tests"""
    
    print("🎯 ORCHESTRATOR COORDINATION COMPREHENSIVE TEST SUITE")
    print("=" * 70)
    
    # Run all test suites
    test_results = []
    
    # Test 1: Agent Routing
    test_results.append(test_orchestrator_agent_routing())
    
    # Test 2: Workflow Coordination  
    test_results.append(test_orchestrator_workflow_coordination())
    
    # Test 3: Agent Selection Logic
    test_results.append(test_orchestrator_agent_selection_logic())
    
    # Final Summary
    passed_suites = sum(test_results)
    total_suites = len(test_results)
    
    print(f"\n🎯 FINAL ORCHESTRATOR TEST RESULTS")
    print("=" * 70)
    print(f"Test Suites Passed: {passed_suites}/{total_suites}")
    print(f"Overall Success Rate: {passed_suites/total_suites*100:.1f}%")
    
    if passed_suites == total_suites:
        print("🎉 ALL ORCHESTRATOR COORDINATION TESTS PASSED!")
        print("✅ Orchestrator is ready for production multi-agent coordination")
    else:
        print("⚠️  Some orchestrator coordination tests failed")
        print("🔧 Review failed tests and enhance orchestrator logic")
    
    return passed_suites == total_suites

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
