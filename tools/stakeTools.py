from __future__ import annotations

import json
import os
import re
import subprocess
import time
from typing import List, Optional, Dict, Any, Tuple
from logs.logger import log_command_execution

# YAML-first config helpers
def __cfg():
    try:
        from tools.config_utils import load_cfg
        return load_cfg()
    except Exception:
        return {}

def __cfg_get_str(path: str, env: str, default: str = "") -> str:
    try:
        from tools.config_utils import get_str
        return get_str(__cfg(), path, env_name=env, default=default)
    except Exception:
        import os as _os
        return _os.getenv(env, default)

def __default_wallet_name() -> str:
    # Prefer YAML wallet.coldkey_name, fallback env COLDKEY_WALLET_NAME, then TestWallet
    return __cfg_get_str("wallet.coldkey_name", "COLDKEY_WALLET_NAME", "TestWallet")

# Get the btcli path from the virtual environment
BTCLI_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), '.venv', 'bin', 'btcli')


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
    from config.logging_config import get_logger as _get_logger
    logger = _get_logger("stake_tools", extra={"service":"stake"})
    import os
    
    logger.info(f"Executing interactive command: {' '.join(cmd)}")
    btcli_password = os.getenv('TAO_WALLET_PASSWORD')
    if btcli_password:
        logger.info("TAO_WALLET_PASSWORD available for interactive prompts")
    else:
        logger.warning("No TAO_WALLET_PASSWORD - user will need to enter password manually")
    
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
    from config.logging_config import get_logger as _get_logger
    logger = _get_logger("stake_tools", extra={"service":"stake"})
    logger.info(f"Executing command: {' '.join(cmd)}")
    
    # Check if this is an operation that needs password or interactive input
    # Note: Commands without explicit wallet parameters may require interactive input
    cmd_str = ' '.join(cmd)
    has_wallet_param = ('--wallet_name' in cmd_str or '--wallet.name' in cmd_str)
    
    is_interactive_operation = (
        # Staking operations that modify state always need password
        any(keyword in cmd_str for keyword in ['stake add', 'stake remove', 'stake transfer', 'stake move']) or
        # Wallet balance without explicit wallet name needs interaction
        ('wallet balance' in cmd_str and not has_wallet_param) or
        # Stake list without explicit wallet name needs interaction
        ('stake list' in cmd_str and not has_wallet_param)
    )
    
    if is_interactive_operation:
        if btcli_password:
            logger.info("BTCLI_PASSWORD found - will use expect script for interactive operation")
        else:
            logger.warning("No BTCLI_PASSWORD in environment - interactive command may hang on password prompt")
    else:
        logger.info("Non-interactive command - will execute directly without expect script")
    
    try:
        # Use expect script ONLY for operations that need password or interactive input
        if btcli_password and is_interactive_operation:
            logger.info("Using expect script for automated password handling")
            
            # Create expect script with detailed logging and better pattern matching
            expect_script = f'''#!/usr/bin/expect -f
log_user 1
set timeout 120
puts "Starting expect script for command: {' '.join(cmd)}"
spawn {' '.join(cmd)}
expect {{
    "Would you like to continue*" {{
        puts "Detected continue prompt, sending y"
        send "y\\r"
        exp_continue
    }}
    "*assword*" {{
        puts "Detected password prompt (assword), sending password"
        send "{btcli_password}\\r"
        exp_continue
    }}
    "*Enter password*" {{
        puts "Detected password prompt (Enter password), sending password"
        send "{btcli_password}\\r"
        exp_continue
    }}
    "Password:" {{
        puts "Detected password prompt (Password:), sending password"
        send "{btcli_password}\\r"
        exp_continue
    }}
    "*Enter your password*" {{
        puts "Detected password prompt (Enter your password), sending password"
        send "{btcli_password}\\r"
        exp_continue
    }}
    "*wallet password*" {{
        puts "Detected wallet password prompt, sending password"
        send "{btcli_password}\\r"
        exp_continue
    }}
    "*coldkey password*" {{
        puts "Detected coldkey password prompt, sending password"
        send "{btcli_password}\\r"
        exp_continue
    }}
    "*hotkey password*" {{
        puts "Detected hotkey password prompt, sending password"
        send "{btcli_password}\\r"
        exp_continue
    }}
    "Enter password for*" {{
        puts "Detected 'Enter password for' prompt, sending password"
        send "{btcli_password}\\r"
        exp_continue
    }}
    "*Please enter*password*" {{
        puts "Detected 'Please enter password' prompt, sending password"
        send "{btcli_password}\\r"
        exp_continue
    }}
    "*Wallet password*" {{
        puts "Detected 'Wallet password' prompt, sending password"
        send "{btcli_password}\\r"
        exp_continue
    }}
    "*wallet name*" {{
        puts "Detected wallet name prompt, sending default wallet name"
        send "\\r"
        exp_continue
    }}
    "*coldkey ss58 addresses*" {{
        puts "Detected coldkey addresses prompt, sending default"
        send "\\r"
        exp_continue
    }}
    "*Enter the*wallet*" {{
        puts "Detected wallet selection prompt, sending default"
        send "\\r"
        exp_continue
    }}
    timeout {{
        puts "Timeout after 120 seconds waiting for command completion"
        puts "Last output received:"
        puts $expect_out(buffer)
        exit 1
    }}
    eof {{
        puts "Command completed normally"
    }}
}}
catch wait result
puts "Command exit code: [lindex $result 3]"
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
                logger.info(f"Running expect script: {expect_file}")
                logger.info(f"Expect script content preview: spawn {' '.join(cmd)}")
                
                proc = subprocess.run(['expect', expect_file], capture_output=True, text=True, timeout=120)
                returncode = proc.returncode
                stdout = proc.stdout
                stderr = proc.stderr
                
                logger.info(f"Expect script completed with return code: {returncode}")
                logger.info(f"Expect script stdout length: {len(stdout)} chars")
                logger.info(f"Expect script stderr length: {len(stderr)} chars")
                
                if stdout:
                    logger.info(f"Expect script stdout preview: {stdout[:200]}...")
                if stderr:
                    logger.warning(f"Expect script stderr: {stderr}")
                    
            finally:
                # Clean up temporary file
                try:
                    os.unlink(expect_file)
                    logger.debug(f"Cleaned up expect script file: {expect_file}")
                except Exception as e:
                    logger.warning(f"Failed to clean up expect script file: {e}")
        else:
            # Fall back to regular subprocess for non-interactive commands
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            returncode = proc.returncode
            stdout = proc.stdout
            stderr = proc.stderr
        
        execution_time = time.time() - start_time
        
        # Enhanced logging after execution
        logger.info(f"Command execution completed in {execution_time:.2f}s")
        logger.info(f"Final return code: {returncode}")
        logger.info(f"Final stdout length: {len(stdout)} chars")
        logger.info(f"Final stderr length: {len(stderr)} chars")
        
        # Log command success/failure
        if returncode == 0:
            logger.info(f"Command succeeded: {' '.join(cmd)}")
        else:
            logger.error(f"Command failed: {' '.join(cmd)} (exit code: {returncode})")
            if stderr:
                logger.error(f"STDERR: {stderr}")
        
        # Log output preview for debugging
        if stdout and len(stdout) > 0:
            logger.debug(f"STDOUT preview: {stdout[:500]}...")
        if stderr and len(stderr) > 0:
            logger.debug(f"STDERR preview: {stderr[:500]}...")
        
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
    Unicode table parser resilient to:
    - multi-line headers
    - side-by-side duplicated tables (wide layout)
    - bidi/control characters
    Returns {'headers': [..], 'rows': [[..], ..], 'row_cells': [[..], ..]}.
    """
    # Remove bidi/control chars which can confuse header detection
    import re as _re
    text = _re.sub(r"[\u200E\u200F\u202A-\u202E\u2066-\u2069]", "", text)

    lines = [l.rstrip() for l in text.splitlines()]
    headers: List[str] = []
    rows: List[List[str]] = []
    row_cells: List[List[str]] = []

    def _is_rule_line(s: str) -> bool:
        return set(s) <= {"─", "━", "┼", "┯", "┷", "╇", "╈", "╋", "-", "=", "┳", "┻", "┏", "┓", "┗", "┛", "╋"}

    # First pass: find the most plausible header row containing Netuid/Name tokens
    candidate_headers: List[List[str]] = []
    for ln in lines:
        s = ln.strip()
        if not s or _is_rule_line(s):
            continue
        cells = _split_row(ln)
        if len(cells) < 2:
            continue
        low = [c.lower() for c in cells]
        if any("netuid" in c for c in low) and any("name" in c for c in low):
            candidate_headers.append(cells)
    if candidate_headers:
        headers = candidate_headers[-1]  # take the most specific/latest header

    # If headers include a duplicate 'netuid' (side-by-side layout), keep only the left half
    if headers:
        low = [c.lower() for c in headers]
        try:
            first = low.index(next(c for c in low if "netuid" in c))
            second = low.index(next(c for c in low[first + 1 :] if "netuid" in c)) + first + 1
            headers = headers[:second]
        except Exception:
            pass

    # If we still don't have headers, fall back to first non-rule line as headers
    if not headers:
        for ln in lines:
            s = ln.strip()
            if not s or _is_rule_line(s):
                continue
            cells = _split_row(ln)
            if len(cells) >= 2:
                headers = cells
                break

    # Second pass: collect rows; split side-by-side rows when present
    for ln in lines:
        s = ln.strip()
        if not s or _is_rule_line(s):
            continue
        cells = _split_row(ln)
        if len(cells) < 2:
            continue
        # Skip lines that are identical to headers (header repeats)
        if headers and all(i < len(cells) and cells[i] == headers[i] for i in range(min(len(headers), len(cells)))):
            continue
        # Side-by-side duplication: if we detect a second occurrence of 'Netuid' inside cells,
        # split the row into left and right logical rows of equal header length.
        if headers and len(cells) >= len(headers) * 2:
            left = cells[: len(headers)]
            right = cells[len(headers) : len(headers) * 2]
            rows.append(left)
            row_cells.append(left)
            # Only append right if it looks like real data (first cell non-empty)
            if any(right):
                rows.append(right)
                row_cells.append(right)
            continue
        # Normal append
        if headers and len(cells) >= len(headers):
            rows.append(cells[: len(headers)])
            row_cells.append(cells[: len(headers)])
        else:
            row_cells.append(cells)

    return {"headers": headers, "rows": rows, "row_cells": row_cells}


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
    else:
        cmd += ["--wallet_name", __default_wallet_name()]
    return _run_interactive(cmd)


def wallet_balance_json(wallet_name: Optional[str] = None) -> Dict[str, Any]:
    """
    Return parsed balance info as a dict using JSON output from btcli.
    """
    # Mock path for tests/safe runs
    if os.getenv("MOCK_STAKE_EXEC", "0") in ("1", "true", "True"):
        rows = [{
            "wallet": wallet_name or __default_wallet_name(),
            "coldkey": __default_wallet_name(),
            "free_tao": 10.0,
            "staked_tao": 0.0,
            "total_tao": 10.0,
        }]
        totals = {"free_tao": 10.0, "staked_tao": 0.0, "total_tao": 10.0}
        return {"rows": rows, "totals": totals}

    cmd = ["btcli", "wallet", "balance", "--json-output"]
    if wallet_name:
        cmd += ["--wallet.name", wallet_name]
    else:
        cmd += ["--wallet.name", __default_wallet_name()]
    code, out, err = _run_capture(cmd)
    if code != 0:
        raise RuntimeError(err or out or f"wallet balance failed: {code}")

    # Parse JSON output
    try:
        import json
        balance_data = json.loads(out.strip())
        
        # Convert to expected format for compatibility
        rows = []
        if "balances" in balance_data:
            for wallet, data in balance_data["balances"].items():
                rows.append({
                    "wallet": wallet,
                    "coldkey": data.get("coldkey", ""),
                    "free_tao": data.get("free", 0.0),
                    "staked_tao": data.get("staked", 0.0), 
                    "total_tao": data.get("total", 0.0)
                })
        
        # Extract totals
        totals = {}
        if "totals" in balance_data:
            totals = {
                "free_tao": balance_data["totals"].get("free", 0.0),
                "staked_tao": balance_data["totals"].get("staked", 0.0),
                "total_tao": balance_data["totals"].get("total", 0.0)
            }
        
        return {"rows": rows, "totals": totals}
        
    except json.JSONDecodeError as e:
        raise RuntimeError(f"Failed to parse wallet balance JSON: {e}")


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
    # Mock path for tests/safe runs
    if os.getenv("MOCK_STAKE_EXEC", "0") in ("1", "true", "True"):
        return {"headers": ["Netuid", "Price"], "rows": [["18", "0.5"], ["82", "1.0"]], "row_cells": []}
    code, out, err = _run_capture(["btcli", "subnet", "list"])
    if code != 0:
        raise RuntimeError(err or out or f"subnet list failed: {code}")
    tbl = _parse_table(out)
    rows = _map_table_to_dicts({"headers": tbl.get("headers", []), "rows": tbl.get("rows", [])})

    # Basic numeric normalization for known fields when present
    for r in rows:
        # Normalize netuid
        if "Netuid" in r:
            r["Netuid"] = int(_to_float(r["Netuid"]) or 0)
        # Normalize price header variants
        if "Price (τ_in/α_in)" in r:
            r["price_tau_per_alpha"] = _to_float(r.pop("Price (τ_in/α_in)"))
        elif "Price" in r:
            r["price_tau_per_alpha"] = _to_float(r.pop("Price"))
        # Normalize emission header variants
        if "Emission (τ)" in r:
            r["emission_tau"] = _to_float(r.pop("Emission (τ)"))
        elif "Emission τ" in r:
            r["emission_tau"] = _to_float(r.pop("Emission τ"))
        elif "Emission" in r:
            r["emission_tau"] = _to_float(r.pop("Emission"))
        # Normalize market cap header variants
        if "Market Cap (α * Price)" in r:
            r["market_cap_tau"] = _to_float(r.pop("Market Cap (α * Price)"))
        elif "Market Cap" in r:
            r["market_cap_tau"] = _to_float(r.pop("Market Cap"))
    # Fallback: if we failed to identify expected keys, try to heuristically map from row_cells
    def _row_has_expected_keys(r: Dict[str, Any]) -> bool:
        return ("Netuid" in r and ("Name" in r or "name" in r))

    if not rows or not any(_row_has_expected_keys(r) for r in rows):
        fixed_rows: List[Dict[str, Any]] = []
        for cells in tbl.get("row_cells", []) or []:
            if not cells:
                continue
            # Heuristic: first integer-like token is netuid; next texty token is name; next numeric is price; next numeric is emission (optional)
            netuid_val: Optional[int] = None
            name_val: Optional[str] = None
            price_val: Optional[float] = None
            emission_val: Optional[float] = None
            # scan
            for i, c in enumerate(cells):
                if netuid_val is None:
                    f = _to_float(c)
                    if f is not None and float(int(f)) == float(f) and 0 <= int(f) < 10000:
                        netuid_val = int(f)
                        continue
                if netuid_val is not None and name_val is None:
                    # choose a token that has letters and is not laden with tau/alpha symbols
                    sc = c.strip()
                    if _re.search(r"[A-Za-z]", sc) and not _re.search(r"[\u03B1\u03C4\u03C4\u03C4\u03C4\u03C4\u03C4\u03C4\u03BC\u03C4\u03B4\u03C4]|[\u03C4\u03B1\u03BC\u03B4]", sc):
                        name_val = sc
                        continue
                if netuid_val is not None and price_val is None:
                    price_val = _to_float(c)
                    if price_val is not None and price_val > 0:
                        continue
                if netuid_val is not None and price_val is not None and emission_val is None:
                    ev = _to_float(c)
                    if ev is not None:
                        emission_val = ev
                        break
            if netuid_val is not None and name_val:
                fixed_rows.append({
                    "Netuid": netuid_val,
                    "Name": name_val,
                    "price_tau_per_alpha": price_val,
                    "emission_tau": emission_val,
                })
        if fixed_rows:
            rows = fixed_rows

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
    else:
        cmd += ["--wallet_name", __default_wallet_name()]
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
    else:
        base += ["--wallet.name", __default_wallet_name()]
    if wallet_hotkey:
        base += ["--wallet.hotkey", wallet_hotkey]
    if extra_args:
        base += list(extra_args)

    # Mock path for tests/safe runs
    if os.getenv("MOCK_STAKE_EXEC", "0") in ("1", "true", "True"):
        # Provide a minimal, consistent structure for tests
        mock = {"stake_info": {"hk": [{"netuid": 7, "value": 1.0, "stake_value": 1.5}]}}
        return mock

    code, out, err = _run_capture(base)
    if code != 0:
        raise RuntimeError(err or out or f"stake list failed: {code}")

    try:
        # Clean the JSON output by removing embedded newlines and extra whitespace
        # btcli sometimes outputs malformed JSON with embedded newlines
        cleaned_out = out.replace('\n', '').replace('\r', '').strip()
        return json.loads(cleaned_out)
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
    else:
        base += ["--wallet.name", __default_wallet_name()]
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
    # Ensure a default wallet is provided interactively as well
    if __default_wallet_name():
        cmd += ["--wallet_name", __default_wallet_name()]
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
    # Add --yes flag for non-interactive execution
    if auto_confirm:
        base += ["--yes"]
    if extra_args:
        base += list(extra_args)

    code, out, err = _run_capture(base)
    
    # Check for safety blocks or other failures in output
    result = {"returncode": code, "stdout": out, "stderr": err}
    
    # Parse output to detect actual staking failures
    if code == 0 and out:
        # Check for safety-related blocks
        if "Safe staking: disabled" in out or "staking disabled" in out.lower():
            result["returncode"] = 1  # Mark as failed
            result["stderr"] = "Staking blocked by safety checks. Use --unsafe flag or disable safe staking."
        elif "insufficient" in out.lower() and "balance" in out.lower():
            result["returncode"] = 1
            result["stderr"] = "Insufficient balance for staking operation."
        elif "error" in out.lower() or "failed" in out.lower():
            result["returncode"] = 1
            result["stderr"] = f"Staking operation failed: {out.strip()}"
    
    return result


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
        from config.logging_config import get_logger as _get_logger
        logger = _get_logger("stake_tools", extra={"service":"stake"})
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
    # Add --yes flag for non-interactive execution
    if auto_confirm:
        base += ["--yes"]
    if extra_args:
        base += list(extra_args)

    code, out, err = _run_capture(base)
    return {"returncode": code, "stdout": out, "stderr": err}


def stake_transfer() -> int:
    """
    Run `btcli stake transfer` interactively (choose source, amount, and destination).
    This operation changes the ownership of stake to another coldkey.
    """
    cmd = ["btcli", "stake", "transfer"]
    if __default_wallet_name():
        cmd += ["--wallet_name", __default_wallet_name()]
    return _run_interactive(cmd)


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
    cmd = ["btcli", "stake", "move"]
    if __default_wallet_name():
        cmd += ["--wallet_name", __default_wallet_name()]
    return _run_interactive(cmd)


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
