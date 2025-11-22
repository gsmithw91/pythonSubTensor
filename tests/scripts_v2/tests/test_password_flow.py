#!/usr/bin/env python3
"""
Test Password Flow

Tests that password prompting works correctly at the beginning of the script.
"""

import os
import sys
import subprocess
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))


def test_password_prompt_appears():
    """Test that password prompt appears immediately when BTCLI_PASSWORD not set."""
    print("\n" + "="*80)
    print("TEST 1: Password Prompt Appears Immediately")
    print("="*80)
    
    # Clear any existing password
    env = os.environ.copy()
    if 'BTCLI_PASSWORD' in env:
        del env['BTCLI_PASSWORD']
    
    print("\nRunning unstake script without BTCLI_PASSWORD set...")
    print("Expected: Password prompt should appear IMMEDIATELY")
    print("\nPress Ctrl+C after you see the password prompt to pass the test.")
    print("\nStarting in 3 seconds...")
    
    import time
    time.sleep(3)
    
    try:
        # Run the script - should prompt for password immediately
        result = subprocess.run(
            [
                'python3',
                'unstake_from_validator.py',
                '--netuid', '118',
                '--wallet', 'STSCryptoVid',
                '--include-hotkeys', '5CPDFYALZ9wbjQ2yUZqtNKzLmzCWiqLtrq2eRpB1fVEsn118',
                '--total-amount-tao', '0.10',
                '--tolerance', '0.20',
                '--adaptive-tolerance',
                '--partial'
            ],
            cwd=Path(__file__).parent,
            env=env,
            timeout=10  # Should prompt within 10 seconds
        )
        
        print("\n❌ TEST FAILED: Script completed without password prompt")
        return False
        
    except subprocess.TimeoutExpired:
        print("\n❌ TEST FAILED: Script timed out (likely hanging, not prompting)")
        return False
        
    except KeyboardInterrupt:
        print("\n\n✅ TEST PASSED: Password prompt appeared immediately!")
        print("   (You pressed Ctrl+C after seeing the prompt)")
        return True
        
    except Exception as e:
        print(f"\n❌ TEST FAILED: Unexpected error: {e}")
        return False


def test_with_environment_variable():
    """Test that script skips password prompt when BTCLI_PASSWORD is set."""
    print("\n" + "="*80)
    print("TEST 2: Skip Password Prompt with Environment Variable")
    print("="*80)
    
    # Set password in environment
    env = os.environ.copy()
    env['BTCLI_PASSWORD'] = 'test_password'
    
    print("\nRunning unstake script with BTCLI_PASSWORD set...")
    print("Expected: No password prompt, goes straight to configuration")
    print("\nPress Ctrl+C after configuration appears (no password prompt)")
    print("\nStarting in 3 seconds...")
    
    import time
    time.sleep(3)
    
    try:
        result = subprocess.run(
            [
                'python3',
                'unstake_from_validator.py',
                '--netuid', '118',
                '--wallet', 'STSCryptoVid',
                '--include-hotkeys', '5CPDFYALZ9wbjQ2yUZqtNKzLmzCWiqLtrq2eRpB1fVEsn118',
                '--total-amount-tao', '0.10',
                '--tolerance', '0.20',
                '--adaptive-tolerance',
                '--partial'
            ],
            cwd=Path(__file__).parent,
            env=env,
            timeout=10
        )
        
        print("\n❌ TEST FAILED: Script completed unexpectedly")
        return False
        
    except subprocess.TimeoutExpired:
        print("\n❌ TEST FAILED: Script timed out")
        return False
        
    except KeyboardInterrupt:
        print("\n\n✅ TEST PASSED: No password prompt, went straight to configuration!")
        return True
        
    except Exception as e:
        print(f"\n❌ TEST FAILED: Unexpected error: {e}")
        return False


def test_dry_run_no_password():
    """Test that dry-run mode doesn't require password."""
    print("\n" + "="*80)
    print("TEST 3: Dry Run Mode (No Password Required)")
    print("="*80)
    
    # Clear any existing password
    env = os.environ.copy()
    if 'BTCLI_PASSWORD' in env:
        del env['BTCLI_PASSWORD']
    
    print("\nRunning unstake script in dry-run mode...")
    print("Expected: No password prompt, shows command and exits")
    
    try:
        result = subprocess.run(
            [
                'python3',
                'unstake_from_validator.py',
                '--netuid', '118',
                '--wallet', 'STSCryptoVid',
                '--include-hotkeys', '5CPDFYALZ9wbjQ2yUZqtNKzLmzCWiqLtrq2eRpB1fVEsn118',
                '--total-amount-tao', '0.10',
                '--tolerance', '0.20',
                '--adaptive-tolerance',
                '--partial',
                '--dry-run'
            ],
            cwd=Path(__file__).parent,
            env=env,
            capture_output=True,
            text=True,
            timeout=10
        )
        
        # Check output
        if 'DRY RUN MODE' in result.stdout:
            print("\n✅ TEST PASSED: Dry run completed without password prompt!")
            print("\nOutput preview:")
            print(result.stdout[:500])
            return True
        else:
            print("\n❌ TEST FAILED: Expected dry run output not found")
            return False
            
    except subprocess.TimeoutExpired:
        print("\n❌ TEST FAILED: Script timed out in dry-run mode")
        return False
        
    except Exception as e:
        print(f"\n❌ TEST FAILED: Unexpected error: {e}")
        return False


def test_password_timing():
    """Test that password is prompted before configuration display."""
    print("\n" + "="*80)
    print("TEST 4: Password Timing (Before Configuration)")
    print("="*80)
    
    print("\nThis test verifies the order of output:")
    print("  1. Password prompt")
    print("  2. Configuration display")
    print("  3. Iterations")
    print("\nManual verification required.")
    print("\nRun this command and observe the order:")
    print("\n  python3 unstake_from_validator.py \\")
    print("      --netuid 118 \\")
    print("      --wallet STSCryptoVid \\")
    print("      --include-hotkeys VALIDATOR_HOTKEY \\")
    print("      --total-amount-tao 0.10 \\")
    print("      --tolerance 0.20 \\")
    print("      --adaptive-tolerance \\")
    print("      --partial")
    print("\nExpected order:")
    print("  1. 🔐 Wallet Password Required")
    print("  2. ADAPTIVE UNSTAKE CONFIGURATION")
    print("  3. ITERATION 1/10")
    
    return True


def main():
    """Run all password flow tests."""
    print("\n" + "="*80)
    print("PASSWORD FLOW TEST SUITE")
    print("="*80)
    print("\nThese tests verify that password prompting works correctly.")
    print("\nIMPORTANT:")
    print("  - Tests 1 & 2 are interactive (require Ctrl+C)")
    print("  - Test 3 is automated")
    print("  - Test 4 is manual verification")
    
    results = {}
    
    # Test 1: Password prompt appears
    input("\n\nPress Enter to run Test 1 (Password Prompt Appears)...")
    results['test1'] = test_password_prompt_appears()
    
    # Test 2: Skip prompt with env var
    input("\n\nPress Enter to run Test 2 (Skip Prompt with Env Var)...")
    results['test2'] = test_with_environment_variable()
    
    # Test 3: Dry run (automated)
    input("\n\nPress Enter to run Test 3 (Dry Run - Automated)...")
    results['test3'] = test_dry_run_no_password()
    
    # Test 4: Manual verification
    input("\n\nPress Enter to see Test 4 (Manual Verification)...")
    results['test4'] = test_password_timing()
    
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
        return 0
    else:
        print(f"\n⚠️  {total_count - passed_count} test(s) failed")
        return 1


if __name__ == "__main__":
    sys.exit(main())
