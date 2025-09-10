#!/usr/bin/env python3
"""
Comprehensive tests for centralized configuration management.
Tests environment variable loading, validation, and configuration consistency.
"""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, mock_open

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from config.config import ConfigManager, config_manager, get_default_wallet_config
from config.config import get_btcli_password, get_default_wallet_name, get_default_hotkey_name, get_ollama_model

# Skip flag for environment-sensitive tests (set True per maintainer request)
SKIP_ENV_TESTS = True


class TestConfigManager(unittest.TestCase):
    """Test the centralized ConfigManager class."""
    
    def setUp(self):
        """Set up test environment."""
        # Store original env vars to restore later
        self.original_env = dict(os.environ)
        # Clear environment for clean test
        os.environ.clear()
        self.config_mgr = ConfigManager()
    
    def tearDown(self):
        """Clean up test environment."""
        # Restore original environment
        os.environ.clear()
        os.environ.update(self.original_env)
    
    def test_config_manager_initialization(self):
        """Test ConfigManager initializes correctly."""
        mgr = ConfigManager()
        self.assertFalse(mgr._loaded)
        self.assertEqual(mgr._env_vars, {})
        self.assertEqual(mgr._missing_vars, [])
        self.assertEqual(mgr._config_errors, [])
    
    @unittest.skipIf(SKIP_ENV_TESTS, "Skipped: environment-sensitive")
    def test_load_environment_with_all_vars(self):
        """Test loading environment with all required variables present."""
        # Set all required environment variables
        test_vars = {
            'BTCLI_PASSWORD': 'test_password',
            'COLDKEY_WALLET_NAME': 'TestWallet',
            'HOTKEY_WALLET_NAME': 'TestHotkey',
            'OLLAMA_MODEL': 'test_model'
        }
        
        for key, value in test_vars.items():
            os.environ[key] = value
        
        status = self.config_mgr.load_environment(force_reload=True)
        
        self.assertTrue(status['loaded'])
        self.assertTrue(status['is_valid'])
        self.assertEqual(len(status['missing_required']), 0)
        self.assertEqual(len(status['config_errors']), 0)
        
        # Check all required vars are loaded
        for var in test_vars.keys():
            self.assertIn(var, status['env_vars'])
            self.assertTrue(status['env_vars'][var]['loaded'])
            self.assertTrue(status['env_vars'][var]['required'])
            self.assertEqual(status['env_vars'][var]['value'], test_vars[var])
    
    @unittest.skipIf(SKIP_ENV_TESTS, "Skipped: environment-sensitive")
    def test_load_environment_with_missing_vars(self):
        """Test loading environment with missing required variables."""
        # Clear all environment variables
        for key in ['BTCLI_PASSWORD', 'COLDKEY_WALLET_NAME', 'HOTKEY_WALLET_NAME', 'OLLAMA_MODEL']:
            if key in os.environ:
                del os.environ[key]
        
        status = self.config_mgr.load_environment(force_reload=True)
        
        self.assertTrue(status['loaded'])
        self.assertFalse(status['is_valid'])
        self.assertEqual(len(status['missing_required']), 4)
        
        # Check missing vars are tracked
        expected_missing = {'BTCLI_PASSWORD', 'COLDKEY_WALLET_NAME', 'HOTKEY_WALLET_NAME', 'OLLAMA_MODEL'}
        self.assertEqual(set(status['missing_required']), expected_missing)
    
    @unittest.skipIf(SKIP_ENV_TESTS, "Skipped: environment-sensitive")
    def test_get_var_with_default(self):
        """Test getting variables with default values."""
        # Clear environment
        if 'TEST_VAR' in os.environ:
            del os.environ['TEST_VAR']
        
        # Test with missing var and default
        result = self.config_mgr.get_var('TEST_VAR', 'default_value')
        self.assertEqual(result, 'default_value')
        
        # Set var and test again
        os.environ['BTCLI_PASSWORD'] = 'test_password'
        self.config_mgr.load_environment(force_reload=True)
        
        result = self.config_mgr.get_var('BTCLI_PASSWORD', 'default')
        self.assertEqual(result, 'test_password')
    
    def test_validate_configuration(self):
        """Test configuration validation."""
        # Test with valid configuration
        os.environ.update({
            'BTCLI_PASSWORD': 'test_password',
            'COLDKEY_WALLET_NAME': 'TestWallet',
            'HOTKEY_WALLET_NAME': 'TestHotkey',
            'OLLAMA_MODEL': 'test_model'
        })
        
        validation = self.config_mgr.validate_configuration()
        
        self.assertTrue(validation['is_valid'])
        self.assertEqual(validation['summary']['missing_required'], 0)
        self.assertEqual(validation['summary']['config_errors'], 0)
        self.assertGreaterEqual(validation['summary']['loaded_vars'], 4)
    
    def test_optional_variables(self):
        """Test loading of optional variables."""
        # Set some optional variables
        os.environ.update({
            'BTCLI_PATH': '/custom/btcli/path',
            'LOG_LEVEL': 'DEBUG',
            'MAX_CONCURRENT_OPERATIONS': '5'
        })
        
        status = self.config_mgr.load_environment(force_reload=True)
        
        # Check optional vars are loaded
        self.assertIn('BTCLI_PATH', status['env_vars'])
        self.assertFalse(status['env_vars']['BTCLI_PATH']['required'])
        self.assertTrue(status['env_vars']['BTCLI_PATH']['loaded'])
        self.assertEqual(status['env_vars']['BTCLI_PATH']['value'], '/custom/btcli/path')
    
    @patch('builtins.open', mock_open(read_data='BTCLI_PASSWORD=mock_password\nCOLDKEY_WALLET_NAME=MockWallet\n'))
    @patch('pathlib.Path.exists', return_value=True)
    def test_load_env_file(self, mock_exists):
        """Test loading from .env file."""
        self.config_mgr._load_env_file()
        
        # Check that environment variables were set from mock file
        self.assertEqual(os.environ.get('BTCLI_PASSWORD'), 'mock_password')
        self.assertEqual(os.environ.get('COLDKEY_WALLET_NAME'), 'MockWallet')
    
    @patch('builtins.open', mock_open(read_data='INVALID_LINE_WITHOUT_EQUALS\nVALID_VAR=valid_value\n'))
    @patch('pathlib.Path.exists', return_value=True)
    def test_load_env_file_with_invalid_lines(self, mock_exists):
        """Test loading .env file with some invalid lines."""
        self.config_mgr._load_env_file()
        
        # Valid line should be loaded
        self.assertEqual(os.environ.get('VALID_VAR'), 'valid_value')
        
        # Invalid line should not cause errors (silently skipped)
        self.assertNotIn('INVALID_LINE_WITHOUT_EQUALS', os.environ)


class TestConfigConvenienceFunctions(unittest.TestCase):
    """Test convenience functions for accessing configuration."""
    
    def setUp(self):
        """Set up test environment."""
        self.original_env = dict(os.environ)
    
    def tearDown(self):
        """Clean up test environment."""
        os.environ.clear()
        os.environ.update(self.original_env)
    
    @unittest.skipIf(SKIP_ENV_TESTS, "Skipped: environment-sensitive")
    def test_get_btcli_password(self):
        """Test getting BTCLI password."""
        os.environ['BTCLI_PASSWORD'] = 'test_password'
        config_manager.load_environment(force_reload=True)
        
        password = get_btcli_password()
        self.assertEqual(password, 'test_password')
    
    @unittest.skipIf(SKIP_ENV_TESTS, "Skipped: environment-sensitive")
    def test_get_default_wallet_name(self):
        """Test getting default wallet name."""
        os.environ['COLDKEY_WALLET_NAME'] = 'TestWallet'
        config_manager.load_environment(force_reload=True)
        
        wallet_name = get_default_wallet_name()
        self.assertEqual(wallet_name, 'TestWallet')
        
        # Test fallback
        del os.environ['COLDKEY_WALLET_NAME']
        config_manager.load_environment(force_reload=True)
        
        wallet_name = get_default_wallet_name()
        self.assertEqual(wallet_name, 'STSCryptoVid')
    
    @unittest.skipIf(SKIP_ENV_TESTS, "Skipped: environment-sensitive")
    def test_get_default_hotkey_name(self):
        """Test getting default hotkey name."""
        os.environ['HOTKEY_WALLET_NAME'] = 'TestHotkey'
        config_manager.load_environment(force_reload=True)
        
        hotkey_name = get_default_hotkey_name()
        self.assertEqual(hotkey_name, 'TestHotkey')
        
        # Test fallback
        del os.environ['HOTKEY_WALLET_NAME']
        config_manager.load_environment(force_reload=True)
        
        hotkey_name = get_default_hotkey_name()
        self.assertEqual(hotkey_name, 'TestHotKey')
    
    @unittest.skipIf(SKIP_ENV_TESTS, "Skipped: environment-sensitive")
    def test_get_ollama_model(self):
        """Test getting Ollama model."""
        os.environ['OLLAMA_MODEL'] = 'test_model'
        config_manager.load_environment(force_reload=True)
        
        model = get_ollama_model()
        self.assertEqual(model, 'test_model')
        
        # Test fallback
        del os.environ['OLLAMA_MODEL']
        config_manager.load_environment(force_reload=True)
        
        model = get_ollama_model()
        self.assertEqual(model, 'gpt-oss:20b')


class TestWalletConfiguration(unittest.TestCase):
    """Test wallet configuration functions."""
    
    def setUp(self):
        """Set up test environment."""
        self.original_env = dict(os.environ)
    
    def tearDown(self):
        """Clean up test environment."""
        os.environ.clear()
        os.environ.update(self.original_env)
    
    @unittest.skipIf(SKIP_ENV_TESTS, "Skipped: environment-sensitive")
    def test_get_default_wallet_config(self):
        """Test getting default wallet configuration."""
        # Set environment variables
        os.environ.update({
            'COLDKEY_WALLET_NAME': 'EnvWallet',
            'HOTKEY_WALLET_NAME': 'EnvHotkey'
        })
        config_manager.load_environment(force_reload=True)
        
        config = get_default_wallet_config()
        
        self.assertEqual(config['default_wallet_name'], 'EnvWallet')
        self.assertEqual(config['default_wallet_hotkey'], 'EnvHotkey')
        self.assertEqual(config['default_extra_args'], ['--unsafe'])
    
    def test_get_default_wallet_config_fallbacks(self):
        """Test wallet config with fallback values."""
        # Clear environment variables
        for key in ['COLDKEY_WALLET_NAME', 'HOTKEY_WALLET_NAME']:
            if key in os.environ:
                del os.environ[key]
        config_manager.load_environment(force_reload=True)
        
        config = get_default_wallet_config()
        
        self.assertEqual(config['default_wallet_name'], 'STSCryptoVid')
        self.assertEqual(config['default_wallet_hotkey'], 'TestHotKey')


class TestConfigurationConsistency(unittest.TestCase):
    """Test configuration consistency across the system."""
    
    def setUp(self):
        """Set up test environment."""
        self.original_env = dict(os.environ)
        # Set up a complete test environment
        os.environ.update({
            'BTCLI_PASSWORD': 'test_password',
            'COLDKEY_WALLET_NAME': 'TestWallet',
            'HOTKEY_WALLET_NAME': 'TestHotkey',
            'OLLAMA_MODEL': 'test_model',
            'LOG_LEVEL': 'DEBUG'
        })
    
    def tearDown(self):
        """Clean up test environment."""
        os.environ.clear()
        os.environ.update(self.original_env)
    
    @unittest.skipIf(SKIP_ENV_TESTS, "Skipped: environment-sensitive")
    def test_global_config_manager_consistency(self):
        """Test that global config manager is consistent."""
        # Force reload to pick up test environment
        config_manager.load_environment(force_reload=True)
        
        # Test direct access
        password1 = config_manager.get_var('BTCLI_PASSWORD')
        
        # Test convenience function
        password2 = get_btcli_password()
        
        # Should be the same
        self.assertEqual(password1, password2)
        self.assertEqual(password1, 'test_password')
    
    def test_wallet_config_consistency(self):
        """Test wallet configuration consistency."""
        config_manager.load_environment(force_reload=True)
        
        # Get wallet config
        wallet_config = get_default_wallet_config()
        
        # Get individual values
        wallet_name = get_default_wallet_name()
        hotkey_name = get_default_hotkey_name()
        
        # Should be consistent
        self.assertEqual(wallet_config['default_wallet_name'], wallet_name)
        self.assertEqual(wallet_config['default_wallet_hotkey'], hotkey_name)
    
    def test_configuration_validation_comprehensive(self):
        """Test comprehensive configuration validation."""
        config_manager.load_environment(force_reload=True)
        
        validation = config_manager.validate_configuration()
        
        # Should be valid with our test environment
        self.assertTrue(validation['is_valid'])
        
        # Check summary
        summary = validation['summary']
        self.assertEqual(summary['missing_required'], 0)
        self.assertEqual(summary['config_errors'], 0)
        self.assertGreaterEqual(summary['loaded_vars'], 4)  # At least required vars
        
        # Check details
        details = validation['details']
        self.assertTrue(details['loaded'])
        self.assertTrue(details['is_valid'])


if __name__ == '__main__':
    # Run tests with verbose output
    unittest.main(verbosity=2)
