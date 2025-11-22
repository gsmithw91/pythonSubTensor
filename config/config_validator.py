#!/usr/bin/env python3
"""
Configuration Validation Framework
Prevents empty string parsing errors and provides safe config access
"""

import json
import os
import re
from typing import Any, Dict, Optional, Union, Callable
from dataclasses import dataclass

from config.logging_config import get_logger

logger = get_logger("config_validator")


@dataclass
class ValidationRule:
    """Configuration validation rule"""
    validator: Callable[[Any], Any]
    default: Any
    required: bool = False
    description: str = ""


class ConfigValidator:
    """
    Comprehensive configuration validation with safe parsing and defaults
    """
    
    def __init__(self):
        self.validators: Dict[str, ValidationRule] = {}
        self.setup_default_validators()
    
    def setup_default_validators(self):
        """Setup default validation rules for common configuration keys"""
        
        # Numeric validators
        self.validators.update({
            'cooldown_seconds': ValidationRule(
                validator=self._validate_positive_int,
                default=300,
                description="Cooldown period in seconds"
            ),
            'timeout_seconds': ValidationRule(
                validator=self._validate_positive_int,
                default=30,
                description="Timeout period in seconds"
            ),
            'retry_count': ValidationRule(
                validator=self._validate_positive_int,
                default=3,
                description="Number of retry attempts"
            ),
            'port': ValidationRule(
                validator=self._validate_port,
                default=5001,
                description="Network port number"
            ),
            'max_workers': ValidationRule(
                validator=self._validate_positive_int,
                default=10,
                description="Maximum worker threads"
            )
        })
        
        # JSON/Dict validators
        self.validators.update({
            'quota_limits': ValidationRule(
                validator=self._validate_json_dict,
                default={},
                description="Quota limits configuration"
            ),
            'per_source_cooldown': ValidationRule(
                validator=self._validate_json_dict,
                default={},
                description="Per-source cooldown configuration"
            ),
            'alert_rules': ValidationRule(
                validator=self._validate_json_dict,
                default={},
                description="Alert rules configuration"
            ),
            'service_config': ValidationRule(
                validator=self._validate_json_dict,
                default={},
                description="Service-specific configuration"
            )
        })
        
        # String validators
        self.validators.update({
            'discord_token': ValidationRule(
                validator=self._validate_discord_token,
                default=None,
                description="Discord bot token"
            ),
            'api_key': ValidationRule(
                validator=self._validate_api_key,
                default=None,
                description="API authentication key"
            ),
            'database_url': ValidationRule(
                validator=self._validate_database_url,
                default="sqlite:///data/default.db",
                description="Database connection URL"
            ),
            'log_level': ValidationRule(
                validator=self._validate_log_level,
                default="INFO",
                description="Logging level"
            )
        })
        
        # Boolean validators
        self.validators.update({
            'enabled': ValidationRule(
                validator=self._validate_boolean,
                default=True,
                description="Service enabled flag"
            ),
            'debug': ValidationRule(
                validator=self._validate_boolean,
                default=False,
                description="Debug mode flag"
            ),
            'auto_start': ValidationRule(
                validator=self._validate_boolean,
                default=True,
                description="Auto-start service flag"
            )
        })
    
    def validate_config(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """
        Validate entire configuration dictionary
        
        Args:
            config: Raw configuration dictionary
            
        Returns:
            Validated configuration dictionary
        """
        validated = {}
        
        for key, value in config.items():
            validated[key] = self.validate_key(key, value)
        
        return validated
    
    def validate_key(self, key: str, value: Any) -> Any:
        """
        Validate a single configuration key
        
        Args:
            key: Configuration key name
            value: Configuration value
            
        Returns:
            Validated value
        """
        # Check for exact key match
        if key in self.validators:
            rule = self.validators[key]
            try:
                return rule.validator(value)
            except Exception as e:
                logger.warning(f"Validation failed for {key}: {e}, using default: {rule.default}")
                return rule.default
        
        # Check for pattern matches
        for pattern, rule in self._get_pattern_validators().items():
            if re.match(pattern, key):
                try:
                    return rule.validator(value)
                except Exception as e:
                    logger.warning(f"Pattern validation failed for {key}: {e}, using default: {rule.default}")
                    return rule.default
        
        # No validator found, apply safe defaults
        return self._apply_safe_defaults(key, value)
    
    def _get_pattern_validators(self) -> Dict[str, ValidationRule]:
        """Get pattern-based validators"""
        return {
            r'.*_seconds$': ValidationRule(
                validator=self._validate_positive_int,
                default=300
            ),
            r'.*_timeout$': ValidationRule(
                validator=self._validate_positive_int,
                default=30
            ),
            r'.*_port$': ValidationRule(
                validator=self._validate_port,
                default=None
            ),
            r'.*_limits$': ValidationRule(
                validator=self._validate_json_dict,
                default={}
            ),
            r'.*_config$': ValidationRule(
                validator=self._validate_json_dict,
                default={}
            ),
            r'.*_enabled$': ValidationRule(
                validator=self._validate_boolean,
                default=True
            ),
            r'.*_token$': ValidationRule(
                validator=self._validate_token,
                default=None
            )
        }
    
    def _apply_safe_defaults(self, key: str, value: Any) -> Any:
        """Apply safe defaults for unknown keys"""
        if isinstance(value, str) and value.strip() == '':
            logger.debug(f"Empty string for {key}, setting to None")
            return None
        return value
    
    # Specific validator methods
    def _validate_positive_int(self, value: Any) -> int:
        """Validate positive integer"""
        if not value or (isinstance(value, str) and value.strip() == ''):
            raise ValueError("Empty value")
        
        try:
            result = int(value)
            if result <= 0:
                raise ValueError(f"Must be positive, got {result}")
            return result
        except (ValueError, TypeError) as e:
            raise ValueError(f"Invalid integer: {value}")
    
    def _validate_port(self, value: Any) -> Optional[int]:
        """Validate network port"""
        if not value or (isinstance(value, str) and value.strip() == ''):
            return None
        
        try:
            port = int(value)
            if not (1 <= port <= 65535):
                raise ValueError(f"Port must be 1-65535, got {port}")
            return port
        except (ValueError, TypeError):
            raise ValueError(f"Invalid port: {value}")
    
    def _validate_json_dict(self, value: Any) -> Dict[str, Any]:
        """Validate JSON dictionary"""
        if not value:
            return {}
        
        if isinstance(value, dict):
            return value
        
        if isinstance(value, str):
            if value.strip() == '':
                return {}
            try:
                result = json.loads(value)
                if not isinstance(result, dict):
                    raise ValueError("JSON must be an object")
                return result
            except json.JSONDecodeError as e:
                raise ValueError(f"Invalid JSON: {e}")
        
        raise ValueError(f"Expected dict or JSON string, got {type(value)}")
    
    def _validate_boolean(self, value: Any) -> bool:
        """Validate boolean value"""
        if isinstance(value, bool):
            return value
        
        if isinstance(value, str):
            if value.strip() == '':
                raise ValueError("Empty string")
            
            lower_value = value.lower().strip()
            if lower_value in ('true', '1', 'yes', 'on', 'enabled'):
                return True
            elif lower_value in ('false', '0', 'no', 'off', 'disabled'):
                return False
            else:
                raise ValueError(f"Invalid boolean string: {value}")
        
        if isinstance(value, (int, float)):
            return bool(value)
        
        raise ValueError(f"Cannot convert {type(value)} to boolean")
    
    def _validate_discord_token(self, value: Any) -> Optional[str]:
        """Validate Discord bot token"""
        if not value or (isinstance(value, str) and value.strip() == ''):
            return None
        
        if not isinstance(value, str):
            raise ValueError("Discord token must be a string")
        
        token = value.strip()
        
        # Basic Discord token format validation
        if len(token) < 50:
            logger.warning("Discord token appears to be too short")
        
        if not re.match(r'^[A-Za-z0-9._-]+$', token):
            raise ValueError("Discord token contains invalid characters")
        
        return token
    
    def _validate_api_key(self, value: Any) -> Optional[str]:
        """Validate API key"""
        if not value or (isinstance(value, str) and value.strip() == ''):
            return None
        
        if not isinstance(value, str):
            raise ValueError("API key must be a string")
        
        key = value.strip()
        
        if len(key) < 10:
            logger.warning("API key appears to be too short")
        
        return key
    
    def _validate_token(self, value: Any) -> Optional[str]:
        """Generic token validator"""
        if not value or (isinstance(value, str) and value.strip() == ''):
            return None
        
        if not isinstance(value, str):
            raise ValueError("Token must be a string")
        
        return value.strip()
    
    def _validate_database_url(self, value: Any) -> str:
        """Validate database URL"""
        if not value or (isinstance(value, str) and value.strip() == ''):
            raise ValueError("Database URL cannot be empty")
        
        if not isinstance(value, str):
            raise ValueError("Database URL must be a string")
        
        url = value.strip()
        
        # Basic URL validation
        if not re.match(r'^[a-zA-Z][a-zA-Z0-9+.-]*:', url):
            raise ValueError("Invalid database URL format")
        
        return url
    
    def _validate_log_level(self, value: Any) -> str:
        """Validate logging level"""
        if not value or (isinstance(value, str) and value.strip() == ''):
            return "INFO"
        
        if not isinstance(value, str):
            raise ValueError("Log level must be a string")
        
        level = value.strip().upper()
        valid_levels = {'DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL'}
        
        if level not in valid_levels:
            raise ValueError(f"Invalid log level: {level}. Must be one of {valid_levels}")
        
        return level
    
    def get_with_fallback(self, config: Dict[str, Any], key: str, default: Any = None) -> Any:
        """
        Safe config access with validation and fallback
        
        Args:
            config: Configuration dictionary
            key: Configuration key
            default: Fallback default value
            
        Returns:
            Validated configuration value or default
        """
        if key not in config:
            return default
        
        try:
            return self.validate_key(key, config[key])
        except Exception as e:
            logger.warning(f"Config validation failed for {key}: {e}, using fallback: {default}")
            return default
    
    def add_validator(self, key: str, rule: ValidationRule):
        """Add custom validation rule"""
        self.validators[key] = rule
        logger.debug(f"Added validator for {key}: {rule.description}")
    
    def get_validation_summary(self) -> Dict[str, Any]:
        """Get summary of available validators"""
        return {
            'total_validators': len(self.validators),
            'validators': {
                key: {
                    'default': rule.default,
                    'required': rule.required,
                    'description': rule.description
                }
                for key, rule in self.validators.items()
            }
        }
