#!/usr/bin/env python3
"""
Test script for improved unstaking strategy
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from tests.scripts_v2.dynamic_stake_manager import DynamicStakeManager

def test_unstake_strategy():
    """Test the improved unstaking strategy."""
    
    print("\n" + "="*80)
    print("TESTING IMPROVED UNSTAKING STRATEGY")
    print("="*80)
    
    # Initialize manager with config
    manager = DynamicStakeManager(
        config_file="stake_config.yaml",
        dry_run=True,  # DRY RUN - no actual transactions
        verbose=True
    )
    
    print(f"\nWallet: {manager.wallet_name}")
    print(f"Hotkey: {manager.wallet_hotkey}")
    
    # Test 1: Unstake with adaptive strategy
    print("\n" + "="*80)
    print("TEST 1: Unstake 0.50 TAO from Netuid 118 (Adaptive)")
    print("="*80)
    
    result = manager.unstake(
        netuid=118,
        target_tao=0.50,
        adaptive=True,
        tolerance=0.20  # Max 20% tolerance
    )
    
    print(f"\n📊 RESULT:")
    print(f"   Success: {result.success}")
    print(f"   Operation: {result.operation}")
    print(f"   Target: {result.target_amount:.6f} τ")
    print(f"   Actual: {result.actual_amount:.6f} τ")
    print(f"   Iterations: {result.iterations}")
    print(f"   Final Tolerance: {result.final_tolerance*100:.1f}%")
    print(f"   Validator: {result.validator_hotkey or 'Self-staking'}")
    print(f"   Execution Time: {result.execution_time:.2f}s")
    
    # Test 2: Unstake with fixed tolerance
    print("\n" + "="*80)
    print("TEST 2: Unstake 0.20 TAO from Netuid 119 (Fixed Tolerance)")
    print("="*80)
    
    result2 = manager.unstake(
        netuid=119,
        target_tao=0.20,
        adaptive=False,
        tolerance=0.10  # Fixed 10% tolerance
    )
    
    print(f"\n📊 RESULT:")
    print(f"   Success: {result2.success}")
    print(f"   Target: {result2.target_amount:.6f} τ")
    print(f"   Actual: {result2.actual_amount:.6f} τ")
    print(f"   Iterations: {result2.iterations}")
    print(f"   Final Tolerance: {result2.final_tolerance*100:.1f}%")
    
    # Test 3: Unstake from configured validator
    print("\n" + "="*80)
    print("TEST 3: Unstake using Configured Validator")
    print("="*80)
    
    if manager.config_manager:
        validator = manager.config_manager.get_validator(119)
        print(f"   Configured validator for 119: {validator[:15] if validator else 'None'}...")
    
    result3 = manager.unstake(
        netuid=119,
        target_tao=0.30,
        adaptive=True
    )
    
    print(f"\n📊 RESULT:")
    print(f"   Success: {result3.success}")
    print(f"   Validator Used: {result3.validator_hotkey[:15] if result3.validator_hotkey else 'Self-staking'}...")
    
    # Summary
    print("\n" + "="*80)
    print("TEST SUMMARY")
    print("="*80)
    print(f"✅ Test 1 (Adaptive): {'PASS' if result.iterations > 0 else 'FAIL'}")
    print(f"✅ Test 2 (Fixed): {'PASS' if result2.iterations > 0 else 'FAIL'}")
    print(f"✅ Test 3 (Config): {'PASS' if result3.iterations > 0 else 'FAIL'}")
    print("\n🎉 All tests completed!")
    print("\nNOTE: This was a DRY RUN - no actual transactions were executed")
    print("      Set dry_run=False to execute real transactions")


if __name__ == "__main__":
    test_unstake_strategy()
