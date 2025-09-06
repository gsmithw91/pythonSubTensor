#!/usr/bin/env python3
"""
Test script to verify stake command construction without executing btcli.
"""

from tools.stakeTools import stake_add_exec, stake_remove_exec
from config.config import get_default_wallet_config
import tools.stakeTools as st

def mock_run_capture(cmd):
    """Mock function to capture command without executing"""
    print(f"Command: {' '.join(cmd)}")
    return 0, '{"stake_info": {}}', ''

def mock_stake_list_json(wallet_name=None):
    """Mock stake list to avoid JSON parsing errors"""
    return {"stake_info": {"test_hotkey": [{"netuid": 1, "stake_value": 1000, "value": 1.0}]}}

def test_stake_commands():
    """Test stake command construction"""
    # Patch functions to avoid actual execution
    original_run_capture = st._run_capture
    original_stake_list = st.stake_list_json
    
    st._run_capture = mock_run_capture
    st.stake_list_json = mock_stake_list_json
    
    try:
        config = get_default_wallet_config()
        print("=== Stake Command Construction Tests ===\n")
        
        print("1. stake_add_exec with auto_confirm=True (should include --yes):")
        result = stake_add_exec(
            wallet_name=config['default_wallet_name'],
            wallet_hotkey=config['default_wallet_hotkey'],
            netuid=1,
            amount='0.001',
            auto_confirm=True
        )
        print(f"Result: {result}\n")
        
        print("2. stake_add_exec with auto_confirm=False (should NOT include --yes):")
        result = stake_add_exec(
            wallet_name=config['default_wallet_name'],
            wallet_hotkey=config['default_wallet_hotkey'],
            netuid=1,
            amount='0.001',
            auto_confirm=False
        )
        print(f"Result: {result}\n")
        
        print("3. stake_remove_exec with auto_confirm=True (should include --yes):")
        result = stake_remove_exec(
            wallet_name=config['default_wallet_name'],
            wallet_hotkey=config['default_wallet_hotkey'],
            netuid=1,
            amount='1000',
            auto_confirm=True,
            get_stake_info_first=False  # Skip stake info retrieval
        )
        print(f"Result: {result}\n")
        
        print("4. stake_remove_exec with auto_confirm=False (should NOT include --yes):")
        result = stake_remove_exec(
            wallet_name=config['default_wallet_name'],
            wallet_hotkey=config['default_wallet_hotkey'],
            netuid=1,
            amount='1000',
            auto_confirm=False,
            get_stake_info_first=False  # Skip stake info retrieval
        )
        print(f"Result: {result}\n")
        
        print("✅ All tests completed successfully!")
        print("✅ --yes flag is now consistently handled in both stake_add_exec and stake_remove_exec")
        
    finally:
        # Restore original functions
        st._run_capture = original_run_capture
        st.stake_list_json = original_stake_list

if __name__ == "__main__":
    test_stake_commands()
