# Stake & Unstake Automation Runbook

This guide shows how to run the staking and unstaking scripts both with config defaults (YAML) and with explicit CLI flags.

Scripts:
- `tests/scripts_v2/stake_to_validator.py`
- `tests/scripts_v2/unstake_from_validator.py`
- Optional config: `tests/scripts_v2/config/my_stake_config.yaml`

Passwords and timeouts:
- Set wallet password to avoid prompts: `export BTCLI_PASSWORD='your_password'`
- Control btcli timeouts (env vars):
  - `export STAKE_EXPECT_TIMEOUT=180` (interactive expect)
  - `export STAKE_CMD_TIMEOUT=180` (general)
  - `export STAKE_BALANCE_TIMEOUT=180` (wallet balance)
  - `export STAKE_STAKE_LIST_TIMEOUT=60` (stake list)


## 1) Staking

### A. Using config (no need to pass hotkeys or tolerance)
From project root `pythonSubTensor/`:
```bash
python3 tests/scripts_v2/stake_to_validator.py \
  --config tests/scripts_v2/config/my_stake_config.yaml \
  --netuid 119 \
  --wallet STSCryptoVid \
  --total-amount 2.10 \
  --adaptive-tolerance
```

From `tests/scripts_v2/`:
```bash
python3 stake_to_validator.py \
  --config config/my_stake_config.yaml \
  --netuid 119 \
  --wallet STSCryptoVid \
  --total-amount 2.10 \
  --adaptive-tolerance
```

Notes:
- If `--include-hotkeys` is omitted, the validator is read from `validators.<netuid>.hotkey` in `my_stake_config.yaml`.
- Tolerance, iteration limits, delay, reserve, and partial are taken from config defaults unless overridden by flags.
- Requirement: when using `--total-amount` without `--amount`, `--tolerance` must be available (from CLI or config). If you see a tolerance error, add `--tolerance 0.1`.

Optional reliability flag and env:
- Skip post-balance check if your environment times out:
```bash
--no-post-balance-check
```
- Increase timeouts:
```bash
export STAKE_BALANCE_TIMEOUT=180
export STAKE_STAKE_LIST_TIMEOUT=60
```

### B. Explicit flags (no config)
From `tests/scripts_v2/`:
```bash
python3 stake_to_validator.py \
  --netuid 119 \
  --wallet STSCryptoVid \
  --include-hotkeys 5CyLb127fBjL75TiW3ngsEpNszDSgo4tD3kR2pgMDXBsn119 \
  --total-amount 2.10 \
  --tolerance 0.10 \
  --adaptive-tolerance \
  --tolerance-aggressive \
  --tolerance-faststart \
  --max-iterations 50 \
  --iteration-delay 2.0
```

Behavior:
- Attempts the full remaining target each iteration (not artificially split).
- Uses partial fills as allowed under current tolerance.
- If balance reads are slow, add `--no-post-balance-check` and the timeout env vars above.

### C. Controlling tolerance growth (slippage safety)
To avoid large jumps in tolerance and keep slippage tight:
- Disable accelerators: omit `--tolerance-aggressive` and `--tolerance-faststart`.
- Use smaller steps: set `--tolerance-step 0.005` (0.5% increments).
- Set a lower cap: set `--tolerance 0.06` to cap at 6%.
- Start lower if needed: `--min-tolerance 0.005` (0.5%).

Example (gentle slope):
```bash
python3 stake_to_validator.py \
  --netuid 119 \
  --wallet STSCryptoVid \
  --include-hotkeys 5CyLb127fBjL75TiW3ngsEpNszDSgo4tD3kR2pgMDXBsn119 \
  --total-amount 2.10 \
  --adaptive-tolerance \
  --tolerance 0.06 \
  --min-tolerance 0.01 \
  --tolerance-step 0.005 \
  --max-iterations 50 \
  --iteration-delay 2.0 \
  --no-post-balance-check \
  --auto-adjust
```


## 2) Unstaking

### A. Using config
From project root:
```bash
python3 tests/scripts_v2/unstake_from_validator.py \
  --config tests/scripts_v2/config/my_stake_config.yaml \
  --netuid 115 \
  --wallet STSCryptoVid \
  --total-amount-tao 1.0 \
  --adaptive-tolerance
```

From `tests/scripts_v2/`:
```bash
python3 unstake_from_validator.py \
  --config config/my_stake_config.yaml \
  --netuid 115 \
  --wallet STSCryptoVid \
  --total-amount-tao 1.0 \
  --adaptive-tolerance
```

Notes:
- If `--include-hotkeys` is omitted, the validator hotkey is pulled from `validators.<netuid>.hotkey` in YAML.
- Tolerance and loop defaults come from config unless overridden.

Timeout tips:
```bash
export STAKE_STAKE_LIST_TIMEOUT=60
export STAKE_BALANCE_TIMEOUT=180
```

### B. Explicit flags (no config)
```bash
python3 tests/scripts_v2/unstake_from_validator.py \
  --netuid 115 \
  --wallet STSCryptoVid \
  --include-hotkeys 5C8NHZvdPvRyQRHina32PHDGtaJoW65ZYLj8KiCxFiUsn115 \
  --total-amount-tao 1.0 \
  --tolerance 0.10 \
  --adaptive-tolerance \
  --partial \
  --max-iterations 40 \
  --iteration-delay 2.0
```

Behavior:
- Tries the full remaining amount per iteration and only reduces when necessary at max tolerance.
- `--max-alpha-amount` default is unlimited (<= 0 means no cap); set a value to cap per-iteration alpha if desired.


## 3) CLI Flags Reference

Staking `stake_to_validator.py`:
- Required:
  - `--netuid <id>`
  - `--wallet <coldkey>`
  - One of `--amount <tau>` or `--total-amount <tau>` (+ tolerance via CLI or config)
- Helpful:
  - `--include-hotkeys <hk1[,hk2,...]>`
  - `--tolerance <0.10>` (if not in config)
  - `--adaptive-tolerance`
  - `--min-tolerance <0.01>`, `--tolerance-step <0.02>`
  - `--tolerance-aggressive`
  - `--tolerance-faststart`
  - `--max-iterations <N>`
  - `--iteration-delay <sec>`
  - `--reserve <tau>`
  - `--auto-adjust`
  - `--no-post-balance-check`
  - `--config <path/to/yaml>`

Unstaking `unstake_from_validator.py`:
- Required:
  - `--netuid <id>`
  - `--wallet <coldkey>`
  - One of `--total-amount-tao <tau>` or `--alpha-amount <alpha>`
- Helpful:
  - `--include-hotkeys <hk1[,hk2,...]>`
  - `--tolerance <0.10>` + `--adaptive-tolerance`
  - `--min-tolerance <0.01>`, `--tolerance-step <0.02>`
  - `--partial`
  - `--max-iterations <N>`, `--iteration-delay <sec>`
  - `--min-alpha-amount <alpha>`, `--max-alpha-amount <alpha>` (<=0 means unlimited)
  - `--config <path/to/yaml>`

Config file `tests/scripts_v2/config/my_stake_config.yaml`:
- `wallet.name`, `wallet.hotkey`
- `defaults`: `tolerance`, `min_tolerance`, `tolerance_step`, `max_iterations`, `iteration_delay`, `reserve_amount`, `partial`, `adaptive`
- `validators`: `<netuid>.hotkey`
- Optional `subnet_settings` entry per netuid to override defaults


## 4) Troubleshooting

- **Missing tolerance error**:
  - Add `--tolerance 0.1` or ensure the YAML is loaded with the correct path relative to your CWD.
- **Balance/list timeouts**:
  - Use `--no-post-balance-check` on the stake script and increase timeouts via env vars.
- **Wrong config path**:
  - Project root: `--config tests/scripts_v2/config/my_stake_config.yaml`
  - From `tests/scripts_v2/`: `--config config/my_stake_config.yaml`
