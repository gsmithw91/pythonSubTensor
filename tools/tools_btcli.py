from __future__ import annotations

from typing import Optional, Dict, Any, List
from functools import wraps

# Optional LangChain tool decorator support; fall back to plain functions.
try:
    from langchain_core.tools import tool as _lc_tool
except Exception:  # pragma: no cover - optional
    def _lc_tool(fn=None, *, return_direct: bool = False):  # type: ignore
        if fn is None:
            def wrapper(f):
                return f
            return wrapper
        return fn

from . import stakeTools as st
from logs.logger import log_tool_call, log_stake_operation

def log_tool_wrapper(tool_name: str):
    """Decorator to log tool calls with error handling."""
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
                        result=result
                    )
                
                return result
            except Exception as e:
                log_tool_call(tool_name, kwargs, None, success=False, error=str(e))
                raise
        return wrapper
    return decorator


@_lc_tool
@log_tool_wrapper("btcli_wallet_balance")
def btcli_wallet_balance(wallet_name: Optional[str] = None) -> Dict[str, Any]:
    """Get wallet balance parsed as JSON-like dict. Args: wallet_name (optional)."""
    return st.wallet_balance_json(wallet_name=wallet_name)


@_lc_tool
@log_tool_wrapper("btcli_subnet_list")
def btcli_subnet_list() -> Dict[str, Any]:
    """List subnets/currency reserves parsed into dicts."""
    return st.subnet_list_json()


@_lc_tool
@log_tool_wrapper("btcli_subnet_show")
def btcli_subnet_show(netuid: int) -> Dict[str, Any]:
    """Show a subnet's validator table as dicts. Args: netuid (int)."""
    return st.subnet_show_json(netuid)


@_lc_tool
@log_tool_wrapper("btcli_stake_list")
def btcli_stake_list(wallet_name: Optional[str] = None) -> Dict[str, Any]:
    """List current stakes showing both TAO values and alpha amounts. For removal, use the alpha amounts shown. Args: wallet_name (optional)."""
    # Load default config if wallet name not provided
    from config.config import get_default_wallet_config
    config = get_default_wallet_config()
    
    if not wallet_name:
        wallet_name = config.get('default_wallet_name')
    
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
    
    return stake_data


@_lc_tool
@log_tool_wrapper("btcli_stake_add")
def btcli_stake_add(
    netuids: Optional[str] = None,
    amount: Optional[str] = None,
    wallet_name: Optional[str] = None,
    wallet_hotkey: Optional[str] = None,
    netuid: Optional[int] = None,
    dest_hotkey: Optional[str] = None,
    auto_confirm: bool = True,
    extra_args: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Non-interactive stake add when possible. Prefer providing amount and either netuid or netuids.
    Optional: wallet_name, wallet_hotkey, dest_hotkey, auto_confirm.
    Returns {'returncode', 'stdout', 'stderr'}."""
    return st.stake_add_exec(
        wallet_name=wallet_name,
        wallet_hotkey=wallet_hotkey,
        netuid=netuid,
        dest_hotkey=dest_hotkey,
        netuids_csv=netuids,
        amount=amount,
        auto_confirm=auto_confirm,
        extra_args=extra_args,
    )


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
    return st.stake_transfer_exec(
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
    return st.stake_move_exec(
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
    
    return st.stake_add_exec(
        wallet_name=wallet_name,
        wallet_hotkey=wallet_hotkey,
        netuid=netuid,
        dest_hotkey=None,  # No specific validator - stake to subnet
        amount=amount,
        auto_confirm=auto_confirm,
        extra_args=combined_extra_args,
    )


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
    
    return st.stake_remove_exec(
        wallet_name=wallet_name,
        wallet_hotkey=wallet_hotkey,
        netuid=netuid,
        dest_hotkey=dest_hotkey,
        amount=amount,
        auto_confirm=auto_confirm,
        extra_args=combined_extra_args,
        get_stake_info_first=get_stake_info_first,
    )


