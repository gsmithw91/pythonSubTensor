# Password Flow - How It Works Now

## 🔐 Password Prompt Timing

The password is now prompted **ONCE at the very beginning**, before any iterations start.

---

## 📋 Execution Flow

### 1. Script Starts
```bash
python3 unstake_from_validator.py \
    --netuid 118 \
    --wallet STSCryptoVid \
    --total-amount-tao 2.10 \
    --tolerance 0.20 \
    --adaptive-tolerance \
    --partial
```

### 2. Password Prompt (FIRST THING)
```
================================================================================
🔐 Wallet Password Required
================================================================================

Your password will be hidden as you type.

Enter wallet password: _
```

**Type your password and press Enter**

```
✅ Password received
```

### 3. Configuration Display
```
================================================================================
ADAPTIVE UNSTAKE CONFIGURATION
================================================================================
Target TAO to Unstake: 2.100000 τ
Tolerance Range: 0.01 (1.0%) → 0.2 (20.0%)
...
```

### 4. Iterations Begin
```
================================================================================
ITERATION 1/10
================================================================================
   Total TAO Unstaked: 0.000000 τ
   Remaining: 2.100000 τ
   ...
```

**No more password prompts!** The password is stored for all iterations.

---

## ✅ Key Changes

### Before (Problem)
- Password prompted **inside each iteration**
- Script would hang waiting for password
- Confusing user experience

### After (Fixed)
- Password prompted **once at the start**
- Clear, immediate prompt
- All iterations use the same password
- No hanging or confusion

---

## 🎯 Code Flow

```python
def adaptive_unstake_loop(args):
    # 1. PROMPT FOR PASSWORD FIRST (if not in environment)
    if not os.getenv('BTCLI_PASSWORD') and not args.dry_run:
        password = getpass.getpass("Enter wallet password: ")
        os.environ['BTCLI_PASSWORD'] = password
    
    # 2. Show configuration
    print("ADAPTIVE UNSTAKE CONFIGURATION")
    ...
    
    # 3. Run iterations (password already set)
    for iteration in range(1, max_iterations + 1):
        execute_unstake_command(...)  # Uses password from environment
```

---

## 💡 Usage Examples

### Example 1: Normal Use (Password Prompt)
```bash
python3 unstake_from_validator.py \
    --netuid 118 \
    --wallet STSCryptoVid \
    --total-amount-tao 2.10 \
    --tolerance 0.20 \
    --adaptive-tolerance \
    --partial
```

**Flow**:
1. Prompts for password immediately
2. Shows configuration
3. Runs all iterations
4. No more password prompts

### Example 2: With Environment Variable (No Prompt)
```bash
export BTCLI_PASSWORD='your_password'

python3 unstake_from_validator.py \
    --netuid 118 \
    --wallet STSCryptoVid \
    --total-amount-tao 2.10 \
    --tolerance 0.20 \
    --adaptive-tolerance \
    --partial
```

**Flow**:
1. Skips password prompt (already set)
2. Shows configuration
3. Runs all iterations

### Example 3: Dry Run (No Password Needed)
```bash
python3 unstake_from_validator.py \
    --netuid 118 \
    --wallet STSCryptoVid \
    --total-amount-tao 2.10 \
    --dry-run
```

**Flow**:
1. Skips password prompt (dry run)
2. Shows configuration
3. Shows what commands would run
4. No actual execution

---

## 🔒 Security

- ✅ Password hidden during input (uses `getpass`)
- ✅ Password stored in environment only for script duration
- ✅ Password cleared when script exits
- ✅ No password in command history
- ✅ No password visible on screen

---

## 🆘 Troubleshooting

### "Script still hangs"
**Cause**: Old version of script or password prompt not showing

**Fix**: Make sure you're using the updated script:
```bash
cd tests/scripts_v2
git pull  # or refresh files
python3 unstake_from_validator.py ...
```

### "Password prompt doesn't appear"
**Cause**: BTCLI_PASSWORD already set in environment

**Check**:
```bash
env | grep BTCLI_PASSWORD
```

**Clear it**:
```bash
unset BTCLI_PASSWORD
python3 unstake_from_validator.py ...
```

### "Want to skip password prompt"
**Solution**: Set environment variable
```bash
export BTCLI_PASSWORD='your_password'
python3 unstake_from_validator.py ...
```

---

## 📊 Timeline

```
┌─────────────────────────────────────────────────────────┐
│ Script Starts                                           │
└─────────────────────────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────┐
│ 🔐 Password Prompt (IMMEDIATE)                          │
│ Enter wallet password: ****                             │
│ ✅ Password received                                    │
└─────────────────────────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────┐
│ Configuration Display                                   │
│ - Target amount                                         │
│ - Tolerance range                                       │
│ - Strategy                                              │
└─────────────────────────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────┐
│ Iteration 1                                             │
│ - Get stake info                                        │
│ - Execute unstake (uses stored password)               │
│ - Check results                                         │
└─────────────────────────────────────────────────────────┘
                        │
                        ▼
┌─────────────────────────────────────────────────────────┐
│ Iteration 2                                             │
│ - Get stake info                                        │
│ - Execute unstake (uses stored password)               │
│ - Check results                                         │
└─────────────────────────────────────────────────────────┘
                        │
                        ▼
                      ...
                        │
                        ▼
┌─────────────────────────────────────────────────────────┐
│ Complete                                                │
│ - Summary                                               │
│ - Results                                               │
└─────────────────────────────────────────────────────────┘
```

---

## ✅ Summary

- **Password prompted ONCE** at the very beginning
- **No hanging** - clear, immediate prompt
- **All iterations** use the same password
- **Secure** - password hidden during input
- **Flexible** - works with or without environment variable

**The password flow is now smooth and predictable!** 🎉
