from __future__ import annotations

from typing import Optional, Dict, Any, List
import os
from functools import wraps

# Always use a no-op tool decorator for callability in tests and scripts
def _lc_tool(fn=None, *_, **__):  # type: ignore
    if fn is None:
        def wrapper(f):
            return f
        return wrapper
    return fn

from . import stakeTools as st
from logs.logger import log_tool_call, log_stake_operation
from config.logging_config import get_logger
btcli_logger = get_logger("btcli_tools", extra={"service":"btcli"})

def log_tool_wrapper(tool_name: str):
    """Decorator to log tool calls with error handling.

Documentation: tools_btcli.md
"""
    # Function Documentation Guidelines:
    # - Clear parameter descriptions with btcli command syntax and options
    # - Return value specifications with parsed output and status codes
    # - Usage examples for different btcli operations and scenarios
    # - Error handling for command failures and network issues
    # - Security considerations for credential and password handling
    # - Performance optimization for batch operations
    # - Network connectivity and timeout management

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            try:
                result = func(*args, **kwargs)
                log_tool_call(tool_name, kwargs, result, success=True)
                # Special logging for stake operations
                if "stake" in tool_name and isinstance(result, dict):
                    log_stake_operation(
                        operation_type=tool_name,
                        wallet_name=kwargs.get("wallet_name"),
                        netuid=kwargs.get("netuid"),
                        amount=kwargs.get("amount"),
                        result=result,
                    )
                return result
            except Exception as e:
                log_tool_call(tool_name, kwargs, None, success=False, error=str(e))
                raise
        return wrapper
    return decorator


def _mock_enabled() -> bool:
    try:
        return os.getenv("MOCK_STAKE_EXEC", "0") in ("1", "true", "True")
    except Exception:
        return False

def _mock_result(op: str, **kwargs) -> Dict[str, Any]:
    return {
        "returncode": 0,
        "stdout": f"MOCK {op} executed with {kwargs}",
        "stderr": "",
    }


@_lc_tool
@log_tool_wrapper("btcli_wallet_balance")
def btcli_wallet_balance(wallet_name: Optional[str] = None) -> Dict[str, Any]:
    """Get wallet balance parsed as JSON-like dict. Args: wallet_name (optional)."""
    # Normalize wallet name using centralized config with YAML/env fallback
    if not wallet_name or str(wallet_name).strip() in {"", "your_wallet_name", "YOUR_WALLET_NAME", "my_wallet"}:
        from config.config import get_default_wallet_name
        wallet_name = get_default_wallet_name()
    return st.wallet_balance_json(wallet_name=wallet_name)


@_lc_tool
@log_tool_wrapper("btcli_subnet_list")
def btcli_subnet_list() -> Dict[str, Any]:
    """List subnets/currency reserves parsed into dicts."""
    data = st.subnet_list_json()
    # Persist to subnet_registry for app-wide use (best-effort)
    try:
        from tools.tools_subnet_registry_db import upsert_subnet_rows
        rows = data.get('rows') if isinstance(data, dict) else None
        if rows:
            upsert_subnet_rows(rows)
    except Exception:
        pass
    return data


@_lc_tool
@log_tool_wrapper("btcli_subnet_show")
def btcli_subnet_show(netuid: int) -> Dict[str, Any]:
    """Show a subnet's validator table as dicts. Args: netuid (int)."""
    return st.subnet_show_json(netuid)


@_lc_tool
@log_tool_wrapper("btcli_stake_list")
def btcli_stake_list(wallet_name: Optional[str] = None) -> Dict[str, Any]:
    """List current stakes showing both TAO values and alpha amounts. For removal, use the alpha amounts shown. Args: wallet_name (optional)."""
    # Normalize wallet name using centralized config with YAML/env fallback
    if not wallet_name or str(wallet_name).strip() in {"", "your_wallet_name", "YOUR_WALLET_NAME", "my_wallet"}:
        from config.config import get_default_wallet_name
        wallet_name = get_default_wallet_name()
    
    # Get the JSON data
    stake_data = st.stake_list_json(wallet_name=wallet_name)
    
    # Enhance the display to show both TAO and alpha clearly
    if 'stake_info' in stake_data:
        for hotkey_addr, stakes in stake_data['stake_info'].items():
            for stake in stakes:
                # Add clear labels for removal guidance
                stake['tao_value'] = stake.get('value', 0)
                stake['alpha_amount'] = stake.get('stake_value', 0)
                stake['removal_note'] = f"To remove from subnet {stake.get('netuid')}, use alpha amount: {stake.get('stake_value', 0)}"
    
    # Persist active positions to shared DB (best-effort)
    try:
        positions: List[Dict[str, Any]] = []
        total_tao = 0.0
        if isinstance(stake_data, dict) and 'stake_info' in stake_data:
            for hotkey_addr, stakes in (stake_data.get('stake_info') or {}).items():
                for stake in stakes or []:
                    tao_value = float(stake.get('tao_value', stake.get('value', 0)) or 0)
                    alpha_amount = float(stake.get('alpha_amount', stake.get('stake_value', 0)) or 0)
                    positions.append({
                        'netuid': int(stake.get('netuid') or 0),
                        'hotkey': hotkey_addr or '',
                        'tao_value': tao_value,
                        'alpha_amount': alpha_amount,
                    })
                    total_tao += tao_value
        if total_tao > 0:
            for p in positions:
                p['percentage'] = (float(p.get('tao_value') or 0.0) / total_tao) * 100.0
        if positions:
            from tools.tools_portfolio_db import save_active_positions
            save_active_positions(wallet_name or '', positions)
    except Exception:
        pass

    return stake_data




@_lc_tool
@log_tool_wrapper("btcli_stake_transfer")
def btcli_stake_transfer(
    wallet_name: str,
    dest_wallet_or_coldkey: str,
    netuid: int,
    amount: str,
    wallet_hotkey: Optional[str] = None,
    min_slippage_pct: Optional[float] = None,
    slippage_flag: Optional[str] = None,
    auto_confirm: bool = True,
    extra_args: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Non-interactive stake transfer. Args: wallet_name, dest_wallet_or_coldkey, netuid, amount ('all' allowed)."""
    # Normalize placeholders and fill defaults
    if not wallet_name or str(wallet_name).strip() in {"", "your_wallet_name", "YOUR_WALLET_NAME", "my_wallet"}:
        from config.config import get_default_wallet_config
        cfg = get_default_wallet_config()
        wallet_name = cfg.get('default_wallet_name')
        if not wallet_hotkey:
            wallet_hotkey = cfg.get('default_wallet_hotkey')
    if _mock_enabled():
        result = _mock_result("stake_transfer", wallet_name=wallet_name, dest=dest_wallet_or_coldkey, netuid=netuid, amount=amount)
    else:
        result = st.stake_transfer_exec(
        wallet_name=wallet_name,
        wallet_hotkey=wallet_hotkey,
        dest_wallet_or_coldkey=dest_wallet_or_coldkey,
        netuid=netuid,
        amount=amount,
        min_slippage_pct=min_slippage_pct,
        slippage_flag=slippage_flag,
        auto_confirm=auto_confirm,
        extra_args=extra_args,
    )
    # Log trade (best-effort)
    try:
        from tools.tools_portfolio_db import log_trade
        status = 'success' if (result or {}).get('returncode', 1) == 0 else 'failed'
        log_trade(
            wallet_name=wallet_name,
            action='stake_transfer',
            status=status,
            netuid_from=netuid,
            amount=str(amount),
            unit='TAO',
            stdout=(result or {}).get('stdout'),
            stderr=(result or {}).get('stderr'),
        )
    except Exception:
        pass
    return result


@_lc_tool
@log_tool_wrapper("btcli_stake_move")
def btcli_stake_move(
    wallet_name: str,
    origin_netuid: int,
    dest_netuid: int,
    amount: str,
    wallet_hotkey: Optional[str] = None,
    origin_hotkey: Optional[str] = None,
    dest_hotkey: Optional[str] = None,
    min_slippage_pct: Optional[float] = None,
    slippage_flag: Optional[str] = None,
    auto_confirm: bool = True,
    extra_args: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Non-interactive stake move between validators/subnets. Args: wallet_name, origin_netuid, dest_netuid, amount."""
    # Normalize placeholders and fill defaults
    if not wallet_name or str(wallet_name).strip() in {"", "your_wallet_name", "YOUR_WALLET_NAME", "my_wallet"}:
        from config.config import get_default_wallet_config
        cfg = get_default_wallet_config()
        wallet_name = cfg.get('default_wallet_name')
        if not wallet_hotkey:
            wallet_hotkey = cfg.get('default_wallet_hotkey')
    if _mock_enabled():
        result = _mock_result("stake_move", wallet_name=wallet_name, origin_netuid=origin_netuid, dest_netuid=dest_netuid, amount=amount)
    else:
        result = st.stake_move_exec(
        wallet_name=wallet_name,
        wallet_hotkey=wallet_hotkey,
        origin_netuid=origin_netuid,
        dest_netuid=dest_netuid,
        origin_hotkey=origin_hotkey,
        dest_hotkey=dest_hotkey,
        amount=amount,
        min_slippage_pct=min_slippage_pct,
        slippage_flag=slippage_flag,
        auto_confirm=auto_confirm,
        extra_args=extra_args,
    )
    try:
        from tools.tools_portfolio_db import log_trade
        status = 'success' if (result or {}).get('returncode', 1) == 0 else 'failed'
        log_trade(
            wallet_name=wallet_name,
            action='stake_move',
            status=status,
            netuid_from=origin_netuid,
            netuid_to=dest_netuid,
            amount=str(amount),
            unit='TAO',
            stdout=(result or {}).get('stdout'),
            stderr=(result or {}).get('stderr'),
        )
    except Exception:
        pass
    return result


@_lc_tool
@log_tool_wrapper("btcli_stake_add")
def btcli_stake_add(
    netuid: int,
    amount: str,
    wallet_name: Optional[str] = None,
    wallet_hotkey: Optional[str] = None,
    auto_confirm: bool = True,
    extra_args: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Stake TAO to a subnet. This stakes to the subnet itself, not to a specific validator. Use this for general subnet staking. Args: netuid (subnet ID), amount (TAO to stake), optional wallet_name, wallet_hotkey."""
    # Load default config if wallet names not provided
    from config.config import get_default_wallet_config
    config = get_default_wallet_config()
    
    if not wallet_name:
        wallet_name = config.get('default_wallet_name')
    if not wallet_hotkey:
        wallet_hotkey = config.get('default_wallet_hotkey')
    
    # Merge default extra args with provided ones
    default_extra_args = config.get('default_extra_args', [])
    if extra_args:
        combined_extra_args = default_extra_args + extra_args
    else:
        combined_extra_args = default_extra_args
    
    if _mock_enabled():
        result = _mock_result("stake_add", wallet_name=wallet_name, netuid=netuid, amount=amount)
    else:
        result = st.stake_add_exec(
        wallet_name=wallet_name,
        wallet_hotkey=wallet_hotkey,
        netuid=netuid,
        dest_hotkey=None,  # No specific validator - stake to subnet
        amount=amount,
        auto_confirm=auto_confirm,
        extra_args=combined_extra_args,
    )
    try:
        from tools.tools_portfolio_db import log_trade
        status = 'success' if (result or {}).get('returncode', 1) == 0 else 'failed'
        log_trade(
            wallet_name=wallet_name,
            action='stake_add',
            status=status,
            netuid_to=netuid,
            amount=str(amount),
            unit='TAO',
            stdout=(result or {}).get('stdout'),
            stderr=(result or {}).get('stderr'),
        )
    except Exception:
        pass
    return result


@_lc_tool
@log_tool_wrapper("btcli_stake_remove")
def btcli_stake_remove(
    netuid: int,
    amount: str,
    wallet_name: Optional[str] = None,
    wallet_hotkey: Optional[str] = None,
    dest_hotkey: Optional[str] = None,
    auto_confirm: bool = True,
    extra_args: Optional[List[str]] = None,
    get_stake_info_first: bool = True,
) -> Dict[str, Any]:
    """Remove/unstake from a subnet using ALPHA amounts (not TAO). The amount should be in alpha (ᚦ) as shown in stake list. Args: netuid (subnet ID), amount (alpha amount to unstake), optional wallet_name, wallet_hotkey, dest_hotkey, get_stake_info_first (shows current stakes before removal)."""
    # Load default config if wallet names not provided
    from config.config import get_default_wallet_config
    config = get_default_wallet_config()
    
    if not wallet_name:
        wallet_name = config.get('default_wallet_name')
    if not wallet_hotkey:
        wallet_hotkey = config.get('default_wallet_hotkey')
    
    # Merge default extra args with provided ones
    default_extra_args = config.get('default_extra_args', [])
    if extra_args:
        combined_extra_args = default_extra_args + extra_args
    else:
        combined_extra_args = default_extra_args
    
    if _mock_enabled():
        result = _mock_result("stake_remove", wallet_name=wallet_name, netuid=netuid, amount=amount)
    else:
        result = st.stake_remove_exec(
        wallet_name=wallet_name,
        wallet_hotkey=wallet_hotkey,
        netuid=netuid,
        dest_hotkey=dest_hotkey,
        amount=amount,
        auto_confirm=auto_confirm,
        extra_args=combined_extra_args,
        get_stake_info_first=get_stake_info_first,
    )
    try:
        from tools.tools_portfolio_db import log_trade
        status = 'success' if (result or {}).get('returncode', 1) == 0 else 'failed'
        log_trade(
            wallet_name=wallet_name,
            action='stake_remove',
            status=status,
            netuid_from=netuid,
            amount=str(amount),
            unit='ALPHA',
            stdout=(result or {}).get('stdout'),
            stderr=(result or {}).get('stderr'),
        )
    except Exception:
        pass
    return result
