# Unstaking Script

Automated unstaking from validators with adaptive tolerance and alpha conversion.

## 🔑 Key Differences from Staking

1. **Alpha vs TAO**: Unstaking uses **alpha (Ⲃ)** amounts, not TAO
2. **Rate Conversion**: Script automatically converts your desired TAO → alpha
3. **Adaptive Scaling**: Starts with small amounts and low tolerance, scales up automatically
4. **Current Stake Check**: Verifies available stake before each iteration

## 🚀 Quick Start

```bash
# Setup (one time)
export BTCLI_PASSWORD='your_password'
source .venv/bin/activate

# Unstake 0.30 TAO with adaptive tolerance
python3 unstake_from_validator.py \
    --netuid 119 \
    --wallet STSCryptoVid \
    --include-hotkeys YOUR_VALIDATOR_HOTKEY \
    --total-amount-tao 0.30 \
    --tolerance 0.10 \
    --adaptive-tolerance
```

## 📋 Parameters

### Required
- `--netuid` - Subnet ID
- `--wallet` - Wallet name
- `--total-amount-tao` - Target TAO amount to unstake (enables adaptive mode)

### Validator Selection
- `--include-hotkeys` - Validator hotkey to unstake from (optional)
- `--wallet-hotkey` - Your wallet hotkey (default: TestHotKey if no validator specified)

### Tolerance Settings
- `--tolerance` - Maximum tolerance (default: 0.10 = 10%)
- `--min-tolerance` - Starting tolerance (default: 0.01 = 1%)
- `--tolerance-step` - Increase per adjustment (default: 0.02 = 2%)
- `--adaptive-tolerance` - Enable adaptive mode (recommended)

### Amount Scaling
- `--min-alpha-amount` - Starting alpha per iteration (default: 10.0 Ⲃ)
- `--max-alpha-amount` - Maximum alpha per iteration (default: 1000.0 Ⲃ)

### Loop Settings
- `--max-iterations` - Maximum attempts (default: 10)
- `--iteration-delay` - Delay between iterations (default: 2.0s)

### Optional
- `--dry-run` - Preview without executing
- `--verbose` - Detailed logging
- `--partial` - Enable partial unstaking

## 🎯 How It Works

### Adaptive Algorithm

1. **Get Current Stake**: Checks your current alpha stake and exchange rate
2. **Convert TAO → Alpha**: Calculates alpha needed for your target TAO
3. **Start Small**: Begins with minimum alpha amount and low tolerance
4. **Execute & Measure**: Unstakes and measures actual amount from balance change
5. **Adapt Based on Results**:
   - **≥95% fill**: Excellent! Scale up amount, reduce tolerance
   - **≥50% fill**: Good! Gradually increase amount
   - **<50% fill**: Poor fill, increase tolerance
   - **Failure**: Increase tolerance significantly
6. **Repeat**: Continues until target reached or max iterations

### Example Flow

```
Iteration 1: 10 Ⲃ at 1% tolerance → 95% filled ✅
  → Scale up to 15 Ⲃ, reduce tolerance to 0.5%

Iteration 2: 15 Ⲃ at 0.5% tolerance → 30% filled ⚠️
  → Increase tolerance to 1.5%

Iteration 3: 15 Ⲃ at 1.5% tolerance → 98% filled ✅
  → Scale up to 22 Ⲃ, reduce tolerance to 1.0%

...continues until target reached
```

## 📊 Example Output

```
================================================================================
ADAPTIVE UNSTAKE CONFIGURATION
================================================================================
Target TAO to Unstake: 0.300000 τ
Tolerance Range: 0.01 (1.0%) → 0.1 (10.0%)
Tolerance Step: 0.02 (2.0%)
Alpha Amount Range: 10.00 Ⲃ → 1000.00 Ⲃ
Max Iterations: 10
Iteration Delay: 2.0s
================================================================================

================================================================================
ITERATION 1/10
================================================================================
   Total TAO Unstaked: 0.000000 τ
   Remaining: 0.300000 τ
   Current Tolerance: 0.01 (1.0%)
   Current Alpha Amount: 10.00 Ⲃ
================================================================================

📊 Getting current stake information...
   Available: 2741.5000 Ⲃ (≈63.5678 τ)
   Rate: 43.12 Ⲃ/τ

   This iteration: 10.00 Ⲃ (≈0.231900 τ)

================================================================================
TRANSACTION SUMMARY
================================================================================
✅ Status: SUCCESS - Stake removed successfully
📡 Subnet: 119
🔑 Validator: 5CyLb127fBjL75...DXBsn119
================================================================================

   📊 Wallet balance: 0.542555 τ → 0.564321 τ
   📊 Actual unstaked: 0.021766 τ
   Fill ratio: 93.9%
   ✅ Excellent fill - scaling up
   🔻 Reducing tolerance: 0.01 (1.0%) → 0.005 (0.5%)

✅ Iteration 1 completed
   Total unstaked: 0.021766 τ / 0.300000 τ (7.3%)

⏳ Waiting 2.0s before next iteration...
```

## 🎓 Usage Examples

### Basic Unstaking
```bash
# Unstake from a validator
python3 unstake_from_validator.py \
    --netuid 119 \
    --wallet STSCryptoVid \
    --include-hotkeys YOUR_VALIDATOR_HOTKEY \
    --total-amount-tao 0.30 \
    --tolerance 0.10 \
    --adaptive-tolerance

# Unstake from your own hotkey (no validator specified)
python3 unstake_from_validator.py \
    --netuid 119 \
    --wallet STSCryptoVid \
    --total-amount-tao 0.30 \
    --tolerance 0.10 \
    --adaptive-tolerance
```

### Conservative (Slower, Better Rates)
```bash
# Start with very small amounts and tight tolerance
python3 unstake_from_validator.py \
    --netuid 119 \
    --wallet STSCryptoVid \
    --include-hotkeys YOUR_HOTKEY \
    --total-amount-tao 0.50 \
    --min-alpha-amount 5.0 \
    --max-alpha-amount 500.0 \
    --min-tolerance 0.005 \
    --tolerance 0.05 \
    --adaptive-tolerance
```

### Aggressive (Faster, May Accept Worse Rates)
```bash
# Start with larger amounts and higher tolerance
python3 unstake_from_validator.py \
    --netuid 119 \
    --wallet STSCryptoVid \
    --include-hotkeys YOUR_HOTKEY \
    --total-amount-tao 1.0 \
    --min-alpha-amount 50.0 \
    --max-alpha-amount 2000.0 \
    --min-tolerance 0.02 \
    --tolerance 0.15 \
    --adaptive-tolerance
```

### Dry Run (Preview)
```bash
# See what would happen without executing
python3 unstake_from_validator.py \
    --netuid 119 \
    --wallet STSCryptoVid \
    --include-hotkeys YOUR_HOTKEY \
    --total-amount-tao 0.10 \
    --dry-run
```

## 💡 Pro Tips

1. **Always start with adaptive mode**: `--adaptive-tolerance` is highly recommended
2. **Preview first**: Use `--dry-run` to test your settings
3. **Start conservative**: Begin with small `--min-alpha-amount` values
4. **Monitor the first few iterations**: Watch fill ratios to see if settings are good
5. **Adjust max-alpha-amount**: Set based on your total target (e.g., 10-20% of target)
6. **Be patient**: Adaptive mode may take several iterations but optimizes rates
7. **Check current stake first**: Run `btcli stake list` to see available alpha

## 🆘 Troubleshooting

| Problem | Solution |
|---------|----------|
| "No stake found" | Verify netuid and validator hotkey are correct |
| Very low fill ratios | Increase `--min-tolerance` or `--tolerance` |
| Taking too many iterations | Increase `--min-alpha-amount` and `--max-alpha-amount` |
| "Invalid rate" error | Current stake info unavailable, check btcli connection |
| Command hangs | Set `BTCLI_PASSWORD` environment variable |

## 🔄 Comparison with Staking

| Feature | Staking | Unstaking |
|---------|---------|-----------|
| **Amount Unit** | TAO (τ) | Alpha (Ⲃ) |
| **Conversion** | Not needed | TAO → Alpha |
| **Rate Check** | Optional | Required |
| **Starting Strategy** | Low tolerance | Small amount + low tolerance |
| **Scaling** | Tolerance only | Amount + tolerance |
| **Balance Change** | Decreases | Increases |

## 📝 Understanding Alpha

- **Alpha (Ⲃ)** is the subnet-specific stake token
- **Exchange Rate**: How many Ⲃ per τ (e.g., 43.12 Ⲃ/τ)
- **Conversion**: `alpha = tao × rate`
- **Example**: 0.30 τ at 43.12 Ⲃ/τ = 12.936 Ⲃ

The script handles all conversions automatically!

## ⚠️ Important Notes

1. **Unstaking uses alpha amounts** - the script converts your TAO target automatically
2. **Rate fluctuates** - the exchange rate changes, affecting conversions
3. **Partial unstaking** - like staking, tolerance may result in partial fills
4. **Balance increases** - unlike staking, your wallet balance goes UP
5. **Adaptive is recommended** - manual alpha amounts are complex

---

**Ready to unstake?** Start with a small test amount and `--dry-run` first!
