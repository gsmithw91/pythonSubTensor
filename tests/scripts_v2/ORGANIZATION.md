# Project Organization

Clean, organized structure for the Bittensor staking/unstaking system.

## 📁 Folder Structure

```
scripts_v2/
│
├── README.md                      # Main documentation
├── ORGANIZATION.md                # This file
│
├── Core Scripts (Root Level)
├── stake_to_validator.py          # Staking script
├── unstake_from_validator.py      # Unstaking script
├── dynamic_stake_manager.py       # Unified API
├── stake_config_manager.py        # Configuration manager
│
├── config/                        # Configuration files
│   ├── README.md                  # Config guide
│   ├── stake_config.yaml         # Main configuration
│   └── my_stake_config.yaml      # Custom configuration
│
├── docs/                          # Documentation
│   ├── INDEX.md                   # Documentation index
│   ├── DYNAMIC_MANAGER_README.md # API guide
│   ├── CONFIG_README.md          # Configuration guide
│   ├── UNSTAKING_STRATEGY.md     # Strategy explanation
│   ├── PASSWORD_FLOW.md          # Password handling
│   ├── PASSWORD_SETUP.md         # Password setup
│   ├── PASSWORD_PROMPT_DEMO.md   # Password demo
│   ├── UNSTAKING_README.md       # Unstaking script guide
│   ├── TESTING.md                # Testing guide
│   └── TEST_RESULTS.md           # Test results
│
├── tests/                         # Test suite
│   ├── README.md                  # Test guide
│   ├── run_all_tests.py          # Test runner
│   ├── test_unstaking_strategy.py
│   ├── test_password_flow.py
│   └── test_improved_unstake.py
│
└── examples/                      # Usage examples
    ├── README.md                  # Examples guide
    └── example_with_config.py    # Configuration examples
```

---

## 🎯 Organization Principles

### 1. Root Level = Core Scripts
**What**: Main executable scripts
**Why**: Easy to find and run
**Files**: 
- `stake_to_validator.py`
- `unstake_from_validator.py`
- `dynamic_stake_manager.py`
- `stake_config_manager.py`

### 2. config/ = Configuration
**What**: YAML configuration files
**Why**: Separate config from code
**Files**:
- `stake_config.yaml` (template)
- `my_stake_config.yaml` (custom)

### 3. docs/ = Documentation
**What**: All markdown documentation
**Why**: Keep docs organized and findable
**Files**: 9 comprehensive guides

### 4. tests/ = Test Suite
**What**: All test scripts
**Why**: Separate tests from production code
**Files**: 4 test suites + runner

### 5. examples/ = Usage Examples
**What**: Working example scripts
**Why**: Learn by example
**Files**: Configuration examples

---

## 📚 Finding What You Need

### I want to...

**Run a script**:
- Root level: `stake_to_validator.py`, `unstake_from_validator.py`

**Configure validators**:
- `config/stake_config.yaml`
- `docs/CONFIG_README.md`

**Understand how it works**:
- `docs/UNSTAKING_STRATEGY.md`
- `docs/PASSWORD_FLOW.md`

**Use the Python API**:
- `dynamic_stake_manager.py`
- `docs/DYNAMIC_MANAGER_README.md`

**Run tests**:
- `tests/run_all_tests.py`
- `docs/TESTING.md`

**See examples**:
- `examples/example_with_config.py`
- `examples/README.md`

**Setup password**:
- `docs/PASSWORD_SETUP.md`
- `docs/PASSWORD_FLOW.md`

---

## 🗂️ File Categories

### Executable Scripts (4)
```
stake_to_validator.py
unstake_from_validator.py
dynamic_stake_manager.py
stake_config_manager.py
```

### Configuration (2)
```
config/stake_config.yaml
config/my_stake_config.yaml
```

### Documentation (10)
```
docs/INDEX.md
docs/DYNAMIC_MANAGER_README.md
docs/CONFIG_README.md
docs/UNSTAKING_STRATEGY.md
docs/PASSWORD_FLOW.md
docs/PASSWORD_SETUP.md
docs/PASSWORD_PROMPT_DEMO.md
docs/UNSTAKING_README.md
docs/TESTING.md
docs/TEST_RESULTS.md
```

### Tests (4)
```
tests/run_all_tests.py
tests/test_unstaking_strategy.py
tests/test_password_flow.py
tests/test_improved_unstake.py
```

### Examples (1)
```
examples/example_with_config.py
```

### Meta (2)
```
README.md
ORGANIZATION.md
```

---

## 🎨 Design Decisions

### Why This Structure?

1. **Root = Runnable**: Core scripts at root for easy access
2. **Folders = Categories**: Each folder has a clear purpose
3. **READMEs Everywhere**: Every folder has a README
4. **Flat When Possible**: No deep nesting
5. **Grouped by Function**: Related files together

### Benefits

✅ **Easy to Navigate**: Clear folder names
✅ **Self-Documenting**: READMEs in every folder
✅ **Scalable**: Easy to add new files
✅ **Maintainable**: Clear separation of concerns
✅ **User-Friendly**: Intuitive structure

---

## 📖 README Hierarchy

```
README.md (Main)
├── config/README.md (Configuration)
├── docs/INDEX.md (Documentation Index)
├── tests/README.md (Testing)
└── examples/README.md (Examples)
```

Each README provides:
- Overview of folder contents
- Quick start guide
- Links to detailed documentation
- Usage examples

---

## 🔄 Migration from Old Structure

### What Changed

**Before**:
```
scripts_v2/
├── All files mixed together (20+ files)
├── Hard to find documentation
└── Tests mixed with scripts
```

**After**:
```
scripts_v2/
├── Core scripts at root (4 files)
├── config/ (2 files)
├── docs/ (10 files)
├── tests/ (4 files)
└── examples/ (1 file)
```

### Benefits

- ✅ 70% reduction in root-level clutter
- ✅ Clear separation of concerns
- ✅ Easy to find what you need
- ✅ Better for version control
- ✅ Professional structure

---

## 🎯 Quick Reference

| Need | Location |
|------|----------|
| Run staking | `stake_to_validator.py` |
| Run unstaking | `unstake_from_validator.py` |
| Configure | `config/stake_config.yaml` |
| Documentation | `docs/INDEX.md` |
| Tests | `tests/run_all_tests.py` |
| Examples | `examples/` |
| API | `dynamic_stake_manager.py` |

---

## ✅ Summary

**Organization Goals**:
- ✅ Clean root directory
- ✅ Logical folder structure
- ✅ Easy navigation
- ✅ Self-documenting
- ✅ Professional appearance

**Result**:
A well-organized, maintainable codebase that's easy to navigate and understand!
