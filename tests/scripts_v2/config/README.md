# Configuration Files

YAML configuration files for managing validators across subnets.

## 📁 Files

### stake_config.yaml
**Main Configuration Template**

Pre-configured with example validators for common subnets.

**Configured Subnets**:
- Netuid 115: SoulX
- Netuid 117: BrainPlay
- Netuid 118: HODL ETF
- Netuid 119: Akihabara

**Usage**:
```bash
# Edit this file to add your validators
vim stake_config.yaml

# Use with scripts
python3 ../examples/example_with_config.py
```

---

### my_stake_config.yaml
**Custom Configuration**

Example of a custom configuration file.

**Usage**:
```bash
# Create your own config
cp stake_config.yaml my_custom_config.yaml

# Edit it
vim my_custom_config.yaml

# Use it
python3 ../stake_config_manager.py --config my_custom_config.yaml --list
```

---

## 📋 Configuration Structure

```yaml
# Wallet settings
wallet:
  name: "STSCryptoVid"
  hotkey: "TestHotKey"

# Default settings for all subnets
defaults:
  stake_to_self: true
  tolerance: 0.10
  adaptive: true

# Validator mapping per subnet
validators:
  119:
    hotkey: "5CyLb127fBjL75TiW3ngsEpNszDSgo4tD3kR2pgMDXBsn119"
    name: "Akihabara Validator"

# Per-subnet custom settings (optional)
subnet_settings:
  119:  # Aggressive
    tolerance: 0.15
    max_iterations: 5
```

---

## 🎯 Quick Edit Guide

### Add a Validator

```yaml
validators:
  120:  # Your subnet
    hotkey: "YOUR_VALIDATOR_HOTKEY"
    name: "My Validator"
```

### Change Wallet

```yaml
wallet:
  name: "YourWalletName"
  hotkey: "YourHotkey"
```

### Customize Subnet Settings

```yaml
subnet_settings:
  120:
    tolerance: 0.20  # More aggressive
    max_iterations: 3
```

---

## 🔧 Command-Line Tools

### List Validators

```bash
python3 ../stake_config_manager.py --config stake_config.yaml --list
```

### Show Subnet Config

```bash
python3 ../stake_config_manager.py --config stake_config.yaml --netuid 119
```

### Add Validator

```bash
python3 ../stake_config_manager.py \
    --config stake_config.yaml \
    --add-validator 120 "HOTKEY" "Name" \
    --save my_config.yaml
```

---

## 📚 Documentation

See [../docs/CONFIG_README.md](../docs/CONFIG_README.md) for complete configuration guide.

---

## 💡 Tips

1. **Backup**: Keep a backup of your config
2. **Version Control**: Track changes in git
3. **Test First**: Use dry-run mode to test
4. **Per-Subnet**: Customize settings per subnet
5. **Comments**: Add comments to remember why

---

**Edit these files to customize your validator configuration!**
