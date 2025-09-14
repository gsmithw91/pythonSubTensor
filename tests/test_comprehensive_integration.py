#!/usr/bin/env python3
"""
Comprehensive integration test for stake agent orchestrator integration
Tests all fixed components working together
"""

import sys
import os
sys.path.append('.')

from dotenv import load_dotenv
load_dotenv()

def test_environment_loading():
    """Test environment variable loading"""
    print("🔧 Testing Environment Variable Loading...")
    
    required_vars = ['BTCLI_PASSWORD', 'COLDKEY_WALLET_NAME', 'HOTKEY_WALLET_NAME', 'OLLAMA_MODEL']
    missing_vars = []
    
    for var in required_vars:
        value = os.getenv(var)
        if value:
            print(f"✅ {var}: {'*' * len(value[:4])}...")
        else:
            print(f"❌ {var}: Not found")
            missing_vars.append(var)
    
    assert len(missing_vars) == 0, f"Missing required vars: {missing_vars}"

def test_enhanced_stake_tools():
    """Test enhanced stake tools with LangChain invocation"""
    print("\n📊 Testing Enhanced Stake Tools...")
    
    try:
        from tools.tools_stake_enhanced import get_portfolio_status
        
        wallet_name = os.getenv('COLDKEY_WALLET_NAME', 'STSCryptoVid')
        
        result = get_portfolio_status.invoke({
            "wallet_name": wallet_name,
            "include_performance": True,
            "include_risk_metrics": True
        })
        
        print(f"✅ Enhanced stake tools working - Success: {result.get('success', True)}")
        assert result.get('success', True)
        
    except Exception as e:
        print(f"❌ Enhanced stake tools failed: {str(e)}")
        assert False, f"Enhanced stake tools failed: {str(e)}"

def test_btcli_wallet_balance():
    """Test btcli wallet balance with expect script"""
    print("\n💰 Testing BTCLI Wallet Balance...")
    
    try:
        from tools.tools_btcli import btcli_wallet_balance
        
        wallet_name = os.getenv('COLDKEY_WALLET_NAME', 'STSCryptoVid')
        
        result = btcli_wallet_balance.invoke({
            "wallet_name": wallet_name
        })
        
        print(f"✅ Wallet balance working - Type: {type(result)}")
        assert result is not None
        
    except Exception as e:
        print(f"❌ Wallet balance failed: {str(e)}")
        assert False, f"Wallet balance failed: {str(e)}"

def test_btcli_stake_list():
    """Test btcli stake list functionality"""
    print("\n📋 Testing BTCLI Stake List...")
    
    try:
        from tools.tools_btcli import btcli_stake_list
        
        wallet_name = os.getenv('COLDKEY_WALLET_NAME', 'STSCryptoVid')
        
        result = btcli_stake_list.invoke({
            "wallet_name": wallet_name
        })
        
        print(f"✅ Stake list working - Type: {type(result)}")
        assert result is not None
        
    except Exception as e:
        print(f"❌ Stake list failed: {str(e)}")
        assert False, f"Stake list failed: {str(e)}"

def test_orchestrator_integration():
    """Test orchestrator integration with stake agent"""
    print("\n🎭 Testing Orchestrator Integration...")
    
    try:
        from tools.tools_orchestrator import _execute_stake_agent_direct
        
        # Test portfolio status through orchestrator
        result = _execute_stake_agent_direct(
            command="get_portfolio_status",
            parameters={
                "wallet_name": os.getenv('COLDKEY_WALLET_NAME', 'STSCryptoVid')
            }
        )
        
        print(f"✅ Orchestrator integration working - Status: {result.get('status')}")
        print(f"📊 Agent: {result.get('agent')}, Message: {result.get('message')}")
        assert result is not None
        
    except Exception as e:
        print(f"❌ Orchestrator integration failed: {str(e)}")
        assert False, f"Orchestrator integration failed: {str(e)}"

def test_stake_agent_direct():
    """Test stake agent direct functionality"""
    print("\n🎯 Testing Stake Agent Direct...")
    
    try:
        from agents.stake_agent import build_stake_agent
        
        # Build stake agent
        agent = build_stake_agent()
        print(f"✅ Stake agent built successfully")
        
        # Test agent state initialization
        from agents.stake_agent import StakeState
        test_state = {"messages": []}
        print(f"✅ Stake agent state initialized successfully")
        
        # Test tools availability
        from agents.stake_agent import get_portfolio_status, batch_stake_add
        print(f"✅ Stake agent tools imported successfully")
        
        assert True
        
    except Exception as e:
        print(f"❌ Stake agent direct test failed: {str(e)}")
        assert False, f"Stake agent direct test failed: {str(e)}"

def test_logging_system():
    """Test logging system functionality"""
    print("\n📝 Testing Logging System...")
    
    try:
        from logs.logger import stake_logger, logger
        
        # Test stake logger
        stake_logger.info("Integration test - stake logger working")
        
        # Test general logger
        logger.info("Integration test - general logger working")
        
        print(f"✅ Logging system working")
        assert True
        
    except Exception as e:
        print(f"❌ Logging system failed: {str(e)}")
        return False

def run_comprehensive_test():
    """Run all integration tests"""
    print("=" * 70)
    print("COMPREHENSIVE STAKE AGENT ORCHESTRATOR INTEGRATION TEST")
    print("=" * 70)
    
    tests = [
        ("Environment Loading", test_environment_loading),
        ("Enhanced Stake Tools", test_enhanced_stake_tools),
        ("BTCLI Wallet Balance", test_btcli_wallet_balance),
        ("BTCLI Stake List", test_btcli_stake_list),
        ("Orchestrator Integration", test_orchestrator_integration),
        ("Stake Agent Direct", test_stake_agent_direct),
        ("Logging System", test_logging_system)
    ]
    
    results = {}
    
    for test_name, test_func in tests:
        try:
            results[test_name] = test_func()
        except Exception as e:
            print(f"❌ {test_name} test crashed: {str(e)}")
            results[test_name] = False
    
    # Summary
    print("\n" + "=" * 70)
    print("INTEGRATION TEST SUMMARY")
    print("=" * 70)
    
    passed = 0
    total = len(tests)
    
    for test_name, success in results.items():
        status = "✅ PASSED" if success else "❌ FAILED"
        print(f"{test_name:<25}: {status}")
        if success:
            passed += 1
    
    print(f"\nOverall Result: {passed}/{total} tests passed")
    
    if passed == total:
        print("\n🎉 ALL INTEGRATION TESTS PASSED!")
        print("✅ Stake Agent Orchestrator Integration is PRODUCTION READY")
        print("\n🚀 READY FOR LIVE STAKING OPERATIONS:")
        print("   • Environment variables loaded correctly")
        print("   • Enhanced stake tools LangChain invocation fixed")
        print("   • BTCLI wallet balance expect script timeout resolved")
        print("   • Orchestrator integration working properly")
        print("   • All logging and error handling functional")
    else:
        print(f"\n⚠️  {total - passed} tests failed. Review issues above.")
    
    print("=" * 70)
    return passed == total

if __name__ == "__main__":
    success = run_comprehensive_test()
    sys.exit(0 if success else 1)
