from __future__ import annotations

import json
import os
from typing import Dict, Any, Optional

# Load environment variables from .env file manually
def load_env_file():
    """Load environment variables from .env file."""
    env_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), '.env')
    if os.path.exists(env_file):
        with open(env_file, 'r') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    # Remove quotes if present
                    value = value.strip('"\'')
                    os.environ[key] = value

# Load .env file
load_env_file()

HEADER = {
    "accept": "application/json",
    "Authorization": "tao-2c6b0722-d580-4562-892a-c600a4eff397:48c959c3",
}

TAO_LIVE_URL = "https://api.taostats.io/api/price/latest/v1"
TAO_HISTORY_URL = "https://api.taostats.io/api/price/history/v1"
TAO_OHLC_URL = "https://api.taostats.io/api/price/ohlc/v1"


SUBNET_LIVE_URL = "https://api.taostats.io/api/dtao/pool/latest/v1"  # snapshot
SUBNET_HIST_URL = "https://api.taostats.io/api/dtao/pool/history/v1"  # reserves history
SUBNET_UDF_URL = "https://api.taostats.io/api/dtao/tradingview/udf/history"  # OHCL

# Default wallet configuration
DEFAULT_WALLET_CONFIG = {
    "default_wallet_name": "STSCryptoVid",
    "default_wallet_hotkey": "TestHotKey",
    "default_extra_args": ["--unsafe"]  # Only --unsafe, let stdin handle confirmation
}



def get_default_wallet_config() -> Dict[str, Any]:
    """Get default wallet configuration, with optional override from config file."""
    config_file = os.path.join(os.path.dirname(__file__), "wallet_config.json")
    
    # Start with defaults
    config = DEFAULT_WALLET_CONFIG.copy()
    
    # Override with file config if it exists
    if os.path.exists(config_file):
        try:
            with open(config_file, 'r') as f:
                file_config = json.load(f)
                config.update(file_config)
        except Exception:
            pass  # Use defaults if file is corrupted
    
    return config

def save_wallet_config(wallet_name: Optional[str] = None, wallet_hotkey: Optional[str] = None, extra_args: Optional[list] = None) -> None:
    """Save wallet configuration to file."""
    config_file = os.path.join(os.path.dirname(__file__), "wallet_config.json")
    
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
