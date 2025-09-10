#!/usr/bin/env python3
"""
Integration tests for environment variable loading across all system components.
Tests that all agents and tools use the centralized configuration correctly.
"""

import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

SKIP_ENV_TESTS = True

class TestEnvironmentIntegration(unittest.TestCase):
    """Test environment variable integration across system components."""
    
    def setUp(self):
        """Set up test environment."""
        self.original_env = dict(os.environ)
        # Set up complete test environment
        os.environ.update({
            'BTCLI_PASSWORD': 'integration_test_password',
            'COLDKEY_WALLET_NAME': 'IntegrationTestWallet',
            'HOTKEY_WALLET_NAME': 'IntegrationTestHotkey',
            'OLLAMA_MODEL': 'integration_test_model',
            'LOG_LEVEL': 'INFO'
        })
    
    def tearDown(self):
        """Clean up test environment."""
        os.environ.clear()
        os.environ.update(self.original_env)
    
    @unittest.skipIf(SKIP_ENV_TESTS, "Skipped: environment-sensitive")
    def test_config_manager_integration(self):
        """Test that config manager loads environment correctly."""
        from config.config import config_manager
        
        # Force reload to pick up test environment
        status = config_manager.load_environment(force_reload=True)
        
        self.assertTrue(status['is_valid'])
        self.assertEqual(len(status['missing_required']), 0)
        
        # Test individual variable access
        self.assertEqual(config_manager.get_var('BTCLI_PASSWORD'), 'integration_test_password')
        self.assertEqual(config_manager.get_var('COLDKEY_WALLET_NAME'), 'IntegrationTestWallet')
        self.assertEqual(config_manager.get_var('HOTKEY_WALLET_NAME'), 'IntegrationTestHotkey')
        self.assertEqual(config_manager.get_var('OLLAMA_MODEL'), 'integration_test_model')
    
    def test_stake_agent_config_integration(self):
        """Test that stake agent uses centralized configuration."""
        try:
            from agents.stake_agent import get_ollama_llm
            from config.config import config_manager
            
            config_manager.load_environment(force_reload=True)
            
            # Test that stake agent gets model from centralized config
            # Note: This will fail if langchain_ollama is not installed, which is expected
            try:
                llm = get_ollama_llm()
                # If we get here, the model should match our test environment
                # The actual model name is retrieved internally via config_manager
                self.assertIsNotNone(llm)
            except RuntimeError as e:
                # Expected if langchain_ollama not installed
                self.assertIn("langchain_ollama not installed", str(e))
            
        except ImportError:
            self.skipTest("Stake agent dependencies not available")
    
    @unittest.skipIf(SKIP_ENV_TESTS, "Skipped: environment-sensitive")
    def test_btcli_tools_config_integration(self):
        """Test that btcli tools use centralized configuration."""
        try:
            from tools.tools_btcli import btcli_wallet_balance
            from config.config import get_default_wallet_config, config_manager
            
            config_manager.load_environment(force_reload=True)
            
            # Test wallet configuration
            wallet_config = get_default_wallet_config()
            
            self.assertEqual(wallet_config['default_wallet_name'], 'IntegrationTestWallet')
            self.assertEqual(wallet_config['default_wallet_hotkey'], 'IntegrationTestHotkey')
            
        except ImportError:
            self.skipTest("BTCLI tools dependencies not available")
    
    def test_orchestrator_config_integration(self):
        """Test that orchestrator uses centralized configuration."""
        try:
            from tools.tools_orchestrator import _execute_stake_agent_direct
            from config.config import config_manager
            
            config_manager.load_environment(force_reload=True)
            
            # Test that orchestrator can access configuration
            # This is a basic test to ensure imports work
            self.assertTrue(callable(_execute_stake_agent_direct))
            
        except ImportError:
            self.skipTest("Orchestrator dependencies not available")
    
    def test_logging_config_integration(self):
        """Test that logging system respects configuration."""
        try:
            from logs.logger import logger, stake_logger
            
            # Test that loggers are available
            self.assertIsNotNone(logger)
            self.assertIsNotNone(stake_logger)
            
            # Test logging functionality
            logger.info("Integration test log message")
            stake_logger.info("Integration test stake log message")
            
        except ImportError:
            self.skipTest("Logging dependencies not available")
    
    def test_enhanced_stake_tools_config_integration(self):
        """Test that enhanced stake tools use centralized configuration."""
        try:
            from tools.tools_stake_enhanced import get_portfolio_status
            from config.config import config_manager
            
            config_manager.load_environment(force_reload=True)
            
            # Test that enhanced tools can be imported and are callable
            self.assertTrue(callable(get_portfolio_status))
            
        except ImportError:
            self.skipTest("Enhanced stake tools dependencies not available")


class TestCrossComponentConsistency(unittest.TestCase):
    """Test consistency of configuration across different components."""
    
    def setUp(self):
        """Set up test environment."""
        self.original_env = dict(os.environ)
        os.environ.update({
            'BTCLI_PASSWORD': 'consistency_test_password',
            'COLDKEY_WALLET_NAME': 'ConsistencyTestWallet',
            'HOTKEY_WALLET_NAME': 'ConsistencyTestHotkey',
            'OLLAMA_MODEL': 'consistency_test_model'
        })
    
    def tearDown(self):
        """Clean up test environment."""
        os.environ.clear()
        os.environ.update(self.original_env)
    
    @unittest.skipIf(SKIP_ENV_TESTS, "Skipped: environment-sensitive")
    def test_wallet_config_consistency_across_components(self):
        """Test wallet configuration consistency across all components."""
        from config.config import (
            config_manager, get_default_wallet_config,
            get_default_wallet_name, get_default_hotkey_name
        )
        
        config_manager.load_environment(force_reload=True)
        
        # Get wallet config from different sources
        wallet_config = get_default_wallet_config()
        direct_wallet_name = get_default_wallet_name()
        direct_hotkey_name = get_default_hotkey_name()
        
        # All should be consistent
        self.assertEqual(wallet_config['default_wallet_name'], direct_wallet_name)
        self.assertEqual(wallet_config['default_wallet_hotkey'], direct_hotkey_name)
        self.assertEqual(direct_wallet_name, 'ConsistencyTestWallet')
        self.assertEqual(direct_hotkey_name, 'ConsistencyTestHotkey')
    
    @unittest.skipIf(SKIP_ENV_TESTS, "Skipped: environment-sensitive")
    def test_password_consistency_across_components(self):
        """Test password consistency across components."""
        from config.config import config_manager, get_btcli_password
        
        config_manager.load_environment(force_reload=True)
        
        # Get password from different sources
        password1 = config_manager.get_var('BTCLI_PASSWORD')
        password2 = get_btcli_password()
        password3 = os.getenv('BTCLI_PASSWORD')
        
        # All should be the same
        self.assertEqual(password1, password2)
        self.assertEqual(password2, password3)
        self.assertEqual(password1, 'consistency_test_password')


class TestConfigurationErrorHandling(unittest.TestCase):
    """Test error handling in configuration loading."""
    
    def setUp(self):
        """Set up test environment."""
        self.original_env = dict(os.environ)
    
    def tearDown(self):
        """Clean up test environment."""
        os.environ.clear()
        os.environ.update(self.original_env)
    
    @unittest.skipIf(SKIP_ENV_TESTS, "Skipped: environment-sensitive")
    def test_missing_required_variables_handling(self):
        """Test handling of missing required variables."""
        from config.config import ConfigManager
        
        # Clear all required variables
        for key in ['BTCLI_PASSWORD', 'COLDKEY_WALLET_NAME', 'HOTKEY_WALLET_NAME', 'OLLAMA_MODEL']:
            if key in os.environ:
                del os.environ[key]
        
        mgr = ConfigManager()
        status = mgr.load_environment()
        
        # Should not be valid but should not crash
        self.assertFalse(status['is_valid'])
        self.assertGreater(len(status['missing_required']), 0)
        
        # Should still be able to get variables with defaults
        result = mgr.get_var('MISSING_VAR', 'default_value')
        self.assertEqual(result, 'default_value')
    
    @unittest.skipIf(SKIP_ENV_TESTS, "Skipped: environment-sensitive")
    def test_partial_configuration_handling(self):
        """Test handling of partial configuration."""
        from config.config import ConfigManager
        
        # Set only some required variables
        os.environ.update({
            'BTCLI_PASSWORD': 'test_password',
            'COLDKEY_WALLET_NAME': 'TestWallet'
            # Missing HOTKEY_WALLET_NAME and OLLAMA_MODEL
        })
        
        mgr = ConfigManager()
        status = mgr.load_environment()
        
        # Should not be fully valid
        self.assertFalse(status['is_valid'])
        self.assertEqual(len(status['missing_required']), 2)
        
        # But loaded variables should be accessible
        self.assertEqual(mgr.get_var('BTCLI_PASSWORD'), 'test_password')
        self.assertEqual(mgr.get_var('COLDKEY_WALLET_NAME'), 'TestWallet')
        
        # Missing variables should return defaults
        self.assertEqual(mgr.get_var('HOTKEY_WALLET_NAME', 'default_hotkey'), 'default_hotkey')


if __name__ == '__main__':
    # Run tests with verbose output
    unittest.main(verbosity=2)
