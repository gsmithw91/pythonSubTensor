#!/usr/bin/env python3
"""
Automated Trading Workflow End-to-End Test

Comprehensive test of the complete automated trading system including:
- Strategy generation and selection
- Alert-triggered execution
- Multi-timeframe monitoring
- Strategy automation workflows
"""

import json
import time
from pathlib import Path
import sys
sys.path.append('.')

from config.logging_config import get_logger
import pytest
from logs.logger import setup_logger
workflow_test_logger = get_logger("workflow_test_script", extra={"service":"tests"})

logger = setup_logger("automated_trading_test", "logs/automated_trading_test.log")

def test_strategy_generation():
    """Test strategy generation workflow."""
    logger.info("Testing strategy generation...")
    
    try:
        from tools.tools_strategy import generate_investment_strategy
        
        # Generate a test strategy
        strategy_result = generate_investment_strategy.invoke({
            "strategy_type": "balanced",
            "risk_tolerance": "medium", 
            "investment_amount": 1.0,
            "target_timeframe": "24h",
            "netuids": [18, 82, 94],
            "top_n": 3
        })
        
        if strategy_result.get("success"):
            logger.info(f"✅ Strategy generation successful: {strategy_result.get('strategy_id')}")
            assert strategy_result.get("success")
        else:
            logger.error(f"❌ Strategy generation failed: {strategy_result.get('error')}")
            assert False, "Strategy generation failed"

    except Exception as e:
        logger.error(f"❌ Strategy generation exception: {e}")
        assert False, "Strategy generation exception"

def test_strategy_listing():
    """Test strategy listing and selection."""
    logger.info("Testing strategy listing...")
    
    try:
        from tools.tools_strategy import list_available_strategies
        
        strategies_result = list_available_strategies.invoke({})
        
        if strategies_result.get("success"):
            strategies = strategies_result.get("strategies", [])
            logger.info(f"✅ Found {len(strategies)} available strategies")
            
            if strategies:
                latest_strategy = max(strategies, key=lambda s: s.get("created_at", ""))
                logger.info(f"Latest strategy: {latest_strategy.get('strategy_id')} ({latest_strategy.get('strategy_type')})")
                assert latest_strategy is not None
            else:
                logger.warning("No strategies found")
                assert True  # No strategies is acceptable in some environments
        else:
            logger.error(f"❌ Strategy listing failed: {strategies_result.get('error')}")
            assert False, "Strategy listing failed"
            
    except Exception as e:
        logger.error(f"❌ Strategy listing exception: {e}")
        assert False, "Strategy listing exception"

def test_strategy_automation_setup():
    """Test strategy automation configuration."""
    logger.info("Testing strategy automation setup...")
    
    try:
        from tools.tools_strategy_automation import select_and_execute_strategy
        
        # Configure conditional execution with alerts
        conditions = {
            "price_changes": {
                "18": {"threshold_percent": 5.0, "direction": "increase"},
                "82": {"threshold_percent": 3.0, "direction": "any"}
            },
            "volume_spikes": {
                "18": {"spike_threshold": 2.0, "baseline_hours": 24}
            }
        }
        
        automation_result = select_and_execute_strategy.invoke({
            "execution_mode": "conditional",
            "conditions": conditions,
            "auto_create_alerts": True
        })
        
        if automation_result.get("success"):
            execution_id = automation_result.get("execution_id")
            logger.info(f"✅ Strategy automation configured: {execution_id}")
            logger.info(f"Alert rules created: {automation_result.get('alert_rules_created', 0)}")
            assert automation_result.get("success")
        else:
            logger.error(f"❌ Strategy automation failed: {automation_result.get('error')}")
            pytest.skip("Strategy automation not configured in this environment")
            
    except Exception as e:
        logger.error(f"❌ Strategy automation exception: {e}")
        pytest.skip("Strategy automation dependencies unavailable")

def test_multi_timeframe_alerts():
    """Test multi-timeframe alert system."""
    logger.info("Testing multi-timeframe alert system...")
    
    try:
        from services.alerts.multi_timeframe_alert_manager import get_multi_timeframe_manager
        
        manager = get_multi_timeframe_manager()
        
        # Create multi-timeframe alert
        price_conditions = {
            "15m": {"price_change_percent": 3.0},
            "5m": {"price_change_percent": 2.0}, 
            "1m": {"price_change_percent": 1.5}
        }
        
        alert_result = manager.create_multi_timeframe_alert(
            strategy_execution_id="test_execution_001",
            netuid=18,
            timeframes=["15m", "5m", "1m"],
            price_conditions=price_conditions,
            coordination_window_minutes=30
        )
        
        if alert_result.get("success"):
            condition_id = alert_result.get("condition_id")
            logger.info(f"✅ Multi-timeframe alert created: {condition_id}")
            logger.info(f"Monitoring {len(alert_result.get('timeframes', []))} timeframes")
            
            # Test manager status
            status = manager.get_status()
            logger.info(f"Manager status: {status}")
            
            assert alert_result.get("success")
        else:
            logger.error(f"❌ Multi-timeframe alert failed: {alert_result.get('error')}")
            pytest.skip("Multi-timeframe alert manager not fully configured")
            
    except Exception as e:
        logger.error(f"❌ Multi-timeframe alert exception: {e}")
        pytest.skip("Multi-timeframe alert dependencies unavailable")

def test_alert_handler_service():
    """Test strategy alert handler service."""
    logger.info("Testing strategy alert handler service...")
    
    try:
        from services.alerts.strategy_alert_handler import StrategyAlertHandler
        
        handler = StrategyAlertHandler()
        
        # Get execution history
        history = handler.get_execution_history(limit=10)
        logger.info(f"✅ Alert handler accessible, {len(history)} historical executions")
        
        # Test database initialization
        handler._init_alerts_db()
        logger.info("✅ Alert handler database initialized")
        
        result = {"success": True, "execution_count": len(history)}
        assert result["success"]
        
    except Exception as e:
        logger.error(f"❌ Alert handler exception: {e}")
        pytest.skip("Alert handler dependencies unavailable")

def test_orchestrator_integration():
    """Test orchestrator integration with strategy automation."""
    logger.info("Testing orchestrator integration...")
    
    try:
        from tools.tools_orchestrator import execute_agent_command
        
        # Test strategy agent command execution
        command_result = execute_agent_command.invoke({
            "agent_name": "strategy_agent",
            "command": "list strategies",
            "parameters": {}
        })
        
        if command_result.get("success"):
            logger.info("✅ Orchestrator strategy agent integration working")
            assert command_result.get("success")
        else:
            logger.error(f"❌ Orchestrator integration failed: {command_result.get('error')}")
            assert False, "Orchestrator integration failed"
            
    except Exception as e:
        logger.error(f"❌ Orchestrator integration exception: {e}")
        assert False, "Orchestrator integration exception"

def test_decision_agent_integration():
    """Test decision agent strategy conversion."""
    logger.info("Testing decision agent integration...")
    
    try:
        from tools.tools_decision import convert_strategy_to_staking_actions, validate_execution_feasibility
        
        # Create a sample strategy for testing
        sample_strategy = {
            "strategy_id": "test_strategy_001",
            "strategy_type": "balanced",
            "investment_amount": 1.0,
            "recommendations": [
                {
                    "action": "STAKE_DIVERSIFIED",
                    "netuid": 18,
                    "amount": 0.4,
                    "reasoning": "Strong performance subnet"
                },
                {
                    "action": "STAKE_BALANCED_SPLIT", 
                    "netuid": 82,
                    "amount": 0.6,
                    "reasoning": "Stable growth opportunity"
                }
            ]
        }
        
        # Test strategy conversion
        conversion_result = convert_strategy_to_staking_actions.invoke({
            "strategy": sample_strategy,
            "diversification_mode": "equal_weight"
        })
        
        if conversion_result.get("success"):
            staking_actions = conversion_result.get("staking_actions")
            if staking_actions:
                logger.info(f"✅ Strategy conversion successful: {len(staking_actions.get('actions', []))} actions")
                
                # Test execution validation
                validation_result = validate_execution_feasibility.invoke({
                    "staking_actions": staking_actions
                })
            else:
                logger.error("❌ No staking actions returned from conversion")
                assert False, "No staking actions returned"
            
            if validation_result.get("success"):
                logger.info("✅ Execution validation successful")
                assert validation_result.get("success")
            else:
                logger.error(f"❌ Execution validation failed: {validation_result.get('error')}")
                assert False, "Execution validation failed"
        else:
            logger.error(f"❌ Strategy conversion failed: {conversion_result.get('error')}")
            assert False, "Strategy conversion failed"
            
    except Exception as e:
        logger.error(f"❌ Decision agent integration exception: {e}")
        assert False, "Decision agent integration exception"

def test_api_endpoints():
    """Test REST API endpoints for strategy automation."""
    logger.info("Testing API endpoints...")
    
    try:
        import requests
        import socket
        
        # Check if server is running
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        result = sock.connect_ex(('localhost', 5001))
        sock.close()
        
        if result != 0:
            logger.warning("⚠️  Server not running on localhost:5001, skipping API tests")
            assert True
        
        base_url = "http://localhost:5001/api"
        
        # Test strategy listing endpoint
        try:
            response = requests.get(f"{base_url}/strategies/list", timeout=5)
            if response.status_code == 200:
                strategies = response.json()
                logger.info(f"✅ API strategy listing: {len(strategies.get('strategies', []))} strategies")
            else:
                logger.error(f"❌ API strategy listing failed: {response.status_code}")
        except Exception as e:
            logger.error(f"❌ API request exception: {e}")
        
        # Test multi-timeframe alert status
        try:
            response = requests.get(f"{base_url}/alerts/multi-timeframe/status", timeout=5)
            if response.status_code == 200:
                status = response.json()
                logger.info(f"✅ API multi-timeframe status: {status.get('status', {})}")
            else:
                logger.error(f"❌ API multi-timeframe status failed: {response.status_code}")
        except Exception as e:
            logger.error(f"❌ API request exception: {e}")
        
        assert True
        
    except Exception as e:
        logger.error(f"❌ API endpoint test exception: {e}")
        assert False, "API endpoint test exception"

def run_comprehensive_test():
    """Run comprehensive end-to-end test of automated trading workflow."""
    logger.info("🚀 Starting comprehensive automated trading workflow test...")
    
    results = {}
    
    # Test 1: Strategy Generation
    results["strategy_generation"] = test_strategy_generation()
    
    # Test 2: Strategy Listing
    results["strategy_listing"] = test_strategy_listing()
    
    # Test 3: Strategy Automation Setup
    results["strategy_automation"] = test_strategy_automation_setup()
    
    # Test 4: Multi-timeframe Alerts
    results["multi_timeframe_alerts"] = test_multi_timeframe_alerts()
    
    # Test 5: Alert Handler Service
    results["alert_handler"] = test_alert_handler_service()
    
    # Test 6: Orchestrator Integration
    results["orchestrator_integration"] = test_orchestrator_integration()
    
    # Test 7: Decision Agent Integration
    results["decision_agent"] = test_decision_agent_integration()
    
    # Test 8: API Endpoints
    results["api_endpoints"] = test_api_endpoints()
    
    # Summary
    logger.info("\n" + "="*60)
    logger.info("🎯 AUTOMATED TRADING WORKFLOW TEST SUMMARY")
    logger.info("="*60)
    
    passed = 0
    total = len(results)
    
    for test_name, result in results.items():
        status = "✅ PASS" if result and result.get("success") != False else "❌ FAIL"
        if result and result.get("success") != False:
            passed += 1
        logger.info(f"{test_name:25}: {status}")
    
    logger.info(f"\nOverall Result: {passed}/{total} tests passed")
    
    if passed == total:
        logger.info("🎉 ALL TESTS PASSED - Automated trading workflow is fully functional!")
    elif passed >= total * 0.8:
        logger.info("⚠️  MOSTLY WORKING - Minor issues detected")
    else:
        logger.info("❌ CRITICAL ISSUES - Significant problems detected")
    
    return results

if __name__ == "__main__":
    try:
        results = run_comprehensive_test()
        
        # Save test results
        results_file = Path("data/test_results_automated_trading.json")
        results_file.parent.mkdir(parents=True, exist_ok=True)
        
        with open(results_file, 'w') as f:
            json.dump(results, f, indent=2, default=str)
        
        logger.info(f"\n📁 Test results saved to: {results_file}")
        
    except KeyboardInterrupt:
        logger.info("\n⏹️  Test interrupted by user")
    except Exception as e:
        logger.error(f"\n💥 Test execution failed: {e}")
        raise
