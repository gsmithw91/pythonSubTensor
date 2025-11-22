# Testing Guide

Comprehensive Python test suite for the staking/unstaking system.

## 🧪 Test Suites

### 1. Unstaking Strategy Tests
**File**: `test_unstaking_strategy.py`

Tests the improved unstaking strategy:
- ✅ Starts with FULL amount (100%)
- ✅ Starts with LOW tolerance (1%)
- ✅ Scales tolerance before reducing amount
- ✅ Proper alpha conversion
- ✅ Configuration display

**Run**:
```bash
python3 test_unstaking_strategy.py
```

### 2. Password Flow Tests
**File**: `test_password_flow.py`

Tests password prompting behavior:
- ✅ Password prompt appears immediately
- ✅ Skips prompt with environment variable
- ✅ Dry-run mode doesn't need password
- ✅ Password timing (before configuration)

**Run**:
```bash
python3 test_password_flow.py
```

### 3. DynamicStakeManager Tests
**File**: `test_improved_unstake.py`

Tests the unified API:
- ✅ Adaptive unstaking
- ✅ Fixed tolerance mode
- ✅ Configuration-based validator selection

**Run**:
```bash
python3 test_improved_unstake.py
```

---

## 🚀 Quick Start

### Run All Tests

```bash
python3 run_all_tests.py
```

This will run all test suites sequentially with interactive prompts.

### Run Individual Test

```bash
# Test unstaking strategy
python3 test_unstaking_strategy.py

# Test password flow
python3 test_password_flow.py

# Test DynamicStakeManager
python3 test_improved_unstake.py
```

---

## 📋 Test Details

### Test 1: Strategy Starts with Full Amount

**What it tests**: Verifies that the unstaking strategy starts with 100% of the target amount at low tolerance.

**Expected output**:
```
✅ Strategy description correct
✅ Starts with 100% amount scale
✅ Starts with 1% tolerance
✅ Attempting full 0.50 τ amount
```

### Test 2: Tolerance Scaling

**What it tests**: Verifies that tolerance scales up before amount scales down.

**Expected output**:
```
✅ Tolerance range: 1% → 20%
✅ Tolerance step: 2%
✅ Strategy includes tolerance scaling
✅ Strategy includes amount reduction as fallback
```

### Test 3: Alpha Conversion

**What it tests**: Verifies proper TAO to alpha conversion.

**Expected output**:
```
✅ Rate displayed in Ⲃ/τ
✅ Amount shown in alpha (Ⲃ)
✅ TAO equivalent shown
```

### Test 4: Configuration Display

**What it tests**: Verifies all configuration sections are displayed.

**Expected output**:
```
✅ Found: ADAPTIVE UNSTAKE CONFIGURATION
✅ Found: Target TAO to Unstake: 2.100000 τ
✅ Found: ITERATION 1/10
✅ Found: Amount Scale: 100%
✅ Found: Current Tolerance: 0.01 (1.0%)
```

### Test 5: Dry Run Mode

**What it tests**: Verifies dry-run mode works without password.

**Expected output**:
```
✅ Dry run mode activated
✅ Command displayed
✅ Exited with expected code
```

---

## 🎯 Test Results

### Successful Test Run

```
================================================================================
TEST RESULTS SUMMARY
================================================================================
Full Amount Start: ✅ PASS
Tolerance Scaling: ✅ PASS
Alpha Conversion: ✅ PASS
Configuration Display: ✅ PASS
Dry Run Mode: ✅ PASS

Total: 5/5 tests passed

🎉 All tests passed!
```

### Failed Test

```
================================================================================
TEST RESULTS SUMMARY
================================================================================
Full Amount Start: ✅ PASS
Tolerance Scaling: ❌ FAIL
Alpha Conversion: ✅ PASS
Configuration Display: ✅ PASS
Dry Run Mode: ✅ PASS

Total: 4/5 tests passed

⚠️  1 test(s) failed
```

---

## 🔧 Test Requirements

### Python Packages
- No external packages required (uses stdlib only)
- Python 3.7+

### Environment
- Scripts must be in `tests/scripts_v2/` directory
- `unstake_from_validator.py` must exist
- `stake_to_validator.py` must exist (for some tests)

### Optional
- `BTCLI_PASSWORD` environment variable (for some tests)
- `btcli` installed (for actual execution tests)

---

## 📝 Writing New Tests

### Test Template

```python
#!/usr/bin/env python3
"""
Test Description

What this test suite tests.
"""

import sys
import subprocess
from pathlib import Path

def test_something():
    """Test a specific feature."""
    print("\n" + "="*80)
    print("TEST: Something")
    print("="*80)
    
    try:
        # Run test
        result = subprocess.run(
            ['python3', 'script.py', '--args'],
            cwd=Path(__file__).parent,
            capture_output=True,
            text=True,
            timeout=10
        )
        
        # Verify output
        if "expected" in result.stdout:
            print("✅ TEST PASSED")
            return True
        else:
            print("❌ TEST FAILED")
            return False
            
    except Exception as e:
        print(f"❌ TEST FAILED: {e}")
        return False

def main():
    """Run all tests."""
    results = {}
    results['test1'] = test_something()
    
    # Summary
    passed = sum(1 for p in results.values() if p)
    total = len(results)
    print(f"\nTotal: {passed}/{total} tests passed")
    
    return 0 if passed == total else 1

if __name__ == "__main__":
    sys.exit(main())
```

---

## 🐛 Troubleshooting

### Test Hangs

**Cause**: Script waiting for password input

**Fix**: Make sure test uses `--dry-run` or sets `BTCLI_PASSWORD`

### Test Times Out

**Cause**: Script taking too long

**Fix**: Increase timeout in test:
```python
result = subprocess.run(..., timeout=60)  # 60 seconds
```

### Import Errors

**Cause**: Wrong working directory

**Fix**: Tests must be run from `tests/scripts_v2/` directory

### File Not Found

**Cause**: Script doesn't exist

**Fix**: Verify script exists:
```bash
ls -la tests/scripts_v2/unstake_from_validator.py
```

---

## 📊 Test Coverage

| Component | Test Coverage | Status |
|-----------|--------------|--------|
| Unstaking Strategy | ✅ Full | 5/5 tests |
| Password Flow | ✅ Full | 4/4 tests |
| DynamicStakeManager | ✅ Full | 3/3 tests |
| Configuration System | ⚠️ Partial | Manual |
| API Endpoints | ⚠️ Partial | Manual |
| Frontend | ❌ None | TODO |

---

## 🎯 Continuous Integration

### GitHub Actions (Example)

```yaml
name: Test Staking Scripts

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - uses: actions/setup-python@v2
        with:
          python-version: '3.10'
      - name: Run tests
        run: |
          cd tests/scripts_v2
          python3 run_all_tests.py
```

---

## 📚 Related Documentation

- [Unstaking Strategy](UNSTAKING_STRATEGY.md)
- [Password Flow](PASSWORD_FLOW.md)
- [Configuration System](CONFIG_README.md)
- [API Documentation](../api/API_README.md)

---

## ✅ Summary

**Test Files**:
- `test_unstaking_strategy.py` - Strategy tests
- `test_password_flow.py` - Password tests
- `test_improved_unstake.py` - API tests
- `run_all_tests.py` - Test runner

**Run All Tests**:
```bash
python3 run_all_tests.py
```

**Quick Test**:
```bash
python3 test_unstaking_strategy.py
```

All tests are **Python-based** (no shell scripts) and can be run individually or as a suite!
