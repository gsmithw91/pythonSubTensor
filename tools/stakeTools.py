from __future__ import annotations

import json
import os
import re
import subprocess
import time
from typing import List, Optional, Dict, Any, Tuple
from logs.logger import log_command_execution

# Get the btcli path from the virtual environment
BTCLI_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), '.secondEnv', 'bin', 'btcli')


def _run_interactive(cmd: List[str]) -> int:
    """
    Execute a btcli command interactively, inheriting stdin/stdout/stderr so
    users can answer prompts (passwords, confirmations).
    Returns the process return code.
    """
    # Replace 'btcli' with full path if it's the first command
    if cmd and cmd[0] == 'btcli':
        cmd = [BTCLI_PATH] + cmd[1:]
    
    # Enhanced logging for interactive commands
    from logs.logger import logger
    import os
    
    logger.info(f"Executing interactive command: {' '.join(cmd)}")
    btcli_password = os.getenv('BTCLI_PASSWORD')
    if btcli_password:
        logger.info("BTCLI_PASSWORD available for interactive prompts")
    else:
        logger.warning("No BTCLI_PASSWORD - user will need to enter password manually")
    
    try:
        proc = subprocess.run(cmd)
        logger.info(f"Interactive command completed with return code: {proc.returncode}")
        return proc.returncode
    except FileNotFoundError:
        error_msg = f"btcli not found at {BTCLI_PATH}. Please install bittensor/finney and ensure 'btcli' is available."
        logger.error(error_msg)
        raise RuntimeError(error_msg)


def _run_capture(cmd: List[str]) -> Tuple[int, str, str]:
    """Run a command and capture stdout/stderr as text."""
    # Replace 'btcli' with full path if it's the first command
    if cmd and cmd[0] == 'btcli':
        cmd = [BTCLI_PATH] + cmd[1:]
    
    # Get password from environment if available
    import os
    btcli_password = os.getenv('BTCLI_PASSWORD')
    
    start_time = time.time()
    
    # Enhanced logging before execution
    from logs.logger import logger
    logger.info(f"Executing command: {' '.join(cmd)}")
    if btcli_password:
        logger.info("BTCLI_PASSWORD found in environment - will use expect script")
    else:
        logger.warning("No BTCLI_PASSWORD in environment - command may hang on password prompt")
    
    try:
        # If this is a stake command and we have a password, use expect
        if btcli_password and any(keyword in ' '.join(cmd) for keyword in ['stake add', 'stake remove', 'stake transfer', 'stake move']):
            logger.info("Using expect script for automated interaction")
            
            # Create expect script
            expect_script = f'''#!/usr/bin/expect -f
set timeout 120
spawn {' '.join(cmd)}
expect {{
    "Would you like to continue*" {{
        send "y\\r"
        exp_continue
    }}
    "*assword*" {{
        send "{btcli_password}\\r"
        exp_continue
    }}
    eof
}}
catch wait result
exit [lindex $result 3]
'''
            
            # Write expect script to temporary file
            import tempfile
            with tempfile.NamedTemporaryFile(mode='w', suffix='.exp', delete=False) as f:
                f.write(expect_script)
                expect_file = f.name
            
            try:
                # Make script executable and run it
                os.chmod(expect_file, 0o755)
                proc = subprocess.run(['expect', expect_file], capture_output=True, text=True, timeout=120)
                returncode = proc.returncode
                stdout = proc.stdout
                stderr = proc.stderr
            finally:
                # Clean up temporary file
                os.unlink(expect_file)
        else:
            # Fall back to regular subprocess for non-interactive commands
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            returncode = proc.returncode
            stdout = proc.stdout
            stderr = proc.stderr
        
        execution_time = time.time() - start_time
        
        # Enhanced logging after execution
        logger.info(f"Command completed with return code: {returncode}")
        if stdout:
            logger.debug(f"STDOUT: {stdout[:500]}...")  # Log first 500 chars
        if stderr:
            logger.warning(f"STDERR: {stderr[:500]}...")
        
        # Log the command execution
        log_command_execution(
            command=cmd,
            returncode=returncode,
            stdout=stdout,
            stderr=stderr,
            execution_time=execution_time
        )
        
        return returncode, stdout, stderr
    except subprocess.TimeoutExpired:
        execution_time = time.time() - start_time
        error_msg = f"Command timed out after 30 seconds - likely waiting for password input"
        logger.error(error_msg)
        
        # Log the timeout
        log_command_execution(
            command=cmd,
            returncode=-2,
            stdout="",
            stderr=error_msg,
            execution_time=execution_time
        )
        
        return -2, "", error_msg
    except FileNotFoundError:
        execution_time = time.time() - start_time
        error_msg = f"btcli not found at {BTCLI_PATH}. Please install bittensor/finney and ensure 'btcli' is available."
        
        # Log the failed command
        log_command_execution(
            command=cmd,
            returncode=-1,
            stdout="",
            stderr=error_msg,
            execution_time=execution_time
        )
        
        raise RuntimeError(error_msg)


# ---------------------------
# Parsing helpers
# ---------------------------

_CELL_SPLIT = re.compile(r"[│┃]")


def _strip_decor(s: str) -> str:
    return s.strip().strip("─").strip("━").strip()


def _split_row(line: str) -> List[str]:
    parts = [_strip_decor(c) for c in _CELL_SPLIT.split(line)]
    # Filter out empty edge cells
    return [p for p in parts if p != ""]


def _parse_table(text: str) -> Dict[str, Any]:
    """
    Very simple unicode-table parser. Returns {'headers': [..], 'rows': [[..], ..]}.
    Skips rule lines and blank lines.
    """
    lines = [l.rstrip() for l in text.splitlines()]
    headers: List[str] = []
    rows: List[List[str]] = []
    for ln in lines:
        if not ln.strip():
            continue
        if set(ln.strip()) <= {"─", "━", "┼", "┯", "┷", "╇", "╈", "╋", "-", "="}:
            continue
        cells = _split_row(ln)
        # Identify header line by presence of non-numeric labels like Netuid/UID/Name etc.
        if not headers and any(h.lower() in {"netuid", "uid", "name", "stake", "price", "asset", "hotkey"} for h in cells):
            headers = cells
            continue
        if headers and len(cells) >= len(headers):
            # Take only as many cells as headers to keep width
            rows.append(cells[: len(headers)])
    return {"headers": headers, "rows": rows}


def _to_float(s: str) -> Optional[float]:
    if s is None:
        return None
    # remove currency symbols and commas
    s_clean = re.sub(r"[^0-9\.-]", "", s)
    if s_clean in {"", ".", "-"}:
        return None
    try:
        return float(s_clean)
    except ValueError:
        return None


def _map_table_to_dicts(tbl: Dict[str, Any]) -> List[Dict[str, Any]]:
    H = tbl.get("headers", [])
    out: List[Dict[str, Any]] = []
    for r in tbl.get("rows", []):
        d: Dict[str, Any] = {}
        for i, h in enumerate(H):
            val = r[i] if i < len(r) else None
            d[h] = val
        out.append(d)
    return out


def wallet_create() -> int:
    """Run `btcli wallet create` interactively."""
    return _run_interactive(["btcli", "wallet", "create"])


def wallet_balance(wallet_name: Optional[str] = None) -> int:
    """Run `btcli wallet balance` optionally targeting a wallet name."""
    cmd = ["btcli", "wallet", "balance"]
    if wallet_name:
        cmd += ["--wallet_name", wallet_name]
    return _run_interactive(cmd)


def wallet_balance_json(wallet_name: Optional[str] = None) -> Dict[str, Any]:
    """
    Return parsed balance info as a dict. Parses the main table into records and
    extracts totals when present.
    """
    cmd = ["btcli", "wallet", "balance"]
    if wallet_name:
        cmd += ["--wallet_name", wallet_name]
    code, out, err = _run_capture(cmd)
    if code != 0:
        raise RuntimeError(err or out or f"wallet balance failed: {code}")

    tbl = _parse_table(out)
    rows = _map_table_to_dicts(tbl)

    # Try to extract totals line (heuristic)
    total_line = None
    for ln in out.splitlines()[::-1]:
        if ln.lower().strip().startswith("total balance"):
            total_line = ln
            break
    totals: Dict[str, Any] = {}
    if total_line:
        # Expect something like: Total Balance τ 54.6699 τ 4.3658 τ 59.0357
        nums = re.findall(r"[-+]?\d[\d,]*\.?\d*", total_line)
        if len(nums) >= 3:
            totals = {
                "free": _to_float(nums[0]),
                "staked": _to_float(nums[1]),
                "total": _to_float(nums[2]),
            }
    return {"rows": rows, "headers": tbl.get("headers", []), "totals": totals}


def config_set() -> int:
    """
    Open btcli config setter (interactive). From there select network (e.g., test/main).
    Equivalent to `btcli config set`.
    """
    return _run_interactive(["btcli", "config", "set"])


def subnet_list() -> int:
    """Run `btcli subnet list`."""
    return _run_interactive(["btcli", "subnet", "list"])


def subnet_list_json() -> Dict[str, Any]:
    """Return list of subnets with reserves/prices parsed into dicts."""
    code, out, err = _run_capture(["btcli", "subnet", "list"])
    if code != 0:
        raise RuntimeError(err or out or f"subnet list failed: {code}")
    tbl = _parse_table(out)
    rows = _map_table_to_dicts(tbl)

    # Basic numeric normalization for known fields when present
    for r in rows:
        if "Netuid" in r:
            r["Netuid"] = int(_to_float(r["Netuid"]) or 0)
        if "Price (τ_in/α_in)" in r:
            r["price_tau_per_alpha"] = _to_float(r.pop("Price (τ_in/α_in)"))
        if "Emission (τ)" in r:
            r["emission_tau"] = _to_float(r.pop("Emission (τ)"))
        if "Market Cap (α * Price)" in r:
            r["market_cap_tau"] = _to_float(r.pop("Market Cap (α * Price)"))
    return {"rows": rows, "headers": tbl.get("headers", [])}


def subnet_show(netuid: int) -> int:
    """Run `btcli subnet show --netuid <id>`."""
    return _run_interactive(["btcli", "subnet", "show", "--netuid", str(int(netuid))])


def subnet_show_json(netuid: int) -> Dict[str, Any]:
    """Return parsed validator table for a subnet."""
    code, out, err = _run_capture(["btcli", "subnet", "show", "--netuid", str(int(netuid))])
    if code != 0:
        raise RuntimeError(err or out or f"subnet show failed: {code}")
    tbl = _parse_table(out)
    rows = _map_table_to_dicts(tbl)
    # Normalize numeric fields when present
    for r in rows:
        if "UID" in r:
            r["UID"] = int(_to_float(r["UID"]) or 0)
        for key in ("Stake (Ⲃ)", "Alpha (Ⲃ)", "Tao (τ)", "Emissions (Ⲃ)"):
            if key in r:
                r[key] = _to_float(r[key])
        if "Dividends" in r:
            r["Dividends"] = _to_float(r["Dividends"]) or 0.0
        if "Incentive" in r:
            r["Incentive"] = _to_float(r["Incentive"]) or 0.0
    return {"rows": rows, "headers": tbl.get("headers", [])}


def stake_list(wallet_name: Optional[str] = None) -> int:
    """Run `btcli stake list` for the configured or specified wallet."""
    cmd = ["btcli", "stake", "list"]
    if wallet_name:
        cmd += ["--wallet_name", wallet_name]
    return _run_interactive(cmd)


def stake_list_json(
    *,
    wallet_name: Optional[str] = None,
    wallet_hotkey: Optional[str] = None,
    extra_args: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Retrieve stake list as JSON.

    Parameters:
    - wallet_name: Your wallet (coldkey) name.
    - wallet_hotkey: Your wallet hotkey (if needed by your btcli).
    - extra_args: Additional raw flags for environment-specific btcli options.
    Returns parsed JSON dict or raises RuntimeError on failure.
    """
    base = ["btcli", "stake", "list", "--json-output"]
    if wallet_name:
        base += ["--wallet.name", wallet_name]
    if wallet_hotkey:
        base += ["--wallet.hotkey", wallet_hotkey]
    if extra_args:
        base += list(extra_args)

    code, out, err = _run_capture(base)
    if code != 0:
        raise RuntimeError(err or out or f"stake list failed: {code}")

    try:
        return json.loads(out)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"Failed to parse stake list JSON: {e}")


def stake_list_exec(
    *,
    wallet_name: Optional[str] = None,
    wallet_hotkey: Optional[str] = None,
    extra_args: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Retrieve stake list with expect script support for password handling.

    Parameters:
    - wallet_name: Your wallet (coldkey) name.
    - wallet_hotkey: Your wallet hotkey (if needed by your btcli).
    - extra_args: Additional raw flags for environment-specific btcli options.
    Returns {'returncode': int, 'stdout': str, 'stderr': str}.
    """
    base = ["btcli", "stake", "list"]
    if wallet_name:
        base += ["--wallet.name", wallet_name]
    if wallet_hotkey:
        base += ["--wallet.hotkey", wallet_hotkey]
    if extra_args:
        base += list(extra_args)

    code, out, err = _run_capture(base)
    return {"returncode": code, "stdout": out, "stderr": err}


def stake_add(
    netuids_csv: Optional[str] = None,
    amount: Optional[str] = None,
) -> int:
    """
    Run `btcli stake add`.

    - For multi-subnet staking, pass `netuids_csv` like "4,14,70". This maps to `-n <csv>`.
    - To stake same amount into each, pass `amount` (TAO) which maps to `--amount <A>`.
    - If neither is provided, the command will be fully interactive.
    """
    cmd = ["btcli", "stake", "add"]
    if netuids_csv:
        cmd += ["-n", netuids_csv]
    if amount:
        cmd += ["--amount", str(amount)]
    return _run_interactive(cmd)


def stake_add_exec(
    *,
    wallet_name: Optional[str] = None,
    wallet_hotkey: Optional[str] = None,
    netuid: Optional[int] = None,
    dest_hotkey: Optional[str] = None,
    netuids_csv: Optional[str] = None,
    amount: Optional[str] = None,
    auto_confirm: bool = True,
    extra_args: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Attempt a non-interactive `btcli stake add`.

    Parameters:
    - wallet_name: Your wallet (coldkey) name.
    - wallet_hotkey: Your wallet hotkey (if needed by your btcli).
    - netuid: Subnet id to stake into (single). Mutually exclusive with netuids_csv.
    - dest_hotkey: Validator hotkey to stake to.
    - netuids_csv: Comma-separated netuids to stake same amount into.
    - amount: TAO to stake. Required for non-interactive runs.
    - auto_confirm: If True, append a confirmation flag when supported.
    - extra_args: Additional raw flags for environment-specific btcli options.
    Returns {'returncode': int, 'stdout': str, 'stderr': str}.
    """
    if not amount:
        raise ValueError("amount is required for non-interactive stake_add_exec")
    if netuid and netuids_csv:
        raise ValueError("Provide either netuid or netuids_csv, not both")

    base = ["btcli", "stake", "add"]
    if netuids_csv:
        base += ["-n", netuids_csv]
    if netuid is not None:
        base += ["--netuid", str(int(netuid))]
    base += ["--amount", str(amount)]
    if wallet_name:
        base += ["--wallet.name", wallet_name]
    if wallet_hotkey:
        base += ["--wallet.hotkey", wallet_hotkey]
    if dest_hotkey:
        base += ["--hotkey", dest_hotkey]
    # Don't add --yes flag, let stdin handle confirmation
    # if auto_confirm:
    #     base += ["--yes"]
    if extra_args:
        base += list(extra_args)

    code, out, err = _run_capture(base)
    return {"returncode": code, "stdout": out, "stderr": err}


def stake_remove_exec(
    *,
    wallet_name: Optional[str] = None,
    wallet_hotkey: Optional[str] = None,
    netuid: Optional[int] = None,
    netuids_csv: Optional[str] = None,
    dest_hotkey: Optional[str] = None,
    amount: str,
    auto_confirm: bool = True,
    extra_args: Optional[List[str]] = None,
    get_stake_info_first: bool = True,
) -> Dict[str, Any]:
    """
    Attempt a non-interactive `btcli stake remove`.

    Parameters:
    - wallet_name: Your wallet (coldkey) name.
    - wallet_hotkey: Your wallet hotkey (if needed by your btcli).
    - netuid: Subnet id to unstake from (single). Mutually exclusive with netuids_csv.
    - dest_hotkey: Validator hotkey to unstake from.
    - netuids_csv: Comma-separated netuids to unstake same amount from.
    - amount: Alpha amount to unstake (not TAO). Required for non-interactive runs.
    - auto_confirm: If True, append a confirmation flag when supported.
    - extra_args: Additional raw flags for environment-specific btcli options.
    - get_stake_info_first: If True, get current stake info to validate amount.
    Returns {'returncode': int, 'stdout': str, 'stderr': str}.
    """
    if not amount:
        raise ValueError("amount is required for non-interactive stake_remove_exec")
    if netuid and netuids_csv:
        raise ValueError("Provide either netuid or netuids_csv, not both")

    # Get current stake information first if requested
    if get_stake_info_first and netuid is not None:
        from logs.logger import logger
        logger.info(f"Getting current stake info for netuid {netuid} before removal")
        
        stake_info = stake_list_json(wallet_name=wallet_name)
        if stake_info and 'hotkeys' in stake_info:
            for hotkey_info in stake_info['hotkeys']:
                if hotkey_info.get('hotkey') and 'stakes' in hotkey_info:
                    for stake in hotkey_info['stakes']:
                        if isinstance(stake, dict) and stake.get('Value') == str(netuid):
                            current_alpha = stake.get('Emission', '0')
                            logger.info(f"Current alpha stake on netuid {netuid}: {current_alpha}")
                            break

    base = ["btcli", "stake", "remove"]
    if netuids_csv:
        base += ["-n", netuids_csv]
    if netuid is not None:
        base += ["--netuid", str(int(netuid))]
    base += ["--amount", str(amount)]
    if wallet_name:
        base += ["--wallet.name", wallet_name]
    if wallet_hotkey:
        base += ["--wallet.hotkey", wallet_hotkey]
    if dest_hotkey:
        base += ["--hotkey-ss58-address", dest_hotkey]
    # Don't add --yes flag, let expect handle confirmation
    if extra_args:
        base += list(extra_args)

    code, out, err = _run_capture(base)
    return {"returncode": code, "stdout": out, "stderr": err}


def stake_transfer() -> int:
    """
    Run `btcli stake transfer` interactively (choose source, amount, and destination).
    This operation changes the ownership of stake to another coldkey.
    """
    return _run_interactive(["btcli", "stake", "transfer"])


def stake_transfer_exec(
    *,
    wallet_name: str,
    wallet_hotkey: Optional[str] = None,
    dest_wallet_or_coldkey: str,
    netuid: int,
    amount: str,  # numeric or 'all'
    min_slippage_pct: Optional[float] = None,
    slippage_flag: Optional[str] = None,
    auto_confirm: bool = True,
    extra_args: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Attempt a non-interactive `btcli stake transfer`.

    - wallet_name: Source wallet name (coldkey).
    - wallet_hotkey: Source wallet hotkey if required.
    - dest_wallet_or_coldkey: Destination wallet name or coldkey SS58.
    - netuid: Subnet id containing the stake to transfer.
    - amount: Amount to transfer or 'all'.
    Returns {'returncode': int, 'stdout': str, 'stderr': str}.
    """
    cmd = [
        "btcli",
        "stake",
        "transfer",
        "--wallet_name",
        wallet_name,
        "--netuid",
        str(int(netuid)),
        "--amount",
        str(amount),
        "--to",
        dest_wallet_or_coldkey,
    ]
    if wallet_hotkey:
        cmd += ["--wallet_hotkey", wallet_hotkey]
    if min_slippage_pct is not None:
        flag = slippage_flag or "--min-slippage"
        cmd += [flag, str(min_slippage_pct)]
    if auto_confirm:
        cmd += ["--yes"]
    if extra_args:
        cmd += list(extra_args)
    code, out, err = _run_capture(cmd)
    return {"returncode": code, "stdout": out, "stderr": err}


def stake_move() -> int:
    """
    Run `btcli stake move` interactively to move stake between validators/subnets
    without changing ownership.
    """
    return _run_interactive(["btcli", "stake", "move"])


def stake_move_exec(
    *,
    wallet_name: str,
    wallet_hotkey: Optional[str] = None,
    origin_netuid: int,
    dest_netuid: int,
    origin_hotkey: Optional[str] = None,
    dest_hotkey: Optional[str] = None,
    amount: str,  # numeric or 'all'
    min_slippage_pct: Optional[float] = None,
    slippage_flag: Optional[str] = None,
    auto_confirm: bool = True,
    extra_args: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """
    Attempt a non-interactive `btcli stake move`.

    - wallet_name: Owner wallet (coldkey).
    - origin_netuid/dest_netuid: Move from/to subnets.
    - origin_hotkey/dest_hotkey: Validator hotkeys (optional; if omitted btcli may derive).
    - amount: Amount or 'all'.
    Returns {'returncode': int, 'stdout': str, 'stderr': str}.
    """
    cmd = [
        "btcli",
        "stake",
        "move",
        "--wallet_name",
        wallet_name,
        "--origin_netuid",
        str(int(origin_netuid)),
        "--dest_netuid",
        str(int(dest_netuid)),
        "--amount",
        str(amount),
    ]
    if wallet_hotkey:
        cmd += ["--wallet_hotkey", wallet_hotkey]
    if origin_hotkey:
        cmd += ["--origin_hotkey", origin_hotkey]
    if dest_hotkey:
        cmd += ["--dest_hotkey", dest_hotkey]
    if min_slippage_pct is not None:
        flag = slippage_flag or "--min-slippage"
        cmd += [flag, str(min_slippage_pct)]
    if auto_confirm:
        cmd += ["--yes"]
    if extra_args:
        cmd += list(extra_args)
    code, out, err = _run_capture(cmd)
    return {"returncode": code, "stdout": out, "stderr": err}
