# Examples

Working examples demonstrating the staking/unstaking system.

## 📁 Files

### example_with_config.py
**Configuration System Examples**

Demonstrates how to use the configuration system with YAML files.

**Examples**:
1. Load configuration from YAML
2. Programmatic configuration
3. Override configured validators
4. Per-subnet custom settings
5. Save configuration to file

**Run**:
```bash
python3 example_with_config.py
```

**Output**:
```
================================================================================
EXAMPLE 1: Using YAML Configuration
================================================================================

Wallet: STSCryptoVid
Hotkey: TestHotKey

Configured Validators:
  Netuid 115: 5C8NHZvdPvRyQRH... (SoulX Validator)
  Netuid 117: 5DkD8b5yjiwUwCb... (BrainPlay Validator)
  Netuid 118: 5CPDFYALZ9wbjQ2... (HODL ETF Validator)
  Netuid 119: 5CyLb127fBjL75T... (Akihabara Validator)

--- Staking to Netuid 119 (uses configured validator) ---
Result: ❌
Validator used: 5CyLb127fBjL75TiW3ngsEpNszDSgo4tD3kR2pgMDXBsn119
```

---

## 🎯 What You'll Learn

### Configuration Loading
- Load validators from YAML
- Access wallet configuration
- List configured validators

### Programmatic Configuration
- Create config in code
- Add validators dynamically
- Set custom settings

### Validator Override
- Use configured validator
- Override with custom validator
- Self-staking fallback

### Per-Subnet Settings
- Aggressive vs conservative
- Custom tolerance per subnet
- Different strategies

### Configuration Persistence
- Save config to YAML
- Load config from file
- Share configurations

---

## 📚 Related Documentation

- [../docs/CONFIG_README.md](../docs/CONFIG_README.md) - Configuration guide
- [../docs/DYNAMIC_MANAGER_README.md](../docs/DYNAMIC_MANAGER_README.md) - API guide
- [../config/stake_config.yaml](../config/stake_config.yaml) - Config template

---

## 💡 Usage Tips

1. **Edit Config First**: Customize `../config/stake_config.yaml`
2. **Run Examples**: See how configuration works
3. **Adapt for Your Use**: Copy patterns to your code
4. **Test with Dry-Run**: Use `dry_run=True` first

---

**All examples run in dry-run mode by default!**
