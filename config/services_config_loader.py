#!/usr/bin/env python3
"""
Services Configuration Loader

Loads configuration from YAML files with environment variable fallbacks.
Provides centralized configuration management for all services.
"""

import os
import yaml
from pathlib import Path
from typing import Any, Dict, Optional, Union
from functools import lru_cache

class ServicesConfigLoader:
    """Configuration loader for services with YAML + environment variable support."""
    
    def __init__(self, config_path: Optional[str] = None):
        """Initialize with optional custom config path."""
        if config_path is None:
            # Default to services config in config directory
            config_path = Path(__file__).parent / "services" / "services_config.yaml"
        
        self.config_path = Path(config_path)
        self._config_cache: Optional[Dict[str, Any]] = None
    
    @lru_cache(maxsize=1)
    def load_config(self) -> Dict[str, Any]:
        """Load merged services + environment config with caching.

        Order (low → high precedence):
        1) config/services/services_config.yaml
        2) config/environments/<APP_ENV>.yaml
        (Environment variables are applied by individual getters when provided)
        """
        base: Dict[str, Any] = {}
        env_cfg: Dict[str, Any] = {}
        try:
            if self.config_path.exists():
                with open(self.config_path, 'r') as f:
                    base = yaml.safe_load(f) or {}
        except Exception as e:
            print(f"Warning: Failed to load services config from {self.config_path}: {e}")

        # Load environment-specific overlay if available
        try:
            app_env = (os.getenv("APP_ENV") or "development").lower()
            env_path = Path(__file__).resolve().parent.parent / "config" / "environments" / f"{app_env}.yaml"
            # The above resolves to repo_root/config/environments/<env>.yaml; guard existence
            if not env_path.exists():
                # Try relative to repo root directly
                env_path = Path(__file__).resolve().parent.parent / "environments" / f"{app_env}.yaml"
            if env_path.exists():
                with open(env_path, 'r') as f:
                    env_cfg = yaml.safe_load(f) or {}
        except Exception as e:
            print(f"Warning: Failed to load environment config: {e}")

        def deep_merge(a: Dict[str, Any], b: Dict[str, Any]) -> Dict[str, Any]:
            out = dict(a)
            for k, v in (b or {}).items():
                if isinstance(v, dict) and isinstance(out.get(k), dict):
                    out[k] = deep_merge(out[k], v)
                else:
                    out[k] = v
            return out

        return deep_merge(base, env_cfg)
    
    def get(self, key_path: str, env_var: Optional[str] = None, default: Any = None, 
            value_type: type = str) -> Any:
        """
        Get configuration value with fallback to environment variable.
        
        Args:
            key_path: Dot-separated path in YAML (e.g., "discord.chat_timeout_seconds")
            env_var: Environment variable name for fallback
            default: Default value if neither YAML nor env var found
            value_type: Type to convert the value to (str, int, float, bool, list)
        
        Returns:
            Configuration value with proper type conversion
        """
        # First try YAML config
        config = self.load_config()
        yaml_value = self._get_nested_value(config, key_path)
        
        if yaml_value is not None:
            return self._convert_type(yaml_value, value_type)
        
        # Fallback to environment variable
        if env_var and env_var in os.environ:
            env_value = os.environ[env_var]
            return self._convert_type(env_value, value_type)
        
        # Return default
        return default
    
    def get_bool(self, key_path: str, env_var: Optional[str] = None, default: bool = False) -> bool:
        """Get boolean configuration value."""
        return self.get(key_path, env_var, default, bool)
    
    def get_int(self, key_path: str, env_var: Optional[str] = None, default: int = 0) -> int:
        """Get integer configuration value."""
        return self.get(key_path, env_var, default, int)
    
    def get_float(self, key_path: str, env_var: Optional[str] = None, default: float = 0.0) -> float:
        """Get float configuration value."""
        return self.get(key_path, env_var, default, float)
    
    def get_list(self, key_path: str, env_var: Optional[str] = None, default: list = None) -> list:
        """Get list configuration value."""
        if default is None:
            default = []
        return self.get(key_path, env_var, default, list)
    
    def _get_nested_value(self, config: Dict[str, Any], key_path: str) -> Any:
        """Get nested value from config using dot notation."""
        keys = key_path.split('.')
        current = config
        
        for key in keys:
            if isinstance(current, dict) and key in current:
                current = current[key]
            else:
                return None
        
        return current
    
    def _convert_type(self, value: Any, target_type: type) -> Any:
        """Convert value to target type with smart handling."""
        if value is None:
            return None
        
        if target_type == bool:
            if isinstance(value, bool):
                return value
            if isinstance(value, str):
                return value.lower() in ("1", "true", "yes", "on")
            if isinstance(value, (int, float)):
                return bool(value)
            return bool(value)
        
        if target_type == int:
            try:
                if isinstance(value, str) and value.strip() == "":
                    return 0
                return int(float(value))  # Handle "1.0" -> 1
            except (ValueError, TypeError):
                return 0
        
        if target_type == float:
            try:
                return float(value)
            except (ValueError, TypeError):
                return 0.0
        
        if target_type == list:
            if isinstance(value, list):
                return value
            if isinstance(value, str):
                # Handle comma-separated strings
                return [item.strip() for item in value.split(',') if item.strip()]
            return [value] if value else []
        
        if target_type == str:
            return str(value) if value is not None else ""
        
        return value

# Global instance for easy access
_services_config = ServicesConfigLoader()

# Convenience functions
def get_services_config(key_path: str, env_var: Optional[str] = None, default: Any = None, value_type: type = str) -> Any:
    """Get services configuration value."""
    return _services_config.get(key_path, env_var, default, value_type)

def get_services_config_bool(key_path: str, env_var: Optional[str] = None, default: bool = False) -> bool:
    """Get boolean services configuration value."""
    return _services_config.get_bool(key_path, env_var, default)

def get_services_config_int(key_path: str, env_var: Optional[str] = None, default: int = 0) -> int:
    """Get integer services configuration value."""
    return _services_config.get_int(key_path, env_var, default)

def get_services_config_float(key_path: str, env_var: Optional[str] = None, default: float = 0.0) -> float:
    """Get float services configuration value."""
    return _services_config.get_float(key_path, env_var, default)

def get_services_config_list(key_path: str, env_var: Optional[str] = None, default: list = None) -> list:
    """Get list services configuration value."""
    return _services_config.get_list(key_path, env_var, default)

# Helper functions for common patterns
def parse_int_list_from_env_or_config(config_path: str, env_var: str, default: str = "") -> list:
    """Parse comma-separated integers from config or environment."""
    value = get_services_config(config_path, env_var, default, str)
    if not value:
        return []
    
    try:
        return [int(x.strip()) for x in str(value).split(",") if x.strip()]
    except (ValueError, AttributeError):
        return []

def parse_str_list_from_env_or_config(config_path: str, env_var: str, default: str = "") -> list:
    """Parse comma-separated strings from config or environment."""
    value = get_services_config(config_path, env_var, default, str)
    if not value:
        return []
    
    try:
        return [x.strip() for x in str(value).split(",") if x.strip()]
    except AttributeError:
        return []
