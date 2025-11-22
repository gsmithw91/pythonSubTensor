# Test Suite

Python-based test suite for staking/unstaking scripts.

## 🧪 Test Files

### run_all_tests.py
**Master test runner**

Runs all test suites sequentially with interactive prompts.

```bash
python3 run_all_tests.py
```

---

### test_unstaking_strategy.py
**Unstaking Strategy Tests**

Tests the improved unstaking strategy implementation.

**Tests**:
1. Strategy starts with full amount
2. Tolerance scaling configuration
3. TAO to alpha conversion
4. Configuration display
5. Dry-run mode

```bash
python3 test_unstaking_strategy.py
```

---

### test_password_flow.py
**Password Flow Tests**

Tests password prompting behavior.

**Tests**:
1. Password prompt appears immediately
2. Skip prompt with environment variable
3. Dry-run doesn't need password
4. Password timing verification

```bash
python3 test_password_flow.py
```

---

### test_improved_unstake.py
**DynamicStakeManager Tests**

Tests the unified API.

**Tests**:
1. Adaptive unstaking
2. Fixed tolerance mode
3. Configuration-based validator selection

```bash
python3 test_improved_unstake.py
```

---

## 🚀 Quick Start

### Run All Tests

```bash
cd tests
python3 run_all_tests.py
```

### Run Individual Test

```bash
python3 test_unstaking_strategy.py
python3 test_password_flow.py
python3 test_improved_unstake.py
```

---

## ✅ Expected Output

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

---

## 📋 Test Requirements

- Python 3.7+
- Scripts in parent directory
- No external packages needed

---

## 📚 Documentation

See [../docs/TESTING.md](../docs/TESTING.md) for complete testing guide.

---

**All tests are pure Python - no shell scripts!**
