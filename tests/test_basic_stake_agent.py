#!/usr/bin/env python3
"""
Simple test script for basic stake agent functionality without enhanced tools.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from tools.tools_btcli import btcli_stake_add, btcli_stake_list
from config.config import get_default_wallet_config

def test_basic_stake_operations():
    """Test basic stake operations without the full agent"""
    print("=== Basic Stake Agent Test ===\n")
    
    # Get default config
    config = get_default_wallet_config()
    print(f"Using wallet: {config['default_wallet_name']}")
    print(f"Using hotkey: {config['default_wallet_hotkey']}\n")
    
    # Test 1: List current stakes
    print("1. Listing current stakes...")
    try:
        stake_result = btcli_stake_list.invoke({
            "wallet_name": config['default_wallet_name']
        })
        print(f"Stake list result: {stake_result.get('returncode', 'unknown')}")
        if stake_result.get('stderr'):
            print(f"Stderr: {stake_result['stderr'][:200]}")
        print()
    except Exception as e:
        print(f"Error listing stakes: {e}\n")
    
    # Test 2: Add stake to subnet 82
    print("2. Adding 0.1 TAO stake to subnet 82...")
    try:
        add_result = btcli_stake_add.invoke({
            "wallet_name": config['default_wallet_name'],
            "wallet_hotkey": config['default_wallet_hotkey'],
            "netuid": 82,
            "amount": "0.1",
            "auto_confirm": True
        })
        print(f"Stake add result: {add_result.get('returncode', 'unknown')}")
        if add_result.get('stdout'):
            print(f"Stdout: {add_result['stdout'][:300]}")
        if add_result.get('stderr'):
            print(f"Stderr: {add_result['stderr'][:300]}")
        print()
    except Exception as e:
        print(f"Error adding stake: {e}\n")
    
    print("✅ Basic stake operations test completed")

if __name__ == "__main__":
    test_basic_stake_operations()
