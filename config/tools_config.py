"""Configuration management tools for wallet settings."""

from typing import Optional, Dict, Any
from config.config import get_default_wallet_config, save_wallet_config

def show_wallet_config() -> Dict[str, Any]:
    """Show current default wallet configuration."""
    config = get_default_wallet_config()
    return {
        "current_config": config,
        "config_file": "wallet_config.json"
    }

def set_wallet_config(
    wallet_name: Optional[str] = None,
    wallet_hotkey: Optional[str] = None,
    extra_args: Optional[list] = None
) -> Dict[str, Any]:
    """Set default wallet configuration."""
    old_config = get_default_wallet_config()
    
    save_wallet_config(
        wallet_name=wallet_name,
        wallet_hotkey=wallet_hotkey,
        extra_args=extra_args
    )
    
    new_config = get_default_wallet_config()
    
    return {
        "old_config": old_config,
        "new_config": new_config,
        "message": "Wallet configuration updated successfully"
    }

if __name__ == "__main__":
    # Example usage
    print("Current config:", show_wallet_config())
    
    # Example: Update config
    # set_wallet_config(wallet_name="MyWallet", wallet_hotkey="MyHotkey")
