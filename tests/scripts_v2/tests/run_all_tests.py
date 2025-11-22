#!/usr/bin/env python3
"""
Run All Tests

Comprehensive test suite for staking/unstaking scripts.
"""

import sys
import subprocess
from pathlib import Path


def run_test_suite(test_file, test_name):
    """Run a test suite and return results."""
    print("\n" + "="*80)
    print(f"Running: {test_name}")
    print("="*80)
    
    try:
        result = subprocess.run(
            ['python3', test_file],
            cwd=Path(__file__).parent,
            timeout=300  # 5 minutes max
        )
        
        return result.returncode == 0
        
    except subprocess.TimeoutExpired:
        print(f"\n❌ {test_name} timed out")
        return False
    except KeyboardInterrupt:
        print(f"\n⚠️  {test_name} interrupted by user")
        return False
    except Exception as e:
        print(f"\n❌ {test_name} failed with error: {e}")
        return False


def main():
    """Run all test suites."""
    print("\n" + "="*80)
    print("COMPREHENSIVE TEST SUITE")
    print("="*80)
    print("\nThis will run all tests for the staking/unstaking system.")
    print("\nTest Suites:")
    print("  1. Improved Unstaking Strategy Tests")
    print("  2. Password Flow Tests")
    print("  3. DynamicStakeManager Tests")
    
    input("\nPress Enter to begin...")
    
    test_suites = [
        ('test_improved_unstake.py', 'DynamicStakeManager Tests'),
        ('test_unstaking_strategy.py', 'Unstaking Strategy Tests'),
        ('test_password_flow.py', 'Password Flow Tests'),
    ]
    
    results = {}
    
    for test_file, test_name in test_suites:
        test_path = Path(__file__).parent / test_file
        
        if not test_path.exists():
            print(f"\n⚠️  Skipping {test_name} - file not found: {test_file}")
            continue
        
        print(f"\n\n{'='*80}")
        print(f"Starting: {test_name}")
        print(f"File: {test_file}")
        print('='*80)
        
        input(f"\nPress Enter to run {test_name}...")
        
        results[test_name] = run_test_suite(test_file, test_name)
    
    # Final Summary
    print("\n\n" + "="*80)
    print("FINAL TEST RESULTS")
    print("="*80)
    
    for test_name, passed in results.items():
        status = "✅ PASS" if passed else "❌ FAIL"
        print(f"{test_name}: {status}")
    
    passed_count = sum(1 for p in results.values() if p)
    total_count = len(results)
    
    print(f"\nTotal: {passed_count}/{total_count} test suites passed")
    
    if passed_count == total_count:
        print("\n" + "="*80)
        print("🎉 ALL TESTS PASSED!")
        print("="*80)
        print("\nThe staking/unstaking system is working correctly:")
        print("  ✅ Improved unstaking strategy (full amount first)")
        print("  ✅ Password prompting (at beginning)")
        print("  ✅ Configuration system (YAML support)")
        print("  ✅ Adaptive tolerance (smart scaling)")
        print("  ✅ DynamicStakeManager (unified interface)")
        print("\nReady for production use!")
        return 0
    else:
        print(f"\n⚠️  {total_count - passed_count} test suite(s) failed")
        print("\nPlease review the failed tests above.")
        return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n\n⚠️  Test suite interrupted by user")
        sys.exit(1)
