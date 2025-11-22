# Final Unstaking Strategy

## 🎯 The Winning Strategy

After testing, we found the optimal approach:

**Start LOW (0.5%) → Scale UP (until it fills) → Reduce amount (if maxed out)**

## 📊 How It Works

```
1. Try FULL amount at 0.5% tolerance (best rate)
   ↓
2. If no fill → Increase tolerance by 2%
   ↓
3. Keep increasing: 0.5% → 2.5% → 4.5% → 6.5% → ... → 20%
   ↓
4. If still no fill at 20% → Reduce amount by 50%
   ↓
5. Reset to 0.5% with smaller amount
   ↓
6. Repeat until target reached
```

## 💡 Why This Works

### Problem
- Even 20% tolerance wasn't filling
- Need to find the tolerance that actually works
- But want to start with best rate

### Solution
- Start at 0.5% (best possible rate)
- Increase until it fills
- Only reduce amount if tolerance maxed out

### Example

```
Target: 2.10 τ

Iteration 1: 100% at 0.5% → No fill
Iteration 2: 100% at 2.5% → No fill  
Iteration 3: 100% at 4.5% → No fill
Iteration 4: 100% at 6.5% → SUCCESS! (filled at 6.5%)
Iteration 5: Remaining at 0.5% → SUCCESS

TOTAL: 2.10 τ in 5 iterations
```

## 🔧 Configuration

```yaml
# Start very low for best rate
min_tolerance: 0.005  # 0.5%

# Max tolerance (will increase up to this)
tolerance: 0.20  # 20%

# Step size
tolerance_step: 0.02  # 2%
```

## 📈 Strategy Flow

```
┌─────────────────────────────────────┐
│ Start: 100% amount at 0.5% tolerance│
└─────────────────────────────────────┘
              │
              ▼
        ┌──────────┐
        │  Fill?   │
        └──────────┘
         │        │
      YES│        │NO
         │        │
         ▼        ▼
    ┌────────┐  ┌──────────────────┐
    │SUCCESS │  │ Tolerance < Max? │
    │        │  └──────────────────┘
    │Reset to│       │          │
    │0.5%    │   YES │          │ NO
    └────────┘       ▼          ▼
              ┌─────────────┐  ┌──────────────┐
              │ Increase    │  │ Reduce Amount│
              │ Tolerance   │  │ Reset to 0.5%│
              │ by 2%       │  └──────────────┘
              └─────────────┘
```

## ✅ Benefits

1. **Best Rate First**: Starts at 0.5% for optimal rate
2. **Finds Working Tolerance**: Increases until it fills
3. **Adaptive**: Reduces amount if needed
4. **Efficient**: Resets to best rate after success

## 📝 Usage

```bash
python3 unstake_from_validator.py \
    --netuid 118 \
    --wallet STSCryptoVid \
    --include-hotkeys VALIDATOR_HOTKEY \
    --total-amount-tao 2.10 \
    --tolerance 0.20 \
    --adaptive-tolerance \
    --partial
```

**Output**:
```
Strategy: Start with FULL amount at 0.5% tolerance (best rate)
          → Increase tolerance up to 20% if needed
          → Then reduce amount if still not filling

ITERATION 1/10
   Current Tolerance: 0.005 (0.5%)
   Attempting: 69.20 Ⲃ (≈2.100000 τ)
   ⚠️ No balance change detected

ITERATION 2/10
   Current Tolerance: 0.025 (2.5%)
   🔺 Increasing tolerance: 0.5% → 2.5%
   ...
```

## 🎯 Key Points

- **Starts at 0.5%**: Best possible rate
- **Increases gradually**: Finds the tolerance that works
- **Reduces amount**: Only if tolerance maxed out
- **Resets on success**: Back to 0.5% for next iteration

**This strategy finds the minimum tolerance needed for fills while starting with the best rate!**
