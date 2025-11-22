# Documentation Index

Complete documentation for the Bittensor staking/unstaking system.

---

## 📚 Core Documentation

### [DYNAMIC_MANAGER_README.md](DYNAMIC_MANAGER_README.md)
**DynamicStakeManager API Guide**

Complete guide to the unified Python API for staking and unstaking.

**Topics**:
- API overview and features
- Installation and setup
- Core methods (stake, unstake, rebalance)
- Configuration classes
- Usage examples
- Advanced features

**When to read**: When using the Python API directly

---

### [CONFIG_README.md](CONFIG_README.md)
**Configuration System Guide**

How to manage validators across subnets using YAML configuration.

**Topics**:
- Configuration file structure
- Per-subnet validator mapping
- Per-subnet custom settings
- Command-line tools
- Programmatic configuration
- Best practices

**When to read**: When setting up multi-subnet configurations

---

### [UNSTAKING_STRATEGY.md](UNSTAKING_STRATEGY.md)
**Improved Unstaking Strategy**

Detailed explanation of the improved unstaking strategy.

**Topics**:
- Strategy overview and flow
- Phase-by-phase breakdown
- Performance comparison (old vs new)
- Configuration tuning
- Usage examples
- Performance metrics

**When to read**: To understand how unstaking works

---

### [PASSWORD_FLOW.md](PASSWORD_FLOW.md)
**Password Handling Guide**

How password prompting works in the scripts.

**Topics**:
- Password prompt timing
- Execution flow
- Two methods (interactive vs env var)
- Security features
- Troubleshooting
- Timeline diagram

**When to read**: When dealing with password issues

---

### [TESTING.md](TESTING.md)
**Testing Guide**

Comprehensive testing documentation.

**Topics**:
- Test suites overview
- Running tests
- Test details and expectations
- Writing new tests
- Troubleshooting
- Test coverage

**When to read**: When running or writing tests

---

## 📖 Additional Documentation

### [PASSWORD_PROMPT_DEMO.md](PASSWORD_PROMPT_DEMO.md)
**Password Prompt Demo**

Interactive examples of password prompting.

**Topics**:
- How it works
- Two methods comparison
- Usage examples
- Security features
- Troubleshooting

**When to read**: For quick password setup reference

---

### [PASSWORD_SETUP.md](PASSWORD_SETUP.md)
**Password Setup Guide**

Detailed password setup instructions.

**Topics**:
- Three setup methods
- Security best practices
- Verification steps
- Troubleshooting
- Tips and recommendations

**When to read**: First-time setup

---

### [UNSTAKING_README.md](UNSTAKING_README.md)
**Unstaking Script Guide**

Original unstaking script documentation.

**Topics**:
- Script overview
- Command-line usage
- Parameters
- Examples
- Troubleshooting

**When to read**: When using unstake_from_validator.py directly

---

### [TEST_RESULTS.md](TEST_RESULTS.md)
**Test Results Documentation**

Detailed test results and verification.

**Topics**:
- Test environment
- Test results
- Verification checklist
- Strategy comparison
- Expected behavior
- Production readiness

**When to read**: To verify test results

---

## 🎯 Quick Reference

### By Task

**Setting Up**:
1. [PASSWORD_SETUP.md](PASSWORD_SETUP.md) - Password setup
2. [CONFIG_README.md](CONFIG_README.md) - Configuration setup

**Using Scripts**:
1. [UNSTAKING_README.md](UNSTAKING_README.md) - Unstaking script
2. [DYNAMIC_MANAGER_README.md](DYNAMIC_MANAGER_README.md) - Python API

**Understanding System**:
1. [UNSTAKING_STRATEGY.md](UNSTAKING_STRATEGY.md) - How unstaking works
2. [PASSWORD_FLOW.md](PASSWORD_FLOW.md) - How passwords work

**Testing**:
1. [TESTING.md](TESTING.md) - Running tests
2. [TEST_RESULTS.md](TEST_RESULTS.md) - Test verification

---

## 📊 Documentation Map

```
User Journey
│
├─ First Time Setup
│  ├─ PASSWORD_SETUP.md
│  └─ CONFIG_README.md
│
├─ Daily Usage
│  ├─ UNSTAKING_README.md (CLI)
│  └─ DYNAMIC_MANAGER_README.md (API)
│
├─ Understanding
│  ├─ UNSTAKING_STRATEGY.md
│  └─ PASSWORD_FLOW.md
│
└─ Development
   ├─ TESTING.md
   └─ TEST_RESULTS.md
```

---

## 🔍 Find Documentation By Topic

### Configuration
- [CONFIG_README.md](CONFIG_README.md) - Main guide
- [DYNAMIC_MANAGER_README.md](DYNAMIC_MANAGER_README.md) - API integration

### Password
- [PASSWORD_FLOW.md](PASSWORD_FLOW.md) - How it works
- [PASSWORD_SETUP.md](PASSWORD_SETUP.md) - Setup guide
- [PASSWORD_PROMPT_DEMO.md](PASSWORD_PROMPT_DEMO.md) - Examples

### Unstaking
- [UNSTAKING_STRATEGY.md](UNSTAKING_STRATEGY.md) - Strategy details
- [UNSTAKING_README.md](UNSTAKING_README.md) - Script usage
- [DYNAMIC_MANAGER_README.md](DYNAMIC_MANAGER_README.md) - API usage

### Testing
- [TESTING.md](TESTING.md) - Test guide
- [TEST_RESULTS.md](TEST_RESULTS.md) - Results

### API
- [DYNAMIC_MANAGER_README.md](DYNAMIC_MANAGER_README.md) - Main API guide
- [CONFIG_README.md](CONFIG_README.md) - Configuration API

---

## 📝 Documentation Standards

All documentation follows these standards:

- ✅ **Clear Structure**: Sections with headers
- ✅ **Code Examples**: Working, copy-paste ready
- ✅ **Visual Aids**: Diagrams and tables
- ✅ **Cross-References**: Links to related docs
- ✅ **Troubleshooting**: Common issues and solutions
- ✅ **Up-to-Date**: Reflects current implementation

---

## 🆘 Need Help?

1. **Quick Start**: See [../README.md](../README.md)
2. **Password Issues**: See [PASSWORD_FLOW.md](PASSWORD_FLOW.md)
3. **Configuration**: See [CONFIG_README.md](CONFIG_README.md)
4. **Testing**: See [TESTING.md](TESTING.md)
5. **API**: See [DYNAMIC_MANAGER_README.md](DYNAMIC_MANAGER_README.md)

---

**Last Updated**: October 22, 2025
