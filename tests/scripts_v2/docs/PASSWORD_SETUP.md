# Password Setup Guide

## 🔐 Required: Set BTCLI_PASSWORD

For security and automation, the staking/unstaking scripts **require** the `BTCLI_PASSWORD` environment variable to be set before running.

---

## ✅ Method 1: Using Helper Script (Recommended)

The easiest way is to use the provided helper script:

```bash
# Navigate to scripts directory
cd tests/scripts_v2

# Run the helper script (use 'source' to set variable in current shell)
source set_password.sh
```

This will:
1. Prompt you to enter your password (hidden input)
2. Set the `BTCLI_PASSWORD` environment variable
3. Confirm it's set successfully

**Note**: The password is only set for the current terminal session.

---

## ✅ Method 2: Manual Export

Set the password manually:

```bash
export BTCLI_PASSWORD='your_password_here'
```

**Example**:
```bash
export BTCLI_PASSWORD='gsCrypto91!'
```

---

## ✅ Method 3: Add to Shell Profile (Permanent)

**⚠️ WARNING**: Only do this if you understand the security implications!

Add to your `~/.bashrc` or `~/.zshrc`:

```bash
export BTCLI_PASSWORD='your_password_here'
```

Then reload:
```bash
source ~/.bashrc  # or ~/.zshrc
```

**Security Note**: This stores your password in plain text. Only use on secure, personal machines.

---

## 🚀 Usage After Setting Password

Once the password is set, you can run the scripts normally:

### Unstaking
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

### Staking
```bash
python3 stake_to_validator.py \
    --netuid 119 \
    --amount 0.30 \
    --wallet STSCryptoVid \
    --include-hotkeys 5CyLb127fBjL75TiW3ngsEpNszDSgo4tD3kR2pgMDXBsn119 \
    --tolerance 0.10 \
    --partial
```

---

## ❌ What Happens Without Password

If you try to run without setting the password, you'll see:

```
================================================================================
❌ ERROR: BTCLI_PASSWORD environment variable not set
================================================================================

For security and automation, you MUST set the password as an environment variable.

Run this command first:
  export BTCLI_PASSWORD='your_password'

Then run this script again.
================================================================================
```

The script will **exit immediately** without hanging or prompting.

---

## 🔍 Verify Password is Set

Check if the password is set:

```bash
# This will show if it's set (but not the actual password)
env | grep BTCLI_PASSWORD
```

If set, you'll see:
```
BTCLI_PASSWORD=***
```

---

## 🧹 Clear Password from Session

To remove the password from your current session:

```bash
unset BTCLI_PASSWORD
```

---

## 💡 Tips

1. **Use Method 1** (helper script) for the best balance of security and convenience
2. **Never commit** passwords to git repositories
3. **Use different passwords** for different environments (dev/prod)
4. **Clear the password** when done: `unset BTCLI_PASSWORD`
5. **Close terminals** when done to clear the session

---

## 🔒 Security Best Practices

### ✅ DO:
- Use the helper script for interactive sessions
- Use environment variables for automation
- Clear password when done
- Use secure, unique passwords
- Keep terminals locked when away

### ❌ DON'T:
- Hardcode passwords in scripts
- Commit passwords to version control
- Share terminals with password set
- Use same password across environments
- Leave terminals unattended with password set

---

## 🆘 Troubleshooting

### "Script hangs/pauses"
- **Cause**: Password not set
- **Fix**: Set `BTCLI_PASSWORD` using one of the methods above

### "Permission denied"
- **Cause**: Helper script not executable
- **Fix**: `chmod +x set_password.sh`

### "Password incorrect"
- **Cause**: Wrong password in environment variable
- **Fix**: Unset and re-set with correct password:
  ```bash
  unset BTCLI_PASSWORD
  source set_password.sh
  ```

### "Variable not persisting"
- **Cause**: Not using `source` with helper script
- **Fix**: Use `source set_password.sh` not `./set_password.sh`

---

## 📚 Related Documentation

- [Unstaking Strategy](UNSTAKING_STRATEGY.md)
- [Configuration System](CONFIG_README.md)
- [API Documentation](../api/API_README.md)

---

**Remember**: The password is only required for actual transactions. Dry-run mode (`--dry-run`) doesn't need it!
