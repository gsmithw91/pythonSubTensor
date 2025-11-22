# Timing Control - Iteration Delay

## 🕐 Overview

Both staking and unstaking scripts support configurable delays between iterations using the `--iteration-delay` parameter.

---

## 📋 Parameter

### --iteration-delay

**Type**: Float (seconds)  
**Default**: 2.0 seconds  
**Range**: 0.0 to any positive number

**Purpose**: Controls how long to wait between staking/unstaking iterations

---

## 🚀 Usage

### Staking with Custom Delay

```bash
# Wait 5 seconds between iterations
python3 stake_to_validator.py \
    --netuid 119 \
    --wallet STSCryptoVid \
    --include-hotkeys VALIDATOR_HOTKEY \
    --total-amount 0.30 \
    --tolerance 0.10 \
    --adaptive-tolerance \
    --iteration-delay 5.0
```

### Unstaking with Custom Delay

```bash
# Wait 3 seconds between iterations
python3 unstake_from_validator.py \
    --netuid 118 \
    --wallet STSCryptoVid \
    --include-hotkeys VALIDATOR_HOTKEY \
    --total-amount-tao 2.10 \
    --tolerance 0.20 \
    --adaptive-tolerance \
    --partial \
    --iteration-delay 3.0
```

---

## ⏱️ Delay Recommendations

### Fast (0.5 - 1.0 seconds)
**Use when**:
- Testing in development
- Small amounts
- Time-sensitive operations

**Example**:
```bash
--iteration-delay 0.5
```

### Normal (2.0 - 3.0 seconds) ⭐ **Recommended**
**Use when**:
- Production operations
- Standard staking/unstaking
- Balanced approach

**Example**:
```bash
--iteration-delay 2.0  # Default
```

### Slow (5.0 - 10.0 seconds)
**Use when**:
- Large amounts
- Want to monitor each iteration
- Being extra cautious
- Network congestion

**Example**:
```bash
--iteration-delay 5.0
```

### Very Slow (10.0+ seconds)
**Use when**:
- Very large amounts
- Maximum caution
- Detailed manual monitoring

**Example**:
```bash
--iteration-delay 15.0
```

---

## 💡 Examples

### Quick Test (0.5s delay)
```bash
python3 stake_to_validator.py \
    --netuid 119 \
    --wallet STSCryptoVid \
    --total-amount 0.10 \
    --tolerance 0.10 \
    --iteration-delay 0.5
```

### Standard Production (2.0s delay - default)
```bash
python3 stake_to_validator.py \
    --netuid 119 \
    --wallet STSCryptoVid \
    --total-amount 0.30 \
    --tolerance 0.10 \
    --iteration-delay 2.0
```

### Large Amount (5.0s delay)
```bash
python3 unstake_from_validator.py \
    --netuid 118 \
    --wallet STSCryptoVid \
    --total-amount-tao 10.0 \
    --tolerance 0.20 \
    --partial \
    --iteration-delay 5.0
```

### Maximum Caution (10.0s delay)
```bash
python3 unstake_from_validator.py \
    --netuid 118 \
    --wallet STSCryptoVid \
    --total-amount-tao 50.0 \
    --tolerance 0.20 \
    --partial \
    --iteration-delay 10.0
```

---

## 📊 Output

The delay is shown in the output:

```
⏳ Waiting 2.0s before next iteration...
```

And in the configuration:

```
================================================================================
ADAPTIVE UNSTAKE CONFIGURATION
================================================================================
...
Iteration Delay: 2.0s
================================================================================
```

---

## 🎯 Why Use Different Delays?

### Faster Delays (< 2.0s)
**Pros**:
- ✅ Faster completion
- ✅ Good for testing
- ✅ Efficient for small amounts

**Cons**:
- ⚠️ Less time to monitor
- ⚠️ May stress the network
- ⚠️ Less time to react if issues

### Slower Delays (> 2.0s)
**Pros**:
- ✅ More time to monitor
- ✅ Easier to track progress
- ✅ Safer for large amounts
- ✅ Less network stress

**Cons**:
- ⚠️ Takes longer to complete
- ⚠️ May be unnecessary for small amounts

---

## 🔧 Configuration File

You can also set default delays in your configuration:

```yaml
# config/stake_config.yaml

defaults:
  iteration_delay: 3.0  # 3 seconds between iterations

subnet_settings:
  119:  # Fast subnet
    iteration_delay: 1.0
  118:  # Slow subnet
    iteration_delay: 5.0
```

---

## 📝 Complete Examples

### Stake 0.30 TAO with 3s delay
```bash
python3 stake_to_validator.py \
    --netuid 119 \
    --wallet STSCryptoVid \
    --include-hotkeys 5CyLb127fBjL75TiW3ngsEpNszDSgo4tD3kR2pgMDXBsn119 \
    --total-amount 0.30 \
    --tolerance 0.10 \
    --adaptive-tolerance \
    --auto-adjust \
    --iteration-delay 3.0
```

**Output**:
```
Iteration 1 completed
Total staked: 0.022079 τ / 0.300000 τ (7.4%)

⏳ Waiting 3.0s before next iteration...

Iteration 2 starting...
```

### Unstake 2.10 TAO with 5s delay
```bash
python3 unstake_from_validator.py \
    --netuid 118 \
    --wallet STSCryptoVid \
    --include-hotkeys 5CPDFYALZ9wbjQ2yUZqtNKzLmzCWiqLtrq2eRpB1fVEsn118 \
    --total-amount-tao 2.10 \
    --tolerance 0.20 \
    --adaptive-tolerance \
    --partial \
    --iteration-delay 5.0
```

**Output**:
```
Iteration 1 completed
Total unstaked: 0.207600 τ / 2.100000 τ (9.9%)

⏳ Waiting 5.0s before next iteration...

Iteration 2 starting...
```

---

## ⚡ No Delay (0.0 seconds)

You can set delay to 0 for immediate iterations:

```bash
--iteration-delay 0.0
```

**Use with caution**: Only for testing or when you need maximum speed.

---

## 🎯 Best Practices

1. **Use default (2.0s)** for most operations
2. **Increase delay** for large amounts (5.0s+)
3. **Decrease delay** only for testing (0.5-1.0s)
4. **Monitor output** to ensure iterations are completing
5. **Adjust based on network** conditions

---

## 📊 Timing Comparison

| Delay | 10 Iterations | Use Case |
|-------|--------------|----------|
| 0.5s  | ~5 seconds   | Testing |
| 1.0s  | ~10 seconds  | Development |
| 2.0s  | ~20 seconds  | Production (default) |
| 3.0s  | ~30 seconds  | Cautious |
| 5.0s  | ~50 seconds  | Large amounts |
| 10.0s | ~100 seconds | Maximum caution |

*Note: Times are approximate and don't include transaction execution time*

---

**The `--iteration-delay` parameter gives you full control over timing between iterations!**
