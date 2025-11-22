# Dynamic Stake Manager

Unified class for automated staking and unstaking with adaptive tolerance, rebalancing, and portfolio management.

## 🎯 Overview

The `DynamicStakeManager` combines the functionality of both staking and unstaking scripts into a single, powerful class that can:

- **Stake** with adaptive tolerance
- **Unstake** with alpha conversion and adaptive scaling
- **Rebalance** between validators automatically
- **Manage** entire portfolios programmatically
- **Optimize** for best rates while ensuring targets are reached

## 🚀 Quick Start

### Basic Usage

```python
from dynamic_stake_manager import DynamicStakeManager

# Initialize manager
manager = DynamicStakeManager(
    wallet_name="STSCryptoVid",
    wallet_hotkey="TestHotKey",
    dry_run=False  # Set to True for preview
)

# Stake 0.30 TAO
result = manager.stake(
    netuid=119,
    target_tao=0.30,
    validator_hotkey="VALIDATOR_HOTKEY",
    adaptive=True
)

# Unstake 0.10 TAO
result = manager.unstake(
    netuid=119,
    target_tao=0.10,
    validator_hotkey="VALIDATOR_HOTKEY",
    adaptive=True
)

# Rebalance 0.50 TAO between validators
unstake_result, stake_result = manager.rebalance(
    netuid=119,
    from_validator="VALIDATOR_A",
    to_validator="VALIDATOR_B",
    amount_tao=0.50
)
```

### Command Line Usage

```bash
# Stake
python3 dynamic_stake_manager.py \
    --wallet STSCryptoVid \
    --netuid 119 \
    --operation stake \
    --amount 0.30 \
    --validator VALIDATOR_HOTKEY \
    --dry-run

# Unstake
python3 dynamic_stake_manager.py \
    --wallet STSCryptoVid \
    --netuid 119 \
    --operation unstake \
    --amount 0.10 \
    --validator VALIDATOR_HOTKEY

# Rebalance
python3 dynamic_stake_manager.py \
    --wallet STSCryptoVid \
    --netuid 119 \
    --operation rebalance \
    --amount 0.50 \
    --from-validator VALIDATOR_A \
    --to-validator VALIDATOR_B
```

## 📋 Class Reference

### DynamicStakeManager

Main class for managing stake operations.

#### Constructor

```python
DynamicStakeManager(
    wallet_name: str,
    wallet_hotkey: str = "TestHotKey",
    stake_config: Optional[StakeConfig] = None,
    unstake_config: Optional[UnstakeConfig] = None,
    dry_run: bool = False,
    verbose: bool = False
)
```

**Parameters:**
- `wallet_name` - Wallet name (coldkey)
- `wallet_hotkey` - Default wallet hotkey for self-staking
- `stake_config` - Custom staking configuration
- `unstake_config` - Custom unstaking configuration
- `dry_run` - Preview mode (no actual transactions)
- `verbose` - Enable detailed logging

#### Methods

##### stake()

```python
stake(
    netuid: int,
    target_tao: float,
    validator_hotkey: Optional[str] = None,
    adaptive: bool = True,
    tolerance: Optional[float] = None
) -> OperationResult
```

Stake TAO with adaptive tolerance.

**Parameters:**
- `netuid` - Subnet ID
- `target_tao` - Target amount to stake in TAO
- `validator_hotkey` - Validator hotkey (None = self-stake)
- `adaptive` - Enable adaptive tolerance
- `tolerance` - Fixed tolerance (overrides adaptive)

**Returns:** `OperationResult` with execution details

##### unstake()

```python
unstake(
    netuid: int,
    target_tao: float,
    validator_hotkey: Optional[str] = None,
    adaptive: bool = True,
    tolerance: Optional[float] = None
) -> OperationResult
```

Unstake TAO with adaptive tolerance and alpha conversion.

**Parameters:**
- `netuid` - Subnet ID
- `target_tao` - Target amount to unstake in TAO
- `validator_hotkey` - Validator hotkey (None = self-unstake)
- `adaptive` - Enable adaptive tolerance and scaling
- `tolerance` - Fixed tolerance (overrides adaptive)

**Returns:** `OperationResult` with execution details

##### rebalance()

```python
rebalance(
    netuid: int,
    from_validator: str,
    to_validator: str,
    amount_tao: float,
    adaptive: bool = True
) -> Tuple[OperationResult, OperationResult]
```

Rebalance stake between two validators.

**Parameters:**
- `netuid` - Subnet ID
- `from_validator` - Source validator hotkey
- `to_validator` - Destination validator hotkey
- `amount_tao` - Amount to move in TAO
- `adaptive` - Enable adaptive tolerance

**Returns:** Tuple of (unstake_result, stake_result)

### Configuration Classes

#### StakeConfig

```python
@dataclass
class StakeConfig:
    min_tolerance: float = 0.01      # Starting tolerance (1%)
    max_tolerance: float = 0.10      # Maximum tolerance (10%)
    tolerance_step: float = 0.02     # Adjustment step (2%)
    max_iterations: int = 10         # Max loop attempts
    iteration_delay: float = 2.0     # Delay between iterations (seconds)
    reserve_amount: float = 0.01     # Min TAO to keep in wallet
    auto_adjust: bool = True         # Auto-adjust for balance
    partial: bool = True             # Enable partial staking
```

#### UnstakeConfig

```python
@dataclass
class UnstakeConfig:
    min_tolerance: float = 0.01      # Starting tolerance (1%)
    max_tolerance: float = 0.10      # Maximum tolerance (10%)
    tolerance_step: float = 0.02     # Adjustment step (2%)
    min_alpha_amount: float = 10.0   # Starting alpha per iteration
    max_alpha_amount: float = 1000.0 # Maximum alpha per iteration
    max_iterations: int = 10         # Max loop attempts
    iteration_delay: float = 2.0     # Delay between iterations (seconds)
    partial: bool = True             # Enable partial unstaking
```

#### OperationResult

```python
@dataclass
class OperationResult:
    success: bool                    # Operation succeeded
    operation: str                   # "stake" or "unstake"
    netuid: int                      # Subnet ID
    target_amount: float             # Target TAO amount
    actual_amount: float             # Actual TAO amount
    iterations: int                  # Number of iterations
    final_tolerance: float           # Final tolerance used
    validator_hotkey: Optional[str]  # Validator hotkey
    error: Optional[str]             # Error message if failed
    execution_time: float            # Total execution time (seconds)
    details: Dict[str, Any]          # Additional details
```

## 🎓 Usage Examples

### Example 1: Basic Staking

```python
manager = DynamicStakeManager(
    wallet_name="STSCryptoVid",
    dry_run=True
)

result = manager.stake(
    netuid=119,
    target_tao=0.30,
    validator_hotkey="5CyLb127fBjL75TiW3ngsEpNszDSgo4tD3kR2pgMDXBsn119",
    adaptive=True
)

print(f"Staked: {result.actual_amount:.6f} τ in {result.iterations} iterations")
```

### Example 2: Aggressive Staking

```python
from dynamic_stake_manager import StakeConfig

aggressive_config = StakeConfig(
    min_tolerance=0.02,   # Start at 2%
    max_tolerance=0.15,   # Allow up to 15%
    tolerance_step=0.03,  # Larger steps
    max_iterations=5      # Fewer iterations
)

manager = DynamicStakeManager(
    wallet_name="STSCryptoVid",
    stake_config=aggressive_config
)

result = manager.stake(
    netuid=119,
    target_tao=1.0,
    validator_hotkey="VALIDATOR_HOTKEY",
    adaptive=True
)
```

### Example 3: Conservative Unstaking

```python
from dynamic_stake_manager import UnstakeConfig

conservative_config = UnstakeConfig(
    min_tolerance=0.005,   # Very tight (0.5%)
    max_tolerance=0.05,    # Lower max (5%)
    min_alpha_amount=5.0,  # Start very small
    max_iterations=15      # More iterations
)

manager = DynamicStakeManager(
    wallet_name="STSCryptoVid",
    unstake_config=conservative_config
)

result = manager.unstake(
    netuid=119,
    target_tao=0.50,
    validator_hotkey="VALIDATOR_HOTKEY",
    adaptive=True
)
```

### Example 4: Rebalancing

```python
manager = DynamicStakeManager(
    wallet_name="STSCryptoVid"
)

# Move 0.50 TAO from validator A to validator B
unstake_result, stake_result = manager.rebalance(
    netuid=119,
    from_validator="VALIDATOR_A_HOTKEY",
    to_validator="VALIDATOR_B_HOTKEY",
    amount_tao=0.50,
    adaptive=True
)

if unstake_result.success and stake_result.success:
    print(f"✅ Rebalanced {stake_result.actual_amount:.6f} τ")
else:
    print(f"❌ Rebalance failed")
```

### Example 5: Portfolio Management

```python
manager = DynamicStakeManager(
    wallet_name="STSCryptoVid",
    verbose=False  # Less verbose for multiple operations
)

# Target allocation
validators = {
    "VALIDATOR_A": 0.40,  # 40%
    "VALIDATOR_B": 0.35,  # 35%
    "VALIDATOR_C": 0.25,  # 25%
}

total_portfolio = 2.0  # 2 TAO total

# Stake to each validator
for validator, percentage in validators.items():
    amount = total_portfolio * percentage
    result = manager.stake(
        netuid=119,
        target_tao=amount,
        validator_hotkey=validator,
        adaptive=True
    )
    print(f"{validator[:15]}...: {result.actual_amount:.6f} τ")
```

### Example 6: Self-Staking

```python
manager = DynamicStakeManager(
    wallet_name="STSCryptoVid",
    wallet_hotkey="TestHotKey"
)

# Stake to your own hotkey
result = manager.stake(
    netuid=119,
    target_tao=0.20,
    validator_hotkey=None,  # Will use wallet_hotkey
    adaptive=True
)
```

### Example 7: Error Handling

```python
manager = DynamicStakeManager(
    wallet_name="STSCryptoVid"
)

result = manager.stake(
    netuid=119,
    target_tao=0.30,
    validator_hotkey="VALIDATOR_HOTKEY",
    adaptive=True
)

if result.success:
    print(f"✅ Success: {result.actual_amount:.6f} τ staked")
    print(f"   Iterations: {result.iterations}")
    print(f"   Time: {result.execution_time:.2f}s")
    print(f"   Fill: {result.details.get('fill_percentage', 0):.1f}%")
else:
    print(f"❌ Failed: {result.error}")
    print(f"   Partial: {result.actual_amount:.6f} τ")
```

## 🔧 Advanced Features

### Custom Configurations

You can create custom configurations for different strategies:

```python
# Day trading config (fast, aggressive)
day_trading = StakeConfig(
    min_tolerance=0.03,
    max_tolerance=0.20,
    tolerance_step=0.05,
    max_iterations=3,
    iteration_delay=0.5
)

# Long-term config (slow, conservative)
long_term = StakeConfig(
    min_tolerance=0.001,
    max_tolerance=0.05,
    tolerance_step=0.01,
    max_iterations=20,
    iteration_delay=5.0
)
```

### Dry Run Mode

Always test with dry run first:

```python
# Preview mode
manager = DynamicStakeManager(
    wallet_name="STSCryptoVid",
    dry_run=True  # No actual transactions
)

result = manager.stake(netuid=119, target_tao=0.30, adaptive=True)
# Shows what would happen without executing
```

### Verbose Logging

Enable detailed logging for debugging:

```python
manager = DynamicStakeManager(
    wallet_name="STSCryptoVid",
    verbose=True  # Detailed logs
)
```

## 💡 Best Practices

1. **Always test with dry_run first**
   ```python
   manager = DynamicStakeManager(wallet_name="...", dry_run=True)
   ```

2. **Use adaptive mode for best results**
   ```python
   result = manager.stake(..., adaptive=True)
   ```

3. **Handle errors gracefully**
   ```python
   if not result.success:
       print(f"Error: {result.error}")
   ```

4. **Monitor execution**
   ```python
   print(f"Iterations: {result.iterations}")
   print(f"Time: {result.execution_time:.2f}s")
   ```

5. **Set appropriate reserves**
   ```python
   config = StakeConfig(reserve_amount=0.05)  # Keep 0.05 TAO
   ```

## 🆘 Troubleshooting

| Issue | Solution |
|-------|----------|
| "No stake information found" | Verify wallet name and netuid |
| "Insufficient balance" | Check free balance, adjust reserve_amount |
| Low fill ratios | Increase max_tolerance or use adaptive mode |
| Too many iterations | Increase max_iterations or adjust amounts |
| Command hangs | Set BTCLI_PASSWORD environment variable |

## 📊 Performance Tips

- **Staking**: Start with low tolerance (1%) for best rates
- **Unstaking**: Start with small alpha amounts (10-50 Ⲃ)
- **Rebalancing**: Use adaptive mode for both operations
- **Batch operations**: Disable verbose for multiple operations
- **Large amounts**: Increase max_iterations

## 🔐 Security

- Set `BTCLI_PASSWORD` environment variable for automation
- Use `dry_run=True` to preview before executing
- Keep `reserve_amount` > 0 to avoid draining wallet
- Monitor logs for unexpected behavior

## 📝 Integration Examples

### With Orchestrator Agent

```python
from dynamic_stake_manager import DynamicStakeManager

def execute_strategy(strategy_data):
    manager = DynamicStakeManager(
        wallet_name=strategy_data['wallet'],
        dry_run=False
    )
    
    for allocation in strategy_data['allocations']:
        result = manager.stake(
            netuid=allocation['netuid'],
            target_tao=allocation['amount'],
            validator_hotkey=allocation['validator'],
            adaptive=True
        )
        
        if not result.success:
            # Handle failure
            pass
```

### With Strategy Agent

```python
def rebalance_portfolio(current_allocation, target_allocation):
    manager = DynamicStakeManager(wallet_name="STSCryptoVid")
    
    for validator in target_allocation:
        current = current_allocation.get(validator, 0)
        target = target_allocation[validator]
        diff = target - current
        
        if diff > 0:
            # Need to stake more
            manager.stake(netuid=119, target_tao=diff, validator_hotkey=validator)
        elif diff < 0:
            # Need to unstake
            manager.unstake(netuid=119, target_tao=abs(diff), validator_hotkey=validator)
```

## 🎯 Use Cases

1. **Automated Rebalancing**: Maintain target portfolio allocation
2. **Strategy Execution**: Execute investment strategies programmatically
3. **Risk Management**: Dynamically adjust positions based on conditions
4. **Arbitrage**: Move stake between validators for better returns
5. **Testing**: Dry run mode for strategy testing
6. **Batch Operations**: Stake/unstake across multiple validators

---

**See `example_dynamic_manager.py` for complete working examples!**
