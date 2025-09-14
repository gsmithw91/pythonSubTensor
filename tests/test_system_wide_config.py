#!/usr/bin/env python3
"""
System-wide configuration consistency test.
Verifies all agents and tools use centralized configuration correctly.
"""

import sys
import os
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

def test_configuration_consistency():
    """Test configuration consistency across all system components."""
    print("=" * 70)
    print("SYSTEM-WIDE CONFIGURATION CONSISTENCY TEST")
    print("=" * 70)
    
    results = {}
    
    # Test 1: Centralized Config Manager
    print("\n🔧 Testing Centralized Config Manager...")
    try:
        from config.config import config_manager, get_default_wallet_name, get_default_hotkey_name
        
        status = config_manager.validate_configuration()
        wallet_name = get_default_wallet_name()
        hotkey_name = get_default_hotkey_name()
        
        print(f"   ✅ Config validation: {'VALID' if status['is_valid'] else 'INVALID'}")
        print(f"   ✅ Wallet name: {wallet_name}")
        print(f"   ✅ Hotkey name: {hotkey_name}")
        
        results['config_manager'] = True
        
    except Exception as e:
        print(f"   ❌ Config manager test failed: {e}")
        results['config_manager'] = False
    
    # Test 2: Stake Agent Configuration
    print("\n🎯 Testing Stake Agent Configuration...")
    try:
        from agents.stake_agent import build_stake_agent, get_ollama_llm
        from config.config import get_ollama_model
        
        # Test model consistency
        config_model = get_ollama_model()
        print(f"   ✅ Model from config: {config_model}")
        
        # Test stake agent can be built
        agent = build_stake_agent()
        print(f"   ✅ Stake agent built successfully")
        
        results['stake_agent'] = True
        
    except Exception as e:
        print(f"   ❌ Stake agent test failed: {e}")
        results['stake_agent'] = False
    
    # Test 3: BTCLI Tools Configuration
    print("\n🔨 Testing BTCLI Tools Configuration...")
    try:
        from config.config import get_default_wallet_config
        
        wallet_config = get_default_wallet_config()
        expected_keys = ['default_wallet_name', 'default_wallet_hotkey', 'default_extra_args']
        
        for key in expected_keys:
            if key in wallet_config:
                print(f"   ✅ {key}: {wallet_config[key]}")
            else:
                print(f"   ❌ Missing key: {key}")
                raise ValueError(f"Missing wallet config key: {key}")
        
        results['btcli_tools'] = True
        
    except Exception as e:
        print(f"   ❌ BTCLI tools test failed: {e}")
        results['btcli_tools'] = False
    
    # Test 4: Orchestrator Configuration
    print("\n🎭 Testing Orchestrator Configuration...")
    try:
        from tools.tools_orchestrator import _execute_stake_agent_direct
        from config.config import get_default_wallet_name
        
        # Test orchestrator can access configuration
        wallet_name = get_default_wallet_name()
        print(f"   ✅ Orchestrator can access wallet name: {wallet_name}")
        
        # Test orchestrator function is callable
        if callable(_execute_stake_agent_direct):
            print(f"   ✅ Orchestrator stake execution function available")
        
        results['orchestrator'] = True
        
    except Exception as e:
        print(f"   ❌ Orchestrator test failed: {e}")
        results['orchestrator'] = False
    
    # Test 5: Enhanced Stake Tools Configuration
    print("\n⚡ Testing Enhanced Stake Tools Configuration...")
    try:
        from tools.tools_stake_enhanced import get_portfolio_status
        
        # Test enhanced tools are importable and callable
        if callable(get_portfolio_status):
            print(f"   ✅ Enhanced stake tools available")
        
        results['enhanced_tools'] = True
        
    except Exception as e:
        print(f"   ❌ Enhanced tools test failed: {e}")
        results['enhanced_tools'] = False
    
    # Test 6: Cross-Component Consistency
    print("\n🔄 Testing Cross-Component Consistency...")
    try:
        from config.config import get_default_wallet_name, get_default_hotkey_name, get_default_wallet_config
        
        # Get values from different sources
        direct_wallet = get_default_wallet_name()
        direct_hotkey = get_default_hotkey_name()
        config_wallet = get_default_wallet_config()
        
        # Check consistency
        if direct_wallet == config_wallet['default_wallet_name']:
            print(f"   ✅ Wallet name consistency: {direct_wallet}")
        else:
            raise ValueError("Wallet name inconsistency")
        
        if direct_hotkey == config_wallet['default_wallet_hotkey']:
            print(f"   ✅ Hotkey name consistency: {direct_hotkey}")
        else:
            raise ValueError("Hotkey name inconsistency")
        
        results['consistency'] = True
        
    except Exception as e:
        print(f"   ❌ Consistency test failed: {e}")
        results['consistency'] = False
    
    # Ensure all checks passed
    assert all(results.values()), f"Failed components: {[k for k,v in results.items() if not v]}"

def test_environment_variable_loading():
    """Test environment variable loading from .env file."""
    print("\n📁 Testing Environment Variable Loading...")
    
    try:
        from config.config import config_manager
        
        # Force reload to test .env file loading
        status = config_manager.load_environment(force_reload=True)
        
        required_vars = ['BTCLI_PASSWORD', 'COLDKEY_WALLET_NAME', 'HOTKEY_WALLET_NAME', 'OLLAMA_MODEL']
        loaded_vars = []
        missing_vars = []
        
        for var in required_vars:
            if var in status['env_vars'] and status['env_vars'][var]['loaded']:
                loaded_vars.append(var)
                value_display = "***" if 'PASSWORD' in var else status['env_vars'][var]['value']
                print(f"   ✅ {var}: {value_display}")
            else:
                missing_vars.append(var)
                print(f"   ❌ {var}: Not loaded")
        
        success = len(missing_vars) == 0
        print(f"   📊 Summary: {len(loaded_vars)}/{len(required_vars)} required variables loaded")
        assert success, f"Missing required vars: {missing_vars}"
        
    except Exception as e:
        print(f"   ❌ Environment loading test failed: {e}")
        assert False, f"Environment loading test failed: {e}"

if __name__ == "__main__":
    # Run configuration consistency tests
    config_results = test_configuration_consistency()
    env_success = test_environment_variable_loading()
    
    # Summary
    print("\n" + "=" * 70)
    print("SYSTEM-WIDE CONFIGURATION TEST SUMMARY")
    print("=" * 70)
    
    total_tests = len(config_results)
    passed_tests = sum(config_results.values())
    
    for component, success in config_results.items():
        status = "✅ PASSED" if success else "❌ FAILED"
        print(f"{component.replace('_', ' ').title():<25}: {status}")
    
    env_status = "✅ PASSED" if env_success else "❌ FAILED"
    print(f"{'Environment Loading':<25}: {env_status}")
    
    overall_success = passed_tests == total_tests and env_success
    
    if overall_success:
        print(f"\n🎉 ALL SYSTEM-WIDE CONFIGURATION TESTS PASSED!")
        print(f"✅ Configuration is centralized and consistent across all components")
        print(f"✅ Environment variables are loaded correctly")
        print(f"✅ All agents and tools use the same configuration source")
    else:
        failed_count = total_tests - passed_tests + (0 if env_success else 1)
        print(f"\n⚠️  {failed_count} test(s) failed. Review error messages above.")
    
    print("=" * 70)
    
    # Exit with appropriate code
    sys.exit(0 if overall_success else 1)
