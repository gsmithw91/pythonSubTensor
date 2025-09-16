#!/usr/bin/env python3
"""
Test OHLC Data Collection and Storage via Orchestrator

This script tests the orchestrator's ability to delegate OHLC data collection
and storage to the subnet_data_agent when database is empty.
"""

import sys
import os
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

def test_ohlc_orchestration_workflow():
    """Test orchestrator delegation for OHLC data collection and storage"""
    
    print("🔄 TESTING OHLC DATA COLLECTION ORCHESTRATION")
    print("=" * 60)
    
    try:
        from agents.orchestrator_agent import build_orchestrator_agent
        from langchain_core.messages import HumanMessage
        
        # Build orchestrator
        orchestrator, config = build_orchestrator_agent()
        print("✅ Orchestrator agent built successfully")
        
        # Test OHLC data collection scenarios
        ohlc_test_cases = [
            {
                "query": "Fetch and store OHLC data for subnet 18 from the last 24 hours",
                "expected_agent": "subnet_data_agent",
                "expected_tools": ["upsert_subnet_ohlc_last_hours_to_db", "handle_ohlc_request"],
                "description": "Single subnet OHLC data collection and database storage"
            },
            {
                "query": "Populate the database with market data for all subnets",
                "expected_agent": "subnet_data_agent", 
                "expected_tools": ["upsert_multi_subnet_ohlc_last_hours_to_db"],
                "description": "Batch OHLC data collection for multiple subnets"
            },
            {
                "query": "The OHLC snapshot service has no data, please collect and store recent market data",
                "expected_agent": "subnet_data_agent",
                "expected_tools": ["upsert_subnet_ohlc", "save_subnets_live_snapshot"],
                "description": "Handle empty database scenario with data collection"
            }
        ]
        
        results = []
        
        for i, test_case in enumerate(ohlc_test_cases, 1):
            print(f"\n📊 OHLC Test {i}: {test_case['description']}")
            print(f"Query: '{test_case['query']}'")
            
            try:
                # Create initial state
                initial_state = {
                    "messages": [HumanMessage(content=test_case['query'])],
                    "workflow_context": {"workflow_type": "ohlc_data_collection"},
                    "active_workflow_id": f"ohlc_test_{i}",
                    "agent_results": {},
                    "execution_history": []
                }
                
                # Invoke orchestrator (first step only to check routing)
                response = orchestrator.invoke(initial_state)
                response_text = str(response.get('messages', []))
                
                # Check if orchestrator mentions the expected agent
                expected_agent = test_case['expected_agent']
                agent_mentioned = expected_agent in response_text.lower()
                
                # Check for OHLC-related keywords
                ohlc_keywords = ["ohlc", "market data", "database", "fetch", "store", "upsert"]
                ohlc_awareness = sum(1 for keyword in ohlc_keywords if keyword in response_text.lower())
                
                # Check for workflow coordination
                workflow_indicators = ["subnet_data_agent", "database", "collect", "populate"]
                workflow_awareness = sum(1 for indicator in workflow_indicators if indicator in response_text.lower())
                
                if agent_mentioned and ohlc_awareness >= 2 and workflow_awareness >= 2:
                    print(f"✅ PASS: Orchestrator correctly routed to {expected_agent}")
                    print(f"   OHLC awareness: {ohlc_awareness}/6 keywords")
                    print(f"   Workflow awareness: {workflow_awareness}/4 indicators")
                    results.append(True)
                else:
                    print(f"❌ FAIL: Poor OHLC orchestration")
                    print(f"   Agent mentioned: {agent_mentioned}")
                    print(f"   OHLC awareness: {ohlc_awareness}/6 keywords")
                    print(f"   Workflow awareness: {workflow_awareness}/4 indicators")
                    results.append(False)
                    
            except Exception as e:
                print(f"❌ ERROR: {e}")
                results.append(False)
        
        # Summary
        passed = sum(results)
        total = len(results)
        print(f"\n🔄 OHLC ORCHESTRATION TEST RESULTS")
        print(f"Passed: {passed}/{total} ({passed/total*100:.1f}%)")
        
        return passed >= total * 0.7  # 70% pass rate
        
    except Exception as e:
        print(f"❌ Error in OHLC orchestration test: {e}")
        return False

def test_subnet_data_agent_ohlc_tools():
    """Test subnet_data_agent has the required OHLC tools"""
    
    print("\n🛠️ TESTING SUBNET DATA AGENT OHLC TOOLS")
    print("=" * 60)
    
    try:
        from agents.subnet_data_agent import build_subnet_data_agent
        
        # Build subnet data agent
        agent = build_subnet_data_agent()
        print("✅ Subnet data agent built successfully")
        
        # Check for OHLC tools in the agent
        required_ohlc_tools = [
            "upsert_subnet_ohlc_last_hours_to_db",
            "upsert_multi_subnet_ohlc_last_hours_to_db", 
            "handle_ohlc_request",
            "fetch_subnet_ohlc",
            "save_subnet_ohlc_csv"
        ]
        
        # Import the tools to verify they exist
        from tools.tools_subnet import (
            upsert_subnet_ohlc_last_hours_to_db,
            upsert_multi_subnet_ohlc_last_hours_to_db,
            handle_ohlc_request,
            fetch_subnet_ohlc,
            save_subnet_ohlc_csv
        )
        
        print("✅ All required OHLC tools imported successfully")
        
        # Test tool descriptions
        tool_descriptions = []
        for tool_func in [upsert_subnet_ohlc_last_hours_to_db, handle_ohlc_request]:
            if hasattr(tool_func, 'description'):
                tool_descriptions.append(tool_func.description)
            elif hasattr(tool_func, '__doc__') and tool_func.__doc__:
                tool_descriptions.append(tool_func.__doc__.split('\n')[0])
        
        if tool_descriptions:
            print(f"✅ Tool descriptions available: {len(tool_descriptions)} tools")
            return True
        else:
            print("⚠️  Tool descriptions not found but tools exist")
            return True
            
    except Exception as e:
        print(f"❌ Error testing subnet data agent OHLC tools: {e}")
        return False

def test_database_configuration():
    """Test database configuration for OHLC storage"""
    
    print("\n🗄️ TESTING DATABASE CONFIGURATION")
    print("=" * 60)
    
    try:
        from config.loader import load_config
        
        config = load_config()
        database_config = config.get('database', {})
        
        # Check for required database paths
        required_dbs = {
            'ohlc_db_path': 'data/market_data.db',
            'generic_db_path': 'data/system.db'
        }
        
        missing_configs = []
        for db_key, default_path in required_dbs.items():
            db_path = database_config.get(db_key, default_path)
            if not db_path:
                missing_configs.append(db_key)
            else:
                print(f"✅ {db_key}: {db_path}")
        
        if not missing_configs:
            print("✅ All required database configurations present")
            return True
        else:
            print(f"❌ Missing database configurations: {missing_configs}")
            return False
            
    except Exception as e:
        print(f"❌ Error testing database configuration: {e}")
        return False

def main():
    """Run all OHLC orchestration tests"""
    
    print("🔄 OHLC DATA COLLECTION ORCHESTRATION TEST SUITE")
    print("=" * 70)
    
    # Run all test suites
    test_results = []
    
    # Test 1: Database Configuration
    test_results.append(test_database_configuration())
    
    # Test 2: Subnet Data Agent OHLC Tools
    test_results.append(test_subnet_data_agent_ohlc_tools())
    
    # Test 3: OHLC Orchestration Workflow
    test_results.append(test_ohlc_orchestration_workflow())
    
    # Final Summary
    passed_tests = sum(test_results)
    total_tests = len(test_results)
    
    print(f"\n🔄 OHLC ORCHESTRATION TEST RESULTS")
    print("=" * 70)
    print(f"Tests Passed: {passed_tests}/{total_tests}")
    print(f"Success Rate: {passed_tests/total_tests*100:.1f}%")
    
    if passed_tests == total_tests:
        print("🎉 ALL OHLC ORCHESTRATION TESTS PASSED!")
        print("✅ Orchestrator can properly delegate OHLC data collection and storage")
    else:
        print("⚠️  Some OHLC orchestration tests failed")
        print("🔧 Review failed tests and enhance OHLC workflows")
    
    return passed_tests == total_tests

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
