# Password Prompt - How It Works

## 🔐 Interactive Password Entry

The scripts now prompt for your password **directly in Python** using secure hidden input.

---

## 📋 How It Works

### When You Run the Script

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

### You'll See This Prompt

```
================================================================================
🔐 Wallet Password Required
================================================================================

Your password will be hidden as you type.
(Or set BTCLI_PASSWORD environment variable to skip this prompt)

Enter wallet password: _
```

### What Happens

1. **Type your password** - It won't show on screen (secure input)
2. **Press Enter** - Password is captured
3. **Script continues** - Unstaking begins immediately

```
✅ Password received

================================================================================
ADAPTIVE UNSTAKE CONFIGURATION
================================================================================
Target TAO to Unstake: 2.100000 τ
...
```

---

## 🎯 Two Ways to Provide Password

### Method 1: Interactive Prompt (Default)

Just run the script - it will ask for password:

```bash
python3 unstake_from_validator.py --netuid 118 --wallet STSCryptoVid ...
```

**Pros**:
- ✅ Secure (password not visible)
- ✅ No setup needed
- ✅ Password not stored anywhere

**Cons**:
- ❌ Must enter each time
- ❌ Can't automate

### Method 2: Environment Variable (For Automation)

Set password once, run multiple times:

```bash
export BTCLI_PASSWORD='your_password'

python3 unstake_from_validator.py --netuid 118 ...
python3 stake_to_validator.py --netuid 119 ...
# No password prompt!
```

**Pros**:
- ✅ No repeated prompts
- ✅ Good for automation
- ✅ Works with scripts

**Cons**:
- ❌ Password in shell history
- ❌ Visible in process list

---

## 🔒 Security Features

### Hidden Input
```
Enter wallet password: _
```
- Password characters **don't appear** on screen
- Uses Python's `getpass` module
- Same security as `sudo` password prompts

### Keyboard Interrupt
Press `Ctrl+C` to cancel:
```
Enter wallet password: ^C

❌ Operation cancelled by user
```

### Empty Password Check
```
Enter wallet password: [just press Enter]

❌ Error: Password cannot be empty
```

---

## 💡 Usage Examples

### Example 1: Unstake with Password Prompt

```bash
python3 unstake_from_validator.py \
    --netuid 118 \
    --wallet STSCryptoVid \
    --include-hotkeys 5CPDFYALZ9wbjQ2yUZqtNKzLmzCWiqLtrq2eRpB1fVEsn118 \
    --total-amount-tao 2.10 \
    --tolerance 0.20 \
    --adaptive-tolerance \
    --partial
```

**Output**:
```
🔐 Wallet Password Required
Enter wallet password: [type password - hidden]
✅ Password received

ADAPTIVE UNSTAKE CONFIGURATION
...
```

### Example 2: Multiple Operations (Use Environment Variable)

```bash
# Set password once
export BTCLI_PASSWORD='your_password'

# Run multiple operations without prompts
python3 unstake_from_validator.py --netuid 118 --wallet STSCryptoVid --total-amount-tao 1.0 ...
python3 unstake_from_validator.py --netuid 119 --wallet STSCryptoVid --total-amount-tao 0.5 ...
python3 stake_to_validator.py --netuid 115 --wallet STSCryptoVid --amount 0.3 ...

# Clear password when done
unset BTCLI_PASSWORD
```

### Example 3: Dry Run (No Password Needed)

```bash
python3 unstake_from_validator.py \
    --netuid 118 \
    --wallet STSCryptoVid \
    --total-amount-tao 2.10 \
    --dry-run
```

**Output**:
```
DRY RUN MODE - Command that would be executed:
btcli stake remove --netuid 118 --amount 71.82 ...
```

No password prompt in dry-run mode!

---

## 🆘 Troubleshooting

### "Script hangs at password prompt"
- **Cause**: Waiting for you to type password
- **Fix**: Type your password and press Enter

### "Password not working"
- **Cause**: Wrong password entered
- **Fix**: Script will fail, run again with correct password

### "Want to skip password prompt"
- **Cause**: Entering password each time is tedious
- **Fix**: Set environment variable:
  ```bash
  export BTCLI_PASSWORD='your_password'
  ```

### "Password visible in terminal"
- **Cause**: Using `echo` or wrong method
- **Fix**: Use the script's prompt - it hides input automatically

---

## 📊 Comparison

| Feature | Interactive Prompt | Environment Variable |
|---------|-------------------|---------------------|
| **Security** | ⭐⭐⭐⭐⭐ High | ⭐⭐⭐ Medium |
| **Convenience** | ⭐⭐⭐ Medium | ⭐⭐⭐⭐⭐ High |
| **Automation** | ❌ No | ✅ Yes |
| **Setup Required** | ❌ No | ✅ Yes |
| **Best For** | One-off operations | Batch operations |

---

## 🎯 Recommendations

### For Manual Use
Use **interactive prompt** (default):
```bash
python3 unstake_from_validator.py ...
# Enter password when prompted
```

### For Automation/Scripts
Use **environment variable**:
```bash
export BTCLI_PASSWORD='your_password'
python3 unstake_from_validator.py ...
```

### For Testing
Use **dry-run mode** (no password needed):
```bash
python3 unstake_from_validator.py --dry-run ...
```

---

## ✅ Summary

- **Default**: Script prompts for password (secure, hidden input)
- **Alternative**: Set `BTCLI_PASSWORD` environment variable
- **Dry Run**: No password needed for testing
- **Secure**: Password never visible on screen
- **Flexible**: Choose method that works best for you

**No more hanging or confusion - just enter your password when prompted!** 🎉
