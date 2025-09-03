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

from . import subnetTools as st
from logs.logger import log_tool_call

def log_tool_wrapper(tool_name: str):
    """Decorator to log tool calls with error handling."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            try:
                result = func(*args, **kwargs)
                log_tool_call(tool_name, kwargs, result, success=True)
                return result
            except Exception as e:
                log_tool_call(tool_name, kwargs, None, success=False, error=str(e))
                raise
        return wrapper
    return decorator


@_lc_tool
@log_tool_wrapper("fetch_subnets_live")
def fetch_subnets_live() -> List[Dict[str, Any]]:
    """Get live data for all subnets including prices, reserves, and block info."""
    raw_data = st.fetch_subnets_live()
    return [st.normalize_subnet_live_row(row) for row in raw_data]


@_lc_tool
@log_tool_wrapper("fetch_subnet_pool_history")
def fetch_subnet_pool_history(
    netuid: int,
    limit: int = 200,
    before_block: Optional[int] = None
) -> List[Dict[str, Any]]:
    """Get historical pool data for a specific subnet. Args: netuid (subnet ID), limit (max records), before_block (optional block number)."""
    raw_data = st.fetch_subnet_pool_history(netuid=netuid, limit=limit, before_block=before_block)
    return [st.normalize_subnet_hist_row(row) for row in raw_data]


@_lc_tool
@log_tool_wrapper("fetch_subnet_ohlc")
def fetch_subnet_ohlc(
    netuid: int,
    start_unix: int,
    end_unix: int,
    res: str = "60"
) -> Dict[str, Any]:
    """Get OHLC candlestick data for a subnet. Args: netuid (subnet ID), start_unix (start timestamp), end_unix (end timestamp), res (resolution in seconds, default '60')."""
    try:
        ohlc_data, symbol = st.fetch_subnet_ohlc(netuid=netuid, start_unix=start_unix, end_unix=end_unix, res=res)
        
        if ohlc_data.get("s") == "ok":
            # Convert UDF format to normalized rows
            times = ohlc_data.get("t", [])
            opens = ohlc_data.get("o", [])
            highs = ohlc_data.get("h", [])
            lows = ohlc_data.get("l", [])
            closes = ohlc_data.get("c", [])
            volumes = ohlc_data.get("v", [])
            
            rows = []
            for i in range(len(times)):
                row = st.normalize_subnet_ohlc_row(
                    netuid, symbol, times[i], opens[i], highs[i], lows[i], closes[i], volumes[i] if i < len(volumes) else None
                )
                rows.append(row)
            
            return {
                "success": True,
                "symbol": symbol,
                "netuid": netuid,
                "candles": rows,
                "count": len(rows),
                "message": f"Retrieved {len(rows)} OHLC candles for subnet {netuid}"
            }
        else:
            return {
                "success": False,
                "symbol": symbol,
                "netuid": netuid,
                "status": ohlc_data.get("s"),
                "message": f"No OHLC data available for subnet {netuid} in the specified time range"
            }
    except Exception as e:
        return {
            "success": False,
            "netuid": netuid,
            "error": str(e),
            "message": f"Failed to fetch OHLC data for subnet {netuid}: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("save_subnet_pool_history_csv")
def save_subnet_pool_history_csv(
    netuid: int,
    filename: str,
    per_page: int = 200,
    max_pages: int = 50,
    start_before_block: Optional[int] = None,
    per_call_delay: float = 0.25,
) -> Dict[str, Any]:
    """Save subnet pool history to CSV file in data/subnetPoolHistPaged/. Args: netuid, filename, per_page, max_pages, start_before_block, per_call_delay."""
    try:
        rows_written = st.fetch_subnet_pool_history_paged_to_csv(
            subnet_id=netuid,
            path=filename,
            per_page=per_page,
            max_pages=max_pages,
            start_before_block=start_before_block,
            per_call_delay=per_call_delay,
        )
        return {
            "success": True,
            "rows_written": rows_written,
            "file_path": f"data/subnetPoolHistPaged/{filename}",
            "netuid": netuid,
            "message": f"Successfully saved {rows_written} rows of subnet {netuid} pool history to data/subnetPoolHistPaged/{filename}"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "file_path": f"data/subnetPoolHistPaged/{filename}",
            "netuid": netuid,
            "message": f"Failed to save subnet {netuid} pool history: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("save_subnet_ohlc_csv")
def save_subnet_ohlc_csv(
    netuid: int,
    filename: str,
    start_unix: int,
    end_unix: int,
    res: str = "60",
    window_seconds: int = 7 * 24 * 3600,
) -> Dict[str, Any]:
    """Save subnet OHLC data to CSV file in data/subnetOHLC/. Args: netuid, filename, start_unix, end_unix, res (resolution), window_seconds."""
    try:
        rows_written = st.fetch_subnet_ohlc_windowed_to_csv(
            netuid=netuid,
            start_unix=start_unix,
            end_unix=end_unix,
            res=res,
            window_seconds=window_seconds,
            out_name=filename,
        )
        return {
            "success": True,
            "rows_written": rows_written,
            "file_path": f"data/subnetOHLC/{filename}",
            "netuid": netuid,
            "resolution": res,
            "message": f"Successfully saved {rows_written} rows of subnet {netuid} OHLC data (resolution {res}s) to data/subnetOHLC/{filename}"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "file_path": f"data/subnetOHLC/{filename}",
            "netuid": netuid,
            "resolution": res,
            "message": f"Failed to save subnet {netuid} OHLC data: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("save_subnets_live_snapshot")
def save_subnets_live_snapshot(filename: str) -> Dict[str, Any]:
    """Save current live snapshot of all subnets to CSV file in data/subnetsCurrent/. Args: filename."""
    try:
        rows_written = st.write_subnets_live_snapshot(csv_path=filename)
        return {
            "success": True,
            "rows_written": rows_written,
            "file_path": f"data/subnetsCurrent/{filename}",
            "message": f"Successfully saved live snapshot of {rows_written} subnets to data/subnetsCurrent/{filename}"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "file_path": f"data/subnetsCurrent/{filename}",
            "message": f"Failed to save live subnets snapshot: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("calculate_stake_quote")
def calculate_stake_quote(
    tao_amount: float,
    tao_reserve: float,
    alpha_reserve: float,
    fee: float = 0.0
) -> Dict[str, Any]:
    """Calculate expected alpha output and slippage for staking TAO. Args: tao_amount, tao_reserve, alpha_reserve, fee (default 0.0)."""
    try:
        alpha_out, slippage_pct = st.quote_from_reserves_stake(
            tao_in=tao_amount,
            T=tao_reserve,
            A=alpha_reserve,
            fee=fee
        )
        return {
            "success": True,
            "tao_input": tao_amount,
            "alpha_output": alpha_out,
            "slippage_percent": slippage_pct * 100,
            "tao_reserve": tao_reserve,
            "alpha_reserve": alpha_reserve,
            "fee": fee,
            "message": f"Staking {tao_amount} TAO would yield {alpha_out:.6f} alpha with {slippage_pct*100:.2f}% slippage"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to calculate stake quote: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("calculate_unstake_quote")
def calculate_unstake_quote(
    alpha_amount: float,
    tao_reserve: float,
    alpha_reserve: float,
    fee: float = 0.0
) -> Dict[str, Any]:
    """Calculate expected TAO output and slippage for unstaking alpha. Args: alpha_amount, tao_reserve, alpha_reserve, fee (default 0.0)."""
    try:
        tao_out, slippage_pct = st.quote_from_reserves_unstake(
            alpha_in=alpha_amount,
            T=tao_reserve,
            A=alpha_reserve,
            fee=fee
        )
        return {
            "success": True,
            "alpha_input": alpha_amount,
            "tao_output": tao_out,
            "slippage_percent": slippage_pct * 100,
            "tao_reserve": tao_reserve,
            "alpha_reserve": alpha_reserve,
            "fee": fee,
            "message": f"Unstaking {alpha_amount} alpha would yield {tao_out:.6f} TAO with {slippage_pct*100:.2f}% slippage"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to calculate unstake quote: {str(e)}"
        }
