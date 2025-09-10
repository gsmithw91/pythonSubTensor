#!/usr/bin/env python3
"""
Test script for services configuration migration from environment variables to YAML

This script validates that:
1. YAML configuration loading works correctly
2. Environment variable fallbacks still function
3. Type conversion works properly
4. All services can still initialize
"""

import os
import sys
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

def test_config_loader():
    """Test the configuration loader functionality."""
    print("Testing Services Configuration Loader...")
    
    try:
        from config.services_config_loader import (
            get_services_config,
            get_services_config_bool,
            get_services_config_int,
            get_services_config_float,
            parse_int_list_from_env_or_config
        )
        print("✅ Configuration loader imports successful")
    except ImportError as e:
        print(f"❌ Failed to import configuration loader: {e}")
        return False
    
    # Test basic configuration loading
    try:
        backend_url = get_services_config("urls.backend_base_url", "BACKEND_BASE_URL", "http://127.0.0.1:5001")
        print(f"✅ Backend URL loaded: {backend_url}")
        
        discord_timeout = get_services_config_int("discord.chat_timeout_seconds", "DISCORD_CHAT_TIMEOUT_SECONDS", 1200)
        print(f"✅ Discord timeout loaded: {discord_timeout}")
        
        discord_enabled = get_services_config_bool("services.discord_bot.enabled", "ENABLE_DISCORD_BOT", True)
        print(f"✅ Discord enabled loaded: {discord_enabled}")
        
        rate_limit = get_services_config_float("rate_limiting.command_rate_limit_seconds", "COMMAND_RATE_LIMIT_SECONDS", 2.0)
        print(f"✅ Rate limit loaded: {rate_limit}")
        
        return True
    except Exception as e:
        print(f"❌ Configuration loading failed: {e}")
        return False

def test_discord_config():
    """Test Discord configuration loading."""
    print("\nTesting Discord Configuration...")
    
    try:
        from services.discord.discord_bot_config import DiscordBotConfig
        
        # Set a test token to avoid ValueError
        os.environ["DISCORD_BOT_TOKEN"] = "test_token_for_config_test"
        
        config = DiscordBotConfig.from_environment()
        print(f"✅ Discord config created successfully")
        print(f"   Backend URL: {config.backend_base_url}")
        print(f"   Chat timeout: {config.chat_timeout_seconds}")
        print(f"   Create threads: {config.create_threads}")
        print(f"   Rate limit: {config.rate_limit_seconds}")
        
        # Clean up test token
        del os.environ["DISCORD_BOT_TOKEN"]
        
        return True
    except Exception as e:
        print(f"❌ Discord configuration test failed: {e}")
        return False

def test_yaml_file_exists():
    """Test that the YAML configuration file exists and is readable."""
    print("\nTesting YAML Configuration File...")
    
    config_path = project_root / "config" / "services" / "services_config.yaml"
    
    if not config_path.exists():
        print(f"❌ YAML config file not found: {config_path}")
        return False
    
    try:
        import yaml
        with open(config_path, 'r') as f:
            config_data = yaml.safe_load(f)
        
        print(f"✅ YAML config file loaded successfully")
        print(f"   Found sections: {list(config_data.keys())}")
        
        # Check for key sections
        required_sections = ['urls', 'services', 'discord', 'models', 'ohlc']
        missing_sections = [s for s in required_sections if s not in config_data]
        
        if missing_sections:
            print(f"⚠️  Missing sections: {missing_sections}")
        else:
            print("✅ All required sections present")
        
        return True
    except Exception as e:
        print(f"❌ YAML config file test failed: {e}")
        return False

def test_env_fallback():
    """Test that environment variable fallbacks still work."""
    print("\nTesting Environment Variable Fallbacks...")
    
    try:
        from config.services_config_loader import get_services_config
        
        # Test with environment variable set
        os.environ["TEST_CONFIG_VAR"] = "test_value_from_env"
        
        value = get_services_config("nonexistent.yaml.path", "TEST_CONFIG_VAR", "default_value")
        
        if value == "test_value_from_env":
            print("✅ Environment variable fallback works")
        else:
            print(f"❌ Environment fallback failed. Got: {value}")
            return False
        
        # Clean up
        del os.environ["TEST_CONFIG_VAR"]
        
        # Test with default value
        value = get_services_config("nonexistent.yaml.path", "NONEXISTENT_ENV_VAR", "default_value")
        
        if value == "default_value":
            print("✅ Default value fallback works")
        else:
            print(f"❌ Default fallback failed. Got: {value}")
            return False
        
        return True
    except Exception as e:
        print(f"❌ Environment fallback test failed: {e}")
        return False

def test_service_imports():
    """Test that updated services can still be imported."""
    print("\nTesting Service Imports...")
    
    services_to_test = [
        ("services.discord.discord_bot_config", "DiscordBotConfig"),
        ("services.alerts.price_alert_service", "PriceAlertService"),
        ("services.monitoring.ohlc_minute_service", "OHLCMinuteService"),
        ("services.notify.email_notifier", "EmailNotifier"),
        ("services.data.subnet_docs_service", "SubnetDocsService"),
    ]
    
    success_count = 0
    
    for module_name, class_name in services_to_test:
        try:
            module = __import__(module_name, fromlist=[class_name])
            service_class = getattr(module, class_name)
            print(f"✅ {module_name}.{class_name} imported successfully")
            success_count += 1
        except Exception as e:
            print(f"❌ Failed to import {module_name}.{class_name}: {e}")
    
    print(f"Service import success rate: {success_count}/{len(services_to_test)}")
    return success_count == len(services_to_test)

def main():
    """Run all configuration tests."""
    print("="*60)
    print("SERVICES CONFIGURATION MIGRATION TEST")
    print("="*60)
    
    tests = [
        ("Configuration Loader", test_config_loader),
        ("YAML File", test_yaml_file_exists),
        ("Environment Fallbacks", test_env_fallback),
        ("Discord Configuration", test_discord_config),
        ("Service Imports", test_service_imports),
    ]
    
    passed = 0
    failed = 0
    
    for test_name, test_func in tests:
        try:
            if test_func():
                passed += 1
            else:
                failed += 1
        except Exception as e:
            print(f"❌ {test_name} test crashed: {e}")
            failed += 1
    
    print("\n" + "="*60)
    print("TEST RESULTS")
    print("="*60)
    print(f"✅ Passed: {passed}")
    print(f"❌ Failed: {failed}")
    print(f"📊 Success Rate: {passed}/{passed + failed} ({100 * passed / (passed + failed):.1f}%)")
    
    if failed == 0:
        print("\n🎉 All tests passed! Configuration migration successful.")
        return True
    else:
        print(f"\n⚠️  {failed} test(s) failed. Review the output above.")
        return False

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
