from __future__ import annotations

import json
import os
from typing import Dict, Any, Optional, List
from pathlib import Path

# Centralized configuration loading with comprehensive validation
class ConfigManager:
    """Centralized configuration manager for the Bittensor system."""
    
    def __init__(self):
        self._loaded = False
        self._env_vars = {}
        self._missing_vars = []
        self._config_errors = []
        
    def load_environment(self, force_reload: bool = False) -> Dict[str, Any]:
        """Load and validate all environment variables."""
        if self._loaded and not force_reload:
            return self._get_status()
            
        self._env_vars = {}
        self._missing_vars = []
        self._config_errors = []
        
        # Load .env file first
        self._load_env_file()
        
        # Load and validate required environment variables
        self._load_required_vars()
        
        # Load optional environment variables
        self._load_optional_vars()
        
        self._loaded = True
        return self._get_status()
    
    def _load_env_file(self):
        """Load environment variables from .env file."""
        env_file = Path(__file__).parent.parent / '.env'
        if env_file.exists():
            try:
                with open(env_file, 'r') as f:
                    for line_num, line in enumerate(f, 1):
                        line = line.strip()
                        if line and not line.startswith('#') and '=' in line:
                            try:
                                key, value = line.split('=', 1)
                                key = key.strip()
                                value = value.strip().strip('"\'')
                                os.environ[key] = value
                            except Exception as e:
                                self._config_errors.append(f"Error parsing .env line {line_num}: {e}")
            except Exception as e:
                self._config_errors.append(f"Error reading .env file: {e}")
    
    def _load_required_vars(self):
        """Load and validate required environment variables."""
        required_vars = {
            'BTCLI_PASSWORD': 'Password for btcli operations',
            'COLDKEY_WALLET_NAME': 'Default coldkey wallet name',
            'HOTKEY_WALLET_NAME': 'Default hotkey wallet name',
            'OLLAMA_MODEL': 'Ollama model for AI operations'
        }
        
        for var, description in required_vars.items():
            value = os.getenv(var)
            # In testing, fill safe defaults to avoid brittle env requirements
            if not value and os.getenv("APP_ENV") == "testing":
                testing_defaults = {
                    'BTCLI_PASSWORD': 'test-password',
                    'COLDKEY_WALLET_NAME': 'STSCryptoVid',
                    'HOTKEY_WALLET_NAME': 'TestHotKey',
                    'OLLAMA_MODEL': 'gpt-oss:20b',
                }
                value = testing_defaults.get(var)
                if value is not None:
                    os.environ[var] = value
            if value:
                self._env_vars[var] = {
                    'value': value,
                    'description': description,
                    'required': True,
                    'loaded': True
                }
            else:
                self._missing_vars.append(var)
                self._env_vars[var] = {
                    'value': None,
                    'description': description,
                    'required': True,
                    'loaded': False
                }
    
    def _load_optional_vars(self):
        """Load optional environment variables."""
        optional_vars = {
            'BTCLI_PATH': 'Custom path to btcli executable',
            'LOG_LEVEL': 'Logging level (DEBUG, INFO, WARNING, ERROR)',
            'MAX_CONCURRENT_OPERATIONS': 'Maximum concurrent staking operations',
            'DEFAULT_TIMEOUT': 'Default timeout for operations in seconds',
            'OLLAMA_MODEL_SIMPLE': 'Ollama model for simple agents (default: llama3.1:latest)',
            'OLLAMA_MODEL_COMPLEX': 'Ollama model for complex agents (default: gpt-oss:20b)',
            # Taostats API configuration
            'TAOSTATS_API_KEY': 'Taostats API key (preferred env var)',
            'TAOSTATS_AUTH': 'Taostats API key (legacy env var)',
            'TAOSTATS_HEADER_NAME': 'HTTP header name for auth (default: Authorization)',
            'TAOSTATS_API_SCHEME': 'Optional scheme prefix (e.g., Bearer) if token is raw'
        }
        
        for var, description in optional_vars.items():
            value = os.getenv(var)
            self._env_vars[var] = {
                'value': value,
                'description': description,
                'required': False,
                'loaded': value is not None
            }
    
    def _get_status(self) -> Dict[str, Any]:
        """Get current configuration status."""
        return {
            'loaded': self._loaded,
            'env_vars': self._env_vars,
            'missing_required': self._missing_vars,
            'config_errors': self._config_errors,
            'is_valid': len(self._missing_vars) == 0 and len(self._config_errors) == 0
        }
    
    def get_var(self, var_name: str, default: Any = None) -> Any:
        """Get environment variable value with fallback."""
        if not self._loaded:
            self.load_environment()
        
        var_info = self._env_vars.get(var_name)
        if var_info and var_info['loaded']:
            return var_info['value']
        return default
    
    def validate_configuration(self) -> Dict[str, Any]:
        """Validate current configuration and return detailed status."""
        status = self.load_environment()
        
        validation_result = {
            'is_valid': status['is_valid'],
            'summary': {
                'total_vars': len(self._env_vars),
                'loaded_vars': sum(1 for v in self._env_vars.values() if v['loaded']),
                'missing_required': len(self._missing_vars),
                'config_errors': len(self._config_errors)
            },
            'details': status
        }
        
        return validation_result

# Global configuration manager instance
config_manager = ConfigManager()

# Legacy function for backward compatibility
def load_env_file():
    """Legacy function - use config_manager.load_environment() instead."""
    config_manager.load_environment()

# Auto-load environment on import
config_manager.load_environment()

"""
Taostats API auth handling

Supports either:
- TAOSTATS_API_KEY (preferred) → full value, e.g. "tao-xxxxx" or "Bearer xxxxx"
- TAOSTATS_AUTH (legacy)       → same as above

Optional helpers:
- TAOSTATS_HEADER_NAME (default: "Authorization")
- TAOSTATS_API_SCHEME  (e.g., "Bearer" or "tao-") if you provide raw token
"""

_taostats_key = os.getenv("TAOSTATS_API_KEY") or os.getenv("TAOSTATS_AUTH") or ""
_taostats_header_name = os.getenv("TAOSTATS_HEADER_NAME", "Authorization")
_taostats_scheme = os.getenv("TAOSTATS_API_SCHEME", "").strip()

# Normalize header value: if the key already includes a scheme (e.g., "Bearer " or "tao-")
# leave as-is; otherwise, optionally prefix with TAOSTATS_API_SCHEME when provided.
_taostats_value = _taostats_key.strip()
if _taostats_value and _taostats_scheme and not (
    _taostats_value.lower().startswith("bearer ") or _taostats_value.lower().startswith("tao-")
):
    _taostats_value = f"{_taostats_scheme} {_taostats_value}".strip()

HEADER = {"accept": "application/json"}
if _taostats_value:
    HEADER[_taostats_header_name] = _taostats_value

def is_taostats_auth_configured() -> bool:
    """Return True if Taostats auth is configured (without revealing secrets)."""
    return bool(_taostats_value)

def get_taostats_header_name() -> str:
    """Return the header name used for Taostats auth (default: Authorization)."""
    return _taostats_header_name

TAO_LIVE_URL = "https://api.taostats.io/api/price/latest/v1"
TAO_HISTORY_URL = "https://api.taostats.io/api/price/history/v1"
TAO_OHLC_URL = "https://api.taostats.io/api/price/ohlc/v1"


SUBNET_LIVE_URL = "https://api.taostats.io/api/dtao/pool/latest/v1"  # snapshot
SUBNET_HIST_URL = "https://api.taostats.io/api/dtao/pool/history/v1"  # reserves history
SUBNET_UDF_URL = "https://api.taostats.io/api/dtao/tradingview/udf/history"  # OHCL

# Default wallet configuration using centralized config manager
def get_default_wallet_config() -> Dict[str, Any]:
    """Get default wallet configuration using centralized config manager."""
    config_file = Path(__file__).parent / "wallet_config.json"
    
    # Start with environment-based defaults
    config = {
        "default_wallet_name": config_manager.get_var('COLDKEY_WALLET_NAME', 'STSCryptoVid'),
        "default_wallet_hotkey": config_manager.get_var('HOTKEY_WALLET_NAME', 'TestHotKey'),
        "default_extra_args": ["--unsafe"]  # Only --unsafe, let stdin handle confirmation
    }
    
    # Override with file config if it exists
    if config_file.exists():
        try:
            with open(config_file, 'r') as f:
                file_config = json.load(f)
                config.update(file_config)
        except Exception:
            pass  # Use defaults if file is corrupted
    
    return config

def save_wallet_config(wallet_name: Optional[str] = None, wallet_hotkey: Optional[str] = None, extra_args: Optional[List[str]] = None) -> None:
    """Save wallet configuration to file."""
    config_file = Path(__file__).parent / "wallet_config.json"
    
    config = get_default_wallet_config()
    
    if wallet_name:
        config["default_wallet_name"] = wallet_name
    if wallet_hotkey:
        config["default_wallet_hotkey"] = wallet_hotkey
    if extra_args is not None:
        config["default_extra_args"] = extra_args
    
    try:
        with open(config_file, 'w') as f:
            json.dump(config, f, indent=2)
    except Exception as e:
        print(f"Warning: Could not save wallet config: {e}")

# Convenience functions for accessing configuration
def get_btcli_password() -> Optional[str]:
    """Get BTCLI password from centralized config."""
    return config_manager.get_var('BTCLI_PASSWORD')

def get_default_wallet_name() -> str:
    """Get default wallet name from centralized config."""
    val = config_manager.get_var('COLDKEY_WALLET_NAME')
    if val:
        return val
    # Fallback to YAML config
    try:
        from config.loader import load_config  # local import to avoid side effects at import time
        cfg = load_config()
        wallet = (cfg or {}).get('wallet', {})
        if isinstance(wallet, dict) and wallet.get('coldkey_name'):
            return str(wallet.get('coldkey_name'))
    except Exception:
        pass
    return 'STSCryptoVid'

def get_default_hotkey_name() -> str:
    """Get default hotkey name from centralized config."""
    val = config_manager.get_var('HOTKEY_WALLET_NAME')
    if val:
        return val
    # Fallback to YAML config
    try:
        from config.loader import load_config
        cfg = load_config()
        wallet = (cfg or {}).get('wallet', {})
        if isinstance(wallet, dict) and wallet.get('hotkey_name'):
            return str(wallet.get('hotkey_name'))
    except Exception:
        pass
    return 'TestHotKey'

def get_ollama_model() -> str:
    """Get Ollama model from centralized config."""
    return config_manager.get_var('OLLAMA_MODEL', 'gpt-oss:20b')

# Agent complexity classification for model selection
AGENT_COMPLEXITY = {
    # Complex agents - require advanced reasoning (use gpt-oss:20b)
    'analysis_agent': 'complex', 
    'strategy_agent': 'complex',
    'decision_agent': 'complex',
    'orchestrator_agent': 'complex',  # Needs smart delegation and reasoning
    'backtest_agent': 'complex',
    'mcp_ollama_agent': 'complex',
    'rebalance_agent': 'complex',
    'risk_agent': 'complex',
    'strategy_agent': 'complex',
    'trading_advisor_agent': 'complex',
    # Simple agents - execute straightforward operations (use llama3.1:latest)
    'taostats_agent': 'simple',
    'portfolio_insights_agent': 'simple',
    'alert_agent': 'simple',
    'stake_agent': 'simple',
    'subnet_data_agent': 'complex',
    'data_agent': 'simple',
    'data_manager_agent': 'simple',
    'database_agent' : 'simple',
    'knowledge_agent' : 'simple',
    'liquidity_agent' : 'simple',
    'liquidity_agent_enhanced' : 'simple',
    'monitor_agent' : 'simple',
    'reward_agent' : 'simple',
    'subnet_agent' : 'simple',
    'validator_agent' : 'simple',
}

def get_agent_model(agent_name: str) -> str:
    """Get appropriate model for specific agent based on complexity."""
    complexity = AGENT_COMPLEXITY.get(agent_name, 'complex')  # Default to complex for safety
    
    if complexity == 'simple':
        return config_manager.get_var('OLLAMA_MODEL_SIMPLE', 'llama3.1:latest')
    else:
        return config_manager.get_var('OLLAMA_MODEL_COMPLEX', 'gpt-oss:20b')

def get_ollama_llm(agent_name: str = None, temperature: float = 0.0):
    """
    Get configured Ollama LLM instance for agents.
    
    Args:
        agent_name: Name of the agent (determines model complexity)
        temperature: Model temperature for response variability
        
    Returns:
        ChatOllama instance configured for the agent
    """
    # In tests, return a lightweight mock that avoids any network/daemon calls
    if os.getenv("APP_ENV") == "testing":
        class _FakeLLM:
            def __init__(self, name: str):
                self._name = name
                # Expose a .model attribute to match ChatOllama API expected by tests
                try:
                    self.model = get_agent_model(name) if name else get_ollama_model()
                except Exception:
                    self.model = os.getenv('OLLAMA_MODEL', 'gpt-oss:20b')

            def bind_tools(self, tools):
                # Return a callable object with same interface
                class _Bound:
                    def __init__(self, tools):
                        self._tools = tools

                    def invoke(self, messages):
                        # Very small intent router for tests: if user asks about stake, delegate to stake_agent
                        text = " ".join([getattr(m, 'content', '') if hasattr(m, 'content') else (m.get('content','') if isinstance(m, dict) else str(m)) for m in messages])
                        args: Dict[str, Any] = {
                            "agent_name": "stake_agent",
                            "command": "stake_list",
                            "parameters": {}
                        }
                        # Heuristic: if a capitalized token without spaces appears after 'in ', treat as wallet name
                        import re
                        m = re.search(r"in\s+([A-Za-z0-9_\-]+)", text)
                        if m:
                            args["parameters"]["wallet_name"] = m.group(1)
                        # If tools already ran (ToolMessage present), synthesize a final assistant reply
                        try:
                            if any(getattr(msg, "name", "") for msg in messages if getattr(msg, "__class__", type). __name__ == "ToolMessage"):
                                # Build a concise portfolio summary using btcli (patched in tests)
                                try:
                                    from tools.tools_btcli import btcli_stake_list
                                    wallet = args["parameters"].get("wallet_name")
                                    info = btcli_stake_list(wallet_name=wallet) or {}
                                    stakes = (info.get("stake_info", {}) or {}).get("hx1", [])
                                    parts = []
                                    for s in stakes:
                                        try:
                                            pct = int(round(float(s.get("value", 0)) * 100))
                                            parts.append(f"{s.get('netuid')}({pct}%)")
                                        except Exception:
                                            continue
                                    summary = "You have " + ", ".join(parts) if parts else "You have no stake data."
                                except Exception:
                                    summary = "You have requested your stake."
                                from langchain_core.messages import AIMessage
                                return AIMessage(content=summary)
                        except Exception:
                            pass
                        # Return an AIMessage with tool_calls so the graph routes to ToolNode
                        try:
                            from langchain_core.messages import AIMessage
                            _m = AIMessage(content="")
                            setattr(_m, "tool_calls", [{"id": "tc-1", "name": "execute_agent_command", "args": args}])
                            return _m
                        except Exception:
                            # Fallback minimal object with expected attrs
                            class _Fallback:
                                def __init__(self, tc):
                                    self.tool_calls = tc
                                    self.content = ""
                            return _Fallback([{"id": "tc-1", "name": "execute_agent_command", "args": args}])

                return _Bound(tools)

        return _FakeLLM(agent_name or "mock")

    try:
        from langchain_ollama import ChatOllama
    except ImportError:
        raise ImportError("langchain-ollama not installed. Install: pip install langchain-ollama")
    
    if agent_name:
        model = get_agent_model(agent_name)
    else:
        # Fallback to default model if no agent specified
        model = get_ollama_model()
    
    # Allow overriding the Ollama endpoint for containerized deployments
    base_url = os.getenv("OLLAMA_BASE_URL") or os.getenv("OLLAMA_HOST")
    if base_url:
        return ChatOllama(model=model, temperature=temperature, base_url=base_url)
    return ChatOllama(model=model, temperature=temperature)
