# Stake Configuration System

Manage validators across different subnets with YAML configuration files.

## 🎯 Overview

The configuration system allows you to:
- Define validators per subnet
- Set custom settings for each subnet
- Default to self-staking when no validator is configured
- Override validators programmatically
- Save and load configurations

## 📁 Files

- `stake_config.yaml` - Main configuration file (template provided)
- `stake_config_manager.py` - Configuration manager class
- `dynamic_stake_manager.py` - Updated to use configurations
- `example_with_config.py` - Working examples

## 🚀 Quick Start

### 1. Edit Configuration File

Edit `stake_config.yaml`:

```yaml
wallet:
  name: "STSCryptoVid"
  hotkey: "TestHotKey"

defaults:
  stake_to_self: true  # Self-stake when no validator configured
  tolerance: 0.10
  adaptive: true

validators:
  119:  # Akihabara
    hotkey: "5CyLb127fBjL75TiW3ngsEpNszDSgo4tD3kR2pgMDXBsn119"
    name: "Akihabara Validator"
  
  118:  # HODL ETF
    hotkey: "5CPDFYALZ9wbjQ2yUZqtNKzLmzCWiqLtrq2eRpB1fVEsn118"
    name: "HODL ETF Validator"

subnet_settings:
  119:  # Aggressive settings for Akihabara
    tolerance: 0.15
    min_tolerance: 0.02
    max_iterations: 5
```

### 2. Use with DynamicStakeManager

```python
from dynamic_stake_manager import DynamicStakeManager

# Load from config file
manager = DynamicStakeManager(
    config_file="stake_config.yaml"
)

# Stake to netuid 119 - uses configured validator automatically
result = manager.stake(
    netuid=119,
    target_tao=0.30,
    adaptive=True
)

# Stake to netuid 120 - no validator configured, self-stakes
result = manager.stake(
    netuid=120,
    target_tao=0.20,
    adaptive=True
)
```

## 📋 Configuration File Format

### Wallet Section

```yaml
wallet:
  name: "STSCryptoVid"  # Your wallet name
  hotkey: "TestHotKey"   # Default hotkey for self-staking
```

### Defaults Section

```yaml
defaults:
  stake_to_self: true     # If true, stakes to own hotkey when no validator
  tolerance: 0.10         # Maximum tolerance (10%)
  min_tolerance: 0.01     # Starting tolerance (1%)
  tolerance_step: 0.02    # Adjustment step (2%)
  max_iterations: 10      # Max loop attempts
  iteration_delay: 2.0    # Delay between iterations (seconds)
  reserve_amount: 0.01    # Min TAO to keep in wallet
  partial: true           # Enable partial staking
  adaptive: true          # Enable adaptive tolerance
```

### Validators Section

```yaml
validators:
  119:  # Subnet ID
    hotkey: "5CyLb127fBjL75TiW3ngsEpNszDSgo4tD3kR2pgMDXBsn119"
    name: "Akihabara Validator"  # Optional name
    weight: 1.0  # Optional weight (for future multi-validator support)
```

### Subnet Settings Section (Optional)

Override default settings for specific subnets:

```yaml
subnet_settings:
  119:  # Aggressive settings
    tolerance: 0.15
    min_tolerance: 0.02
    max_iterations: 5
  
  115:  # Conservative settings
    tolerance: 0.05
    min_tolerance: 0.005
    max_iterations: 15
```

## 🎓 Usage Examples

### Example 1: Load from YAML

```python
manager = DynamicStakeManager(
    config_file="stake_config.yaml",
    dry_run=True
)

# Uses configured validator for netuid 119
result = manager.stake(netuid=119, target_tao=0.30, adaptive=True)
```

### Example 2: Programmatic Configuration

```python
from stake_config_manager import StakeConfigManager

# Create config
config = StakeConfigManager(stake_to_self=True)

# Add validators
config.add_validator(
    netuid=119,
    hotkey="5CyLb127fBjL75TiW3ngsEpNszDSgo4tD3kR2pgMDXBsn119",
    name="Akihabara"
)

# Use with manager
manager = DynamicStakeManager(config_manager=config)
```

### Example 3: Override Validator

```python
manager = DynamicStakeManager(config_file="stake_config.yaml")

# Use configured validator
result1 = manager.stake(netuid=119, target_tao=0.30)

# Override with different validator
result2 = manager.stake(
    netuid=119,
    target_tao=0.30,
    validator_hotkey="DIFFERENT_VALIDATOR"
)
```

### Example 4: Check Configuration

```python
from stake_config_manager import StakeConfigManager

config = StakeConfigManager.from_yaml("stake_config.yaml")

# List all validators
for netuid, validator in config.list_validators().items():
    print(f"Netuid {netuid}: {validator}")

# Get validator for specific subnet
validator = config.get_validator(netuid=119)
print(f"Validator for 119: {validator}")

# Get settings for specific subnet
settings = config.get_subnet_settings(netuid=119)
print(f"Tolerance: {settings.tolerance}")
```

### Example 5: Save Configuration

```python
from stake_config_manager import StakeConfigManager

config = StakeConfigManager()

# Add validators
config.add_validator(119, "HOTKEY_119", "Akihabara")
config.add_validator(118, "HOTKEY_118", "HODL ETF")

# Save to file
config.save_to_yaml("my_config.yaml")
```

## 🔧 Command Line Tools

### List Validators

```bash
python3 stake_config_manager.py --config stake_config.yaml --list
```

### Show Subnet Configuration

```bash
python3 stake_config_manager.py --config stake_config.yaml --netuid 119
```

### Add Validator

```bash
python3 stake_config_manager.py \
    --config stake_config.yaml \
    --add-validator 120 "HOTKEY" "My Validator" \
    --save my_config.yaml
```

## 🎯 Behavior

### Validator Selection Priority

1. **Explicit parameter**: If `validator_hotkey` is passed to `stake()` or `unstake()`
2. **Configuration file**: If validator is configured for the subnet
3. **Self-staking**: If `stake_to_self: true` in config (uses wallet hotkey)
4. **None**: If no validator and `stake_to_self: false`

### Settings Priority

1. **Explicit parameter**: If `tolerance` is passed to `stake()` or `unstake()`
2. **Subnet settings**: If custom settings defined for the subnet
3. **Default settings**: From `defaults` section in config
4. **Hardcoded defaults**: If no config file

## 💡 Best Practices

1. **Keep config in version control** - Track your validator configurations
2. **Use descriptive names** - Name your validators for easy identification
3. **Per-subnet settings** - Customize tolerance for different subnet behaviors
4. **Test with dry-run** - Always test configuration changes with `dry_run=True`
5. **Backup configs** - Keep backups of working configurations

## 🔐 Security

- **Don't commit passwords** - Never put `BTCLI_PASSWORD` in config files
- **Use environment variables** - Set `BTCLI_PASSWORD` as environment variable
- **Protect config files** - Keep validator configurations secure
- **Review changes** - Always review config changes before executing

## 📊 Example Configurations

### Conservative Portfolio

```yaml
defaults:
  tolerance: 0.05
  min_tolerance: 0.005
  max_iterations: 15
  adaptive: true

validators:
  119: {hotkey: "VALIDATOR_A", name: "Safe Validator"}
  118: {hotkey: "VALIDATOR_B", name: "Stable Validator"}
```

### Aggressive Trading

```yaml
defaults:
  tolerance: 0.20
  min_tolerance: 0.05
  max_iterations: 3
  iteration_delay: 0.5
  adaptive: true

validators:
  119: {hotkey: "VALIDATOR_A", name: "High Yield"}
```

### Self-Staking Only

```yaml
defaults:
  stake_to_self: true
  tolerance: 0.10

validators: {}  # No validators configured
```

## 🆘 Troubleshooting

| Issue | Solution |
|-------|----------|
| Config file not found | Check path, use absolute path if needed |
| Validator not used | Check netuid matches, verify hotkey in config |
| Wrong settings applied | Check subnet_settings section for overrides |
| Self-staking when shouldn't | Set `stake_to_self: false` in defaults |

## 📚 Integration

### With Orchestrator Agent

```python
# Load config once
config = StakeConfigManager.from_yaml("stake_config.yaml")

# Use in orchestrator workflow
def execute_strategy(strategy_data):
    manager = DynamicStakeManager(config_manager=config)
    
    for allocation in strategy_data['allocations']:
        result = manager.stake(
            netuid=allocation['netuid'],
            target_tao=allocation['amount'],
            adaptive=True
        )
```

### With Strategy Agent

```python
# Strategy agent generates allocations
allocations = strategy_agent.generate_strategy()

# Execute with configured validators
manager = DynamicStakeManager(config_file="stake_config.yaml")

for netuid, amount in allocations.items():
    result = manager.stake(netuid=netuid, target_tao=amount)
```

---

**See `example_with_config.py` for complete working examples!**
