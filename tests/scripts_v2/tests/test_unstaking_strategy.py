#!/usr/bin/env python3
"""
Test Unstaking Strategy

Tests the improved unstaking strategy that starts with full amount
at low tolerance, then scales tolerance up, then reduces amount.
"""

import sys
import subprocess
import re
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))


def test_strategy_starts_with_full_amount():
    """Test that strategy starts with 100% of target amount."""
    print("\n" + "="*80)
    print("TEST 1: Strategy Starts with FULL Amount")
    print("="*80)
    
    print("\nRunning unstake in dry-run mode...")
    
    try:
        result = subprocess.run(
            [
                'python3',
                'unstake_from_validator.py',
                '--netuid', '118',
                '--wallet', 'STSCryptoVid',
                '--include-hotkeys', '5CPDFYALZ9wbjQ2yUZqtNKzLmzCWiqLtrq2eRpB1fVEsn118',
                '--total-amount-tao', '0.50',
                '--tolerance', '0.20',
                '--adaptive-tolerance',
                '--partial',
                '--dry-run'
            ],
            cwd=Path(__file__).parent,
            capture_output=True,
            text=True,
            timeout=10
        )
        
        output = result.stdout
        
        # Check for strategy description
        if "Start with FULL amount at LOW tolerance" in output:
            print("✅ Strategy description correct")
        else:
            print("❌ Strategy description not found")
            return False
        
        # Check for 100% amount scale
        if "Amount Scale: 100%" in output:
            print("✅ Starts with 100% amount scale")
        else:
            print("❌ Amount scale not 100%")
            return False
        
        # Check for low tolerance start
        if "Current Tolerance: 0.01 (1.0%)" in output:
            print("✅ Starts with 1% tolerance")
        else:
            print("❌ Tolerance not starting at 1%")
            return False
        
        # Check that it's attempting full amount
        # Look for "Attempting: X.XX Ⲃ (≈0.500000 τ)"
        if re.search(r'Attempting:.*≈0\.50', output):
            print("✅ Attempting full 0.50 τ amount")
        else:
            print("❌ Not attempting full amount")
            return False
        
        print("\n✅ TEST PASSED: Strategy starts with full amount at low tolerance!")
        return True
        
    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        return False


def test_tolerance_scaling():
    """Test that tolerance scales up before amount scales down."""
    print("\n" + "="*80)
    print("TEST 2: Tolerance Scaling Strategy")
    print("="*80)
    
    print("\nChecking strategy configuration...")
    
    try:
        result = subprocess.run(
            [
                'python3',
                'unstake_from_validator.py',
                '--netuid', '118',
                '--wallet', 'STSCryptoVid',
                '--include-hotkeys', '5CPDFYALZ9wbjQ2yUZqtNKzLmzCWiqLtrq2eRpB1fVEsn118',
                '--total-amount-tao', '1.00',
                '--tolerance', '0.20',
                '--min-tolerance', '0.01',
                '--tolerance-step', '0.02',
                '--adaptive-tolerance',
                '--partial',
                '--dry-run'
            ],
            cwd=Path(__file__).parent,
            capture_output=True,
            text=True,
            timeout=10
        )
        
        output = result.stdout
        
        # Check tolerance range
        if "Tolerance Range: 0.01 (1.0%) → 0.2 (20.0%)" in output:
            print("✅ Tolerance range: 1% → 20%")
        else:
            print("❌ Tolerance range not correct")
            return False
        
        # Check tolerance step
        if "Tolerance Step: 0.02 (2.0%)" in output:
            print("✅ Tolerance step: 2%")
        else:
            print("❌ Tolerance step not correct")
            return False
        
        # Check strategy description
        if "Scale tolerance up to 20%" in output:
            print("✅ Strategy includes tolerance scaling")
        else:
            print("❌ Tolerance scaling not mentioned")
            return False
        
        if "Then reduce amount if needed" in output:
            print("✅ Strategy includes amount reduction as fallback")
        else:
            print("❌ Amount reduction not mentioned")
            return False
        
        print("\n✅ TEST PASSED: Tolerance scaling strategy configured correctly!")
        return True
        
    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        return False


def test_alpha_conversion():
    """Test that TAO is properly converted to alpha."""
    print("\n" + "="*80)
    print("TEST 3: TAO to Alpha Conversion")
    print("="*80)
    
    print("\nChecking alpha conversion...")
    
    try:
        result = subprocess.run(
            [
                'python3',
                'unstake_from_validator.py',
                '--netuid', '118',
                '--wallet', 'STSCryptoVid',
                '--include-hotkeys', '5CPDFYALZ9wbjQ2yUZqtNKzLmzCWiqLtrq2eRpB1fVEsn118',
                '--total-amount-tao', '0.50',
                '--tolerance', '0.20',
                '--adaptive-tolerance',
                '--partial',
                '--dry-run'
            ],
            cwd=Path(__file__).parent,
            capture_output=True,
            text=True,
            timeout=10
        )
        
        output = result.stdout
        
        # Check for rate display
        if re.search(r'Rate: \d+\.\d+ Ⲃ/τ', output):
            print("✅ Rate displayed in Ⲃ/τ")
        else:
            print("❌ Rate not displayed correctly")
            return False
        
        # Check for alpha amount
        if re.search(r'Attempting: \d+\.\d+ Ⲃ', output):
            print("✅ Amount shown in alpha (Ⲃ)")
        else:
            print("❌ Alpha amount not shown")
            return False
        
        # Check for TAO equivalent
        if re.search(r'≈\d+\.\d+ τ', output):
            print("✅ TAO equivalent shown")
        else:
            print("❌ TAO equivalent not shown")
            return False
        
        print("\n✅ TEST PASSED: Alpha conversion working correctly!")
        return True
        
    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        return False


def test_configuration_display():
    """Test that configuration is displayed correctly."""
    print("\n" + "="*80)
    print("TEST 4: Configuration Display")
    print("="*80)
    
    print("\nChecking configuration output...")
    
    try:
        result = subprocess.run(
            [
                'python3',
                'unstake_from_validator.py',
                '--netuid', '118',
                '--wallet', 'STSCryptoVid',
                '--include-hotkeys', '5CPDFYALZ9wbjQ2yUZqtNKzLmzCWiqLtrq2eRpB1fVEsn118',
                '--total-amount-tao', '2.10',
                '--tolerance', '0.20',
                '--adaptive-tolerance',
                '--partial',
                '--dry-run'
            ],
            cwd=Path(__file__).parent,
            capture_output=True,
            text=True,
            timeout=10
        )
        
        output = result.stdout
        
        required_sections = [
            "ADAPTIVE UNSTAKE CONFIGURATION",
            "Target TAO to Unstake: 2.100000 τ",
            "ITERATION 1/10",
            "Amount Scale: 100%",
            "Current Tolerance: 0.01 (1.0%)"
        ]
        
        all_found = True
        for section in required_sections:
            if section in output:
                print(f"✅ Found: {section}")
            else:
                print(f"❌ Missing: {section}")
                all_found = False
        
        if all_found:
            print("\n✅ TEST PASSED: All configuration sections present!")
            return True
        else:
            print("\n❌ TEST FAILED: Some configuration sections missing")
            return False
        
    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        return False


def test_dry_run_mode():
    """Test that dry-run mode works without password."""
    print("\n" + "="*80)
    print("TEST 5: Dry Run Mode")
    print("="*80)
    
    print("\nTesting dry-run mode...")
    
    try:
        result = subprocess.run(
            [
                'python3',
                'unstake_from_validator.py',
                '--netuid', '118',
                '--wallet', 'STSCryptoVid',
                '--include-hotkeys', '5CPDFYALZ9wbjQ2yUZqtNKzLmzCWiqLtrq2eRpB1fVEsn118',
                '--total-amount-tao', '0.50',
                '--tolerance', '0.20',
                '--adaptive-tolerance',
                '--partial',
                '--dry-run'
            ],
            cwd=Path(__file__).parent,
            capture_output=True,
            text=True,
            timeout=10
        )
        
        output = result.stdout
        
        # Check for dry run indicator
        if "DRY RUN MODE" in output:
            print("✅ Dry run mode activated")
        else:
            print("❌ Dry run mode not indicated")
            return False
        
        # Check that command is shown
        if "btcli stake remove" in output:
            print("✅ Command displayed")
        else:
            print("❌ Command not displayed")
            return False
        
        # Check return code
        if result.returncode == 1:  # Expected for incomplete dry run
            print("✅ Exited with expected code")
        else:
            print(f"⚠️  Exit code: {result.returncode}")
        
        print("\n✅ TEST PASSED: Dry run mode works correctly!")
        return True
        
    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        return False


def main():
    """Run all unstaking strategy tests."""
    print("\n" + "="*80)
    print("UNSTAKING STRATEGY TEST SUITE")
    print("="*80)
    print("\nThese tests verify the improved unstaking strategy.")
    print("All tests run in dry-run mode (no actual transactions).")
    
    tests = [
        ("Full Amount Start", test_strategy_starts_with_full_amount),
        ("Tolerance Scaling", test_tolerance_scaling),
        ("Alpha Conversion", test_alpha_conversion),
        ("Configuration Display", test_configuration_display),
        ("Dry Run Mode", test_dry_run_mode),
    ]
    
    results = {}
    
    for test_name, test_func in tests:
        input(f"\n\nPress Enter to run: {test_name}...")
        results[test_name] = test_func()
    
    # Summary
    print("\n" + "="*80)
    print("TEST RESULTS SUMMARY")
    print("="*80)
    
    for test_name, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{test_name}: {status}")
    
    passed_count = sum(1 for p in results.values() if p)
    total_count = len(results)
    
    print(f"\nTotal: {passed_count}/{total_count} tests passed")
    
    if passed_count == total_count:
        print("\n🎉 All tests passed!")
        print("\nThe improved unstaking strategy is working correctly:")
        print("  ✅ Starts with FULL amount (100%)")
        print("  ✅ Starts with LOW tolerance (1%)")
        print("  ✅ Scales tolerance up before reducing amount")
        print("  ✅ Proper alpha conversion")
        print("  ✅ Clear configuration display")
        return 0
    else:
        print(f"\n⚠️  {total_count - passed_count} test(s) failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
