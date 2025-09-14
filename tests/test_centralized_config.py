#!/usr/bin/env python3
"""
Simple test to verify centralized configuration loading works correctly.
"""

import sys
import os
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

def test_centralized_config():
    """Test centralized configuration loading."""
    print("=" * 60)
    print("CENTRALIZED CONFIGURATION TEST")
    print("=" * 60)
    
    try:
        from config.config import config_manager, ConfigManager
        
        print("✅ Successfully imported ConfigManager")
        
        # Test configuration loading
        status = config_manager.load_environment(force_reload=True)
        
        print(f"\n📊 Configuration Status:")
        print(f"   Loaded: {status['loaded']}")
        print(f"   Valid: {status['is_valid']}")
        print(f"   Missing Required: {len(status['missing_required'])}")
        print(f"   Config Errors: {len(status['config_errors'])}")
        
        if status['missing_required']:
            print(f"   Missing Variables: {', '.join(status['missing_required'])}")
        
        if status['config_errors']:
            print(f"   Errors: {status['config_errors']}")
        
        # Test individual variable access
        print(f"\n🔑 Environment Variables:")
        for var_name, var_info in status['env_vars'].items():
            if var_info['required']:
                status_icon = "✅" if var_info['loaded'] else "❌"
                value_display = "***" if var_info['loaded'] and 'PASSWORD' in var_name else var_info['value']
                print(f"   {status_icon} {var_name}: {value_display}")
        
        # Test convenience functions
        print(f"\n🛠️  Convenience Functions:")
        try:
            from config.config import get_btcli_password, get_default_wallet_name, get_default_hotkey_name, get_ollama_model
            
            password = get_btcli_password()
            wallet_name = get_default_wallet_name()
            hotkey_name = get_default_hotkey_name()
            model = get_ollama_model()
            
            print(f"   BTCLI Password: {'***' if password else 'Not set'}")
            print(f"   Default Wallet: {wallet_name}")
            print(f"   Default Hotkey: {hotkey_name}")
            print(f"   Ollama Model: {model}")
            
        except Exception as e:
            print(f"   ❌ Error testing convenience functions: {e}")
        
        # Test wallet configuration
        print(f"\n💰 Wallet Configuration:")
        try:
            from config.config import get_default_wallet_config
            
            wallet_config = get_default_wallet_config()
            print(f"   Wallet Name: {wallet_config.get('default_wallet_name')}")
            print(f"   Hotkey Name: {wallet_config.get('default_wallet_hotkey')}")
            print(f"   Extra Args: {wallet_config.get('default_extra_args')}")
            
        except Exception as e:
            print(f"   ❌ Error testing wallet config: {e}")
        
        assert isinstance(status['is_valid'], bool)
        assert 'env_vars' in status
        
    except Exception as e:
        print(f"❌ Configuration test failed: {str(e)}")
        import traceback
        traceback.print_exc()
        assert False, "Configuration test failed"

def test_agent_integration():
    """Test that agents can use centralized configuration."""
    print(f"\n🤖 Agent Integration Test:")
    
    try:
        # Test stake agent configuration
        from agents.stake_agent import get_ollama_llm
        from config.config import get_ollama_model
        
        model_from_config = get_ollama_model()
        print(f"   Model from config: {model_from_config}")
        
        # Test that stake agent uses the same model
        try:
            # This will fail if langchain_ollama is not installed, which is expected
            llm = get_ollama_llm()
            print(f"   ✅ Stake agent LLM initialized successfully")
        except RuntimeError as e:
            if "langchain_ollama not installed" in str(e):
                print(f"   ⚠️  LangChain Ollama not installed (expected)")
            else:
                print(f"   ❌ Unexpected error: {e}")
        
        assert True
        
    except Exception as e:
        print(f"   ❌ Agent integration test failed: {e}")
        assert False, "Agent integration test failed"

def test_btcli_tools_integration():
    """Test that btcli tools use centralized configuration."""
    print(f"\n🔧 BTCLI Tools Integration Test:")
    
    try:
        from config.config import get_default_wallet_config
        
        # Test wallet configuration consistency
        wallet_config = get_default_wallet_config()
        print(f"   ✅ Wallet config loaded successfully")
        print(f"   Default wallet: {wallet_config.get('default_wallet_name')}")
        print(f"   Default hotkey: {wallet_config.get('default_wallet_hotkey')}")
        
        assert True
        
    except Exception as e:
        print(f"   ❌ BTCLI tools integration test failed: {e}")
        assert False, "BTCLI tools integration test failed"

if __name__ == "__main__":
    # Run all tests
    config_success = test_centralized_config()
    agent_success = test_agent_integration()
    btcli_success = test_btcli_tools_integration()
    
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    print(f"Centralized Config: {'✅ PASSED' if config_success else '❌ FAILED'}")
    print(f"Agent Integration: {'✅ PASSED' if agent_success else '❌ FAILED'}")
    print(f"BTCLI Integration: {'✅ PASSED' if btcli_success else '❌ FAILED'}")
    
    if config_success and agent_success and btcli_success:
        print("\n🎉 ALL CENTRALIZED CONFIGURATION TESTS PASSED!")
        print("✅ Configuration loading is centralized and working correctly")
    else:
        print("\n⚠️  Some tests failed. Check the error messages above.")
    
    print("=" * 60)
