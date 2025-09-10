from __future__ import annotations

from typing import Optional, Dict, Any, List
from functools import wraps

# LangChain tool decorator with safe fallback.
try:
    from langchain_core.tools import tool as _lc_tool  # type: ignore
except Exception:  # pragma: no cover - optional
    def _lc_tool(fn=None, **kwargs):  # type: ignore
        if fn is None:
            def wrapper(f):
                return f
            return wrapper
        return fn

from . import subnetTools as st
from logs.logger import log_tool_call
from config.logging_config import get_logger
logger = get_logger(__name__, extra={"service":"subnet"})
from utils import get_api_metrics, set_api_rate_limits
import time as _time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from tools.api_rate_manager import retry

"""
Subnet Tools - Comprehensive subnet data collection and management toolkit providing live subnet data fetching, historical data retrieval, OHLC candlestick data, TAO price information, and CSV export capabilities. Integrates with TAO stats API for real-time market data and supports multi-subnet operations with rate limiting and concurrent processing.

Core Functions:
- fetch_subnets_live
- fetch_subnet_pool_history
- fetch_subnet_pool_history_paged
- fetch_tao_price_history
- fetch_subnet_ohlc
- fetch_tao_ohlc
- get_stake_unstake_quotes
- save_subnets_live_snapshot
- save_subnet_pool_history_csv
- save_subnet_ohlc_csv
- save_tao_history_csv
- save_tao_ohlc_csv
- get_api_configuration
- get_api_performance_metrics

LangChain Tools:
- fetch_subnets_live()
- fetch_subnet_pool_history()
- fetch_subnet_pool_history_paged()
- fetch_tao_price_history()
- fetch_subnet_ohlc()
- fetch_tao_ohlc()
- get_stake_unstake_quotes()
- save_subnets_live_snapshot()
- save_subnet_pool_history_csv()
- save_subnet_ohlc_csv()
- save_tao_history_csv()
- save_tao_ohlc_csv()
- get_api_configuration()
- get_api_performance_metrics()

Type: Core
Status: Production
Priority: High
Used by: subnet_data_agent, analysis_agent, strategy_agent, orchestrator_agent


Documentation: tools_subnet.md
"""
# Function Documentation Guidelines:
# - Clear parameter descriptions with subnet ID formats and date ranges
# - Return value specifications with data structure schemas
# - Usage examples for common data collection scenarios
# - Error handling for API failures and network issues
# - Rate limiting considerations and retry logic
# - CSV export format specifications
# - Performance optimization for large data requests

# Function Documentation Guidelines:
# - Clear parameter descriptions with subnet ID formats and date ranges
# - Return value specifications with data structure schemas
# - Usage examples for common data collection scenarios
# - Error handling for API failures and network issues
# - Rate limiting considerations and retry logic
# - CSV export format specifications
# - Performance optimization for large data requests

# Function Documentation Guidelines:
# - Clear parameter descriptions with subnet ID formats and date ranges
# - Return value specifications with data structure schemas
# - Usage examples for common data collection scenarios
# - Error handling for API failures and network issues
# - Rate limiting considerations and retry logic
# - CSV export format specifications
# - Performance optimization for large data requests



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
@retry(max_retries=3, base_delay=0.5, max_delay=3)
def fetch_subnets_live() -> List[Dict[str, Any]]:
    """Get live data for all subnets including prices, reserves, and block info."""
    raw_data = st.fetch_subnets_live()
    return [st.normalize_subnet_live_row(row) for row in raw_data]


@_lc_tool
@log_tool_wrapper("fetch_subnet_pool_history")
@retry(max_retries=3, base_delay=0.5, max_delay=3)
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
@retry(max_retries=3, base_delay=0.5, max_delay=3)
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
    per_call_delay: float = 0.0,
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
            "netuid": netuid,
            "message": f"Failed to save subnet {netuid} pool history: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("fetch_subnet_ohlc_last_hours")
def fetch_subnet_ohlc_last_hours(
    netuid: int,
    hours_from_end: int,
    res: str = "1h",
    window_seconds: int = 7 * 24 * 3600,
) -> Dict[str, Any]:
    """Get subnet OHLC for the last N hours. Args: netuid, hours_from_end, res ('1m','5m','15m','30m','1h','4h','1d' or minutes), window_seconds."""
    try:
        end_unix = int(_time.time())
        start_unix = end_unix - int(hours_from_end) * 3600
        merged = st.fetch_subnet_ohlc_windowed(
            netuid=netuid,
            start_unix=start_unix,
            end_unix=end_unix,
            res=res,
            window_seconds=window_seconds,
        )
        if merged.get("s") == "ok" and merged.get("t"):
            T, O, H, L, C = (
                merged.get("t", []),
                merged.get("o", []),
                merged.get("h", []),
                merged.get("l", []),
                merged.get("c", []),
            )
            V = merged.get("v", []) or [None] * len(T)
            rows = [
                st.normalize_subnet_ohlc_row(netuid, f"SUB-{int(netuid)}", T[i], O[i], H[i], L[i], C[i], V[i])
                for i in range(len(T))
            ]
            return {
                "success": True,
                "netuid": netuid,
                "resolution": res,
                "candles": rows,
                "count": len(rows),
                "message": f"Retrieved {len(rows)} OHLC candles for subnet {netuid} over last {hours_from_end}h",
            }
        else:
            return {
                "success": True,
                "netuid": netuid,
                "resolution": res,
                "candles": [],
                "count": 0,
                "message": f"No OHLC data for subnet {netuid} over last {hours_from_end}h",
            }
    except Exception as e:
        return {"success": False, "error": str(e), "message": str(e)}


@_lc_tool
@log_tool_wrapper("save_subnet_ohlc_last_hours_csv")
def save_subnet_ohlc_last_hours_csv(
    netuid: int,
    filename: str,
    hours_from_end: int,
    res: str = "1h",
    window_seconds: int = 7 * 24 * 3600,
) -> Dict[str, Any]:
    """Save subnet OHLC for last N hours to data/subnetOHLC/. Args: netuid, filename, hours_from_end, res, window_seconds."""
    try:
        # Standardize filename if blank
        if not filename or not str(filename).strip():
            from tools.file_naming import subnet_ohlc_filename
            filename = subnet_ohlc_filename(netuid=netuid, res=res, hours_from_end=hours_from_end)
        end_unix = int(_time.time())
        start_unix = end_unix - int(hours_from_end) * 3600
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
            "message": f"Saved {rows_written} rows of subnet {netuid} OHLC ({res}) for last {hours_from_end}h to data/subnetOHLC/{filename}",
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "netuid": netuid,
            "message": f"Failed to save subnet {netuid} OHLC data: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("save_multi_subnet_ohlc_last_hours_csv")
def save_multi_subnet_ohlc_last_hours_csv(
    netuids: List[int],
    hours_from_end: int,
    res: str = "1h",
    filename_template: Optional[str] = None,
    parallelism: int = 4,
    window_seconds: int = 7 * 24 * 3600,
) -> Dict[str, Any]:
    """Save OHLC for many subnets concurrently (rate-limited globally).

    Args:
      - netuids: list of subnet IDs
      - hours_from_end: trailing window size in hours
      - res: interval token ('1m','5m','15m','30m','1h','4h','1d' or numeric)
      - filename_template: e.g., 'subnet_{netuid}_ohlc_{res}_{hours}h_{ts}.csv' (must include '{netuid}')
      - parallelism: number of worker threads
      - window_seconds: chunk size for windowed fetch

    Writes to data/subnetOHLC/<filename> for each subnet and returns a summary.
    """
    try:
        end_unix = int(_time.time())
        start_unix = end_unix - int(hours_from_end) * 3600
        ts = datetime.now(tz=timezone.utc).strftime("%Y%m%d_%H%M")

        from tools.file_naming import subnet_ohlc_filename
        def _fname(n: int) -> str:
            if filename_template and "{netuid}" in filename_template:
                return filename_template.format(netuid=int(n), res=res, hours=hours_from_end, ts=ts)
            return subnet_ohlc_filename(int(n), res, hours_from_end, ts)

        results: List[Dict[str, Any]] = []
        failures: List[Dict[str, Any]] = []

        workers = max(1, int(parallelism))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            fut_map = {
                pool.submit(
                    st.fetch_subnet_ohlc_windowed_to_csv,
                    int(n),
                    start_unix,
                    end_unix,
                    res,
                    window_seconds,
                    _fname(int(n)),
                ): int(n)
                for n in netuids
            }
            for fut in as_completed(fut_map):
                n = fut_map[fut]
                try:
                    rows = fut.result()
                    results.append(
                        {
                            "netuid": n,
                            "rows_written": rows,
                            "file_path": f"data/subnetOHLC/{_fname(n)}",
                        }
                    )
                except Exception as e:
                    failures.append({"netuid": n, "error": str(e)})

        return {
            "success": len(failures) == 0,
            "total": len(netuids),
            "completed": len(results),
            "failed": failures,
            "results": results,
            "message": f"Saved OHLC for {len(results)}/{len(netuids)} subnets (res={res}, last {hours_from_end}h)",
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
@log_tool_wrapper("save_multi_subnet_pool_history_csv")
def save_multi_subnet_pool_history_csv(
    netuids: List[int],
    per_page: int = 200,
    max_pages: int = 50,
    start_before_block: Optional[int] = None,
    resolve_latest: bool = False,
    filename_template: Optional[str] = None,
    parallelism: int = 4,
    per_call_delay: float = 0.0,
) -> Dict[str, Any]:
    """Save pool history for many subnets concurrently. One CSV per subnet.

    Args:
      - netuids: list of subnet IDs
      - per_page, max_pages: paging controls (API cap usually 200)
      - start_before_block: cursor; if None and resolve_latest=True, will fetch latest block per subnet
      - resolve_latest: if True, seed each subnet with its current block head from live snapshot
      - filename_template: e.g., 'subnet_{netuid}_pool_hist_{ts}.csv'
      - parallelism: worker threads
      - per_call_delay: inter-page delay (default 0; token bucket enforces QPS)
    """
    try:
        ts = datetime.now(tz=timezone.utc).strftime("%Y%m%d_%H%M")

        from tools.file_naming import subnet_pool_history_filename
        def _fname(n: int) -> str:
            if filename_template and "{netuid}" in filename_template:
                return filename_template.format(netuid=int(n), ts=ts)
            return subnet_pool_history_filename(int(n), ts)

        # Optionally resolve latest block per subnet to start from
        latest_by_netuid: Dict[int, Optional[int]] = {}
        if start_before_block is None and resolve_latest:
            try:
                live_rows = st.fetch_subnets_live()
                for r in live_rows:
                    try:
                        n = int(r.get("netuid"))
                        b = int(r.get("block_number")) if r.get("block_number") is not None else None
                        latest_by_netuid[n] = b
                    except Exception:
                        continue
            except Exception:
                # Fallback if live fetch fails
                latest_by_netuid = {int(n): None for n in netuids}

        results: List[Dict[str, Any]] = []
        failures: List[Dict[str, Any]] = []

        workers = max(1, int(parallelism))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            fut_map = {}
            for n in netuids:
                start_block = start_before_block
                if start_block is None and resolve_latest:
                    start_block = latest_by_netuid.get(int(n))
                fut = pool.submit(
                    st.fetch_subnet_pool_history_paged_to_csv,
                    int(n),
                    _fname(int(n)),
                    per_page,
                    max_pages,
                    start_block,
                    per_call_delay,
                )
                fut_map[fut] = int(n)

            for fut in as_completed(fut_map):
                n = fut_map[fut]
                try:
                    rows = fut.result()
                    results.append(
                        {
                            "netuid": n,
                            "rows_written": rows,
                            "file_path": f"data/subnetPoolHistPaged/{_fname(n)}",
                        }
                    )
                except Exception as e:
                    failures.append({"netuid": n, "error": str(e)})

        return {
            "success": len(failures) == 0,
            "total": len(netuids),
            "completed": len(results),
            "failed": failures,
            "results": results,
            "message": f"Saved pool history for {len(results)}/{len(netuids)} subnets",
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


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
def get_api_rate_metrics(reset: bool = False) -> Dict[str, Any]:
    """Return aggregate API request metrics (requests, retries, 429s, status counts). Args: reset (bool)."""
    try:
        return {"success": True, "metrics": get_api_metrics(reset=reset)}
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
def configure_api_rate_limits(max_qps: float = 2.0, burst: int = 5) -> Dict[str, Any]:
    """Configure client-side API rate limiter. Args: max_qps (float), burst (int)."""
    try:
        set_api_rate_limits(max_qps, burst)
        return {"success": True, "qps": max_qps, "burst": burst}
    except Exception as e:
        return {"success": False, "error": str(e)}


@_lc_tool
def probe_api_limits(
    sample_n: int = 10,
    probe: str = "subnets_live"
) -> Dict[str, Any]:
    """Run a short burst of API calls to observe retries/429s. Args: sample_n, probe ('subnets_live' or 'subnet_hist')."""
    try:
        import time as _t
        # reset metrics using underlying utils, not tool wrapper
        get_api_metrics(reset=True)
        start = _t.time()
        calls = max(1, int(sample_n))
        if probe == "subnets_live":
            for _ in range(calls):
                # Handle LangChain tool wrapper if present
                if hasattr(fetch_subnets_live, "invoke"):
                    fetch_subnets_live.invoke({})  # type: ignore[attr-defined]
                else:
                    fetch_subnets_live()  # type: ignore[misc]
        else:
            # default to a small subnet id and tiny limit
            for _ in range(calls):
                if hasattr(fetch_subnet_pool_history, "invoke"):
                    fetch_subnet_pool_history.invoke({"netuid": 82, "limit": 50})  # type: ignore[attr-defined]
                else:
                    fetch_subnet_pool_history(netuid=82, limit=50)  # type: ignore[misc]
        duration = _t.time() - start
        # read metrics directly
        metrics = get_api_metrics(reset=False)
        return {"success": True, "duration_sec": round(duration, 2), "metrics": metrics}
    except Exception as e:
        return {"success": False, "error": str(e)}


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


@log_tool_wrapper("save_all_subnets_ohlc_data_async")
def save_all_subnets_ohlc_data_async(
    hours_from_end: int = 1,
    res: str = "1m",
    max_subnet_id: int = 128,
    filename_prefix: str = "all_subnets",
    batch_size: int = 20,
    per_call_delay: float = 0.1,
    enable_retry_logic: bool = True
) -> Dict[str, Any]:
    """
    Start OHLC data collection for all subnets as a background task.
    Returns immediately with task ID for tracking progress.
    
    Args:
        hours_from_end: Number of hours of historical data to collect (default: 1)
        res: Resolution - "1m", "5m", "15m", "1h", "1d" (default: "1m")
        max_subnet_id: Maximum subnet ID to collect (default: 128)
        filename_prefix: Prefix for output files (default: "all_subnets")
        batch_size: Number of subnets to process concurrently (default: 20)
        per_call_delay: Delay between API calls in seconds (default: 0.1)
        enable_retry_logic: Enable intelligent retry for failed API calls (default: True)
    
    Returns:
        Dict with task_id for tracking the background operation
    """
    from tools.background_task_manager import run_background_task
    
    # Start the actual collection as a background task
    task_id = run_background_task(
        task_function=_save_all_subnets_ohlc_data_sync,
        task_kwargs={
            "hours_from_end": hours_from_end,
            "res": res,
            "max_subnet_id": max_subnet_id,
            "filename_prefix": filename_prefix,
            "batch_size": batch_size,
            "per_call_delay": per_call_delay,
            "enable_retry_logic": enable_retry_logic
        },
        task_name="ohlc_data_collection",
        task_description=f"Collecting OHLC data for {max_subnet_id} subnets ({res} resolution, {hours_from_end}h)"
    )
    
    return {
        "success": True,
        "task_id": task_id,
        "status": "started",
        "message": f"OHLC data collection started in background (Task ID: {task_id}). Use /task_status {task_id} to check progress.",
        "parameters": {
            "subnets": max_subnet_id,
            "resolution": res,
            "hours": hours_from_end,
            "batch_size": batch_size
        }
    }

@log_tool_wrapper("save_all_subnets_ohlc_data")
def save_all_subnets_ohlc_data(
    hours_from_end: int = 1,
    res: str = "1m",
    max_subnet_id: int = 128,
    filename_prefix: str = "all_subnets",
    batch_size: int = 20,
    per_call_delay: float = 0.1,
    enable_retry_logic: bool = True
) -> Dict[str, Any]:
    """
    Automatically collect OHLC data for all subnets (1-128) with configurable frequency and duration.
    This function now starts the collection as a background task to prevent blocking.
    
    Args:
        hours_from_end: Number of hours of historical data to collect (default: 1)
        res: Resolution - "1m", "5m", "15m", "1h", "1d" (default: "1m")
        max_subnet_id: Maximum subnet ID to collect (default: 128)
        filename_prefix: Prefix for output files (default: "all_subnets")
        batch_size: Number of subnets to process concurrently (default: 20)
        per_call_delay: Delay between API calls in seconds (default: 0.1)
        enable_retry_logic: Enable intelligent retry for failed API calls (default: True)
    
    Returns:
        Dict with task_id for tracking the background operation
    """
    # Use the async version by default to prevent blocking
    return save_all_subnets_ohlc_data_async(
        hours_from_end=hours_from_end,
        res=res,
        max_subnet_id=max_subnet_id,
        filename_prefix=filename_prefix,
        batch_size=batch_size,
        per_call_delay=per_call_delay,
        enable_retry_logic=enable_retry_logic
    )

def _save_all_subnets_ohlc_data_sync(
    hours_from_end: int = 1,
    res: str = "1m",
    max_subnet_id: int = 128,
    filename_prefix: str = "all_subnets",
    batch_size: int = 20,
    per_call_delay: float = 0.1,
    enable_retry_logic: bool = True
) -> Dict[str, Any]:
    """
    Synchronous version of OHLC data collection - used by background task manager.
    This is the actual implementation that runs in the background.
    """
    try:
        import concurrent.futures
        import time as _time
        from datetime import datetime
        
        # Import rate manager if retry logic is enabled
        if enable_retry_logic:
            from tools.api_rate_manager import rate_manager
        
        start_time = _time.time()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M")
        
        # Calculate time range
        end_unix = int(_time.time())
        start_unix = end_unix - (hours_from_end * 3600)
        
        successful_subnets = []
        failed_subnets = []
        total_rows = 0
        file_paths = []
        
        def process_subnet_batch(subnet_ids):
            """Process a batch of subnets concurrently with rate limiting"""
            batch_results = []
            
            def fetch_with_retry(subnet_id):
                """Fetch subnet data with retry logic"""
                max_retries = 3
                retry_count = 0
                
                while retry_count < max_retries:
                    try:
                        # Check rate limits if enabled
                        if enable_retry_logic:
                            limits_status = rate_manager.check_rate_limits()
                            if not limits_status["can_proceed"]:
                                logger.info(f"Rate limit hit for subnet {subnet_id}, waiting {limits_status['wait_time']:.1f}s")
                                _time.sleep(limits_status["wait_time"])
                            
                            # Apply subnet-specific delay based on failure history
                            subnet_delay = rate_manager.get_subnet_delay(subnet_id)
                            if rate_manager.is_subnet_problematic(subnet_id):
                                logger.info(f"Subnet {subnet_id} is problematic, using extended delay: {subnet_delay:.1f}s")
                            _time.sleep(subnet_delay)
                        
                        # Make API call
                        start_call_time = _time.time()
                        rows_written = st.fetch_subnet_ohlc_windowed_to_csv(
                            netuid=subnet_id,
                            start_unix=start_unix,
                            end_unix=end_unix,
                            res=res,
                            window_seconds=hours_from_end * 3600,
                            out_name=f"{filename_prefix}_subnet_{subnet_id}_ohlc_{res}_{hours_from_end}h_{timestamp}.csv"
                        )
                        
                        call_time = _time.time() - start_call_time
                        
                        # Record successful request
                        if enable_retry_logic:
                            rate_manager.record_request("subnet_ohlc", subnet_id, True, call_time, retry_count=retry_count)
                        
                        if rows_written > 0:
                            return {
                                "subnet_id": subnet_id,
                                "rows": rows_written,
                                "success": True,
                                "retry_count": retry_count,
                                "file_path": f"data/subnetOHLC/{filename_prefix}_subnet_{subnet_id}_ohlc_{res}_{hours_from_end}h_{timestamp}.csv"
                            }
                        else:
                            return {
                                "subnet_id": subnet_id,
                                "rows": 0,
                                "success": False,
                                "retry_count": retry_count,
                                "error": "No data returned"
                            }
                    
                    except Exception as e:
                        error_msg = str(e)
                        call_time = _time.time() - start_call_time if 'start_call_time' in locals() else 0
                        
                        # Record failed request
                        if enable_retry_logic:
                            rate_manager.record_request("subnet_ohlc", subnet_id, False, call_time, error_msg, retry_count)
                        
                        # Check if it's a rate limit error
                        if "rate limit" in error_msg.lower() or "429" in error_msg or "too many requests" in error_msg.lower():
                            if enable_retry_logic:
                                # Add to retry queue for later processing
                                parameters = {
                                    "netuid": subnet_id,
                                    "start_unix": start_unix,
                                    "end_unix": end_unix,
                                    "res": res,
                                    "window_seconds": hours_from_end * 3600,
                                    "out_name": f"{filename_prefix}_subnet_{subnet_id}_ohlc_{res}_{hours_from_end}h_{timestamp}.csv"
                                }
                                rate_manager.add_failed_request("subnet_ohlc", subnet_id, parameters, error_msg, priority=1)
                                
                                # Wait longer for rate limit errors
                                backoff_delay = rate_manager.calculate_backoff_delay(retry_count)
                                logger.warning(f"Rate limit hit for subnet {subnet_id}, backing off {backoff_delay:.1f}s")
                                _time.sleep(backoff_delay)
                            else:
                                # Simple exponential backoff without rate manager
                                backoff_delay = min(2 ** retry_count, 60)  # Cap at 60 seconds
                                _time.sleep(backoff_delay)
                        else:
                            # For other errors, shorter retry delay
                            _time.sleep(1.0 * (retry_count + 1))
                        
                        retry_count += 1
                        
                        if retry_count >= max_retries:
                            return {
                                "subnet_id": subnet_id,
                                "rows": 0,
                                "success": False,
                                "retry_count": retry_count,
                                "error": error_msg
                            }
                
                # This shouldn't be reached, but just in case
                return {
                    "subnet_id": subnet_id,
                    "rows": 0,
                    "success": False,
                    "retry_count": max_retries,
                    "error": "Max retries exceeded"
                }
            
            with concurrent.futures.ThreadPoolExecutor(max_workers=batch_size) as executor:
                # Submit all subnet requests in the batch
                future_to_subnet = {
                    executor.submit(fetch_with_retry, subnet_id): subnet_id 
                    for subnet_id in subnet_ids
                }
                
                # Collect results
                for future in concurrent.futures.as_completed(future_to_subnet):
                    subnet_id = future_to_subnet[future]
                    try:
                        result = future.result()
                        batch_results.append(result)
                    except Exception as e:
                        batch_results.append({
                            "subnet_id": subnet_id,
                            "rows": 0,
                            "success": False,
                            "retry_count": 0,
                            "error": f"Executor error: {str(e)}"
                        })
                    
                    # Rate limiting delay between requests
                    if per_call_delay > 0:
                        _time.sleep(per_call_delay)
            
            return batch_results
        
        # Process subnets in batches
        all_subnet_ids = list(range(1, max_subnet_id + 1))
        
        for i in range(0, len(all_subnet_ids), batch_size):
            batch = all_subnet_ids[i:i + batch_size]
            batch_results = process_subnet_batch(batch)
            
            # Process batch results
            for result in batch_results:
                if result["success"]:
                    successful_subnets.append(result["subnet_id"])
                    total_rows += result["rows"]
                    file_paths.append(result["file_path"])
                else:
                    failed_subnets.append({
                        "subnet_id": result["subnet_id"],
                        "error": result.get("error", "Unknown error"),
                        "retry_count": result.get("retry_count", 0)
                    })
            
            # Progress logging with retry information
            processed_count = min(i + batch_size, len(all_subnet_ids))
            batch_success_rate = sum(1 for r in batch_results if r["success"]) / len(batch_results) * 100
            logger.info(f"Processed batch {i//batch_size + 1}: {processed_count}/{len(all_subnet_ids)} subnets ({batch_success_rate:.1f}% success rate)")
        
        execution_time = _time.time() - start_time
        
        # Get API usage stats if rate manager is enabled
        api_stats = None
        retry_queue_info = None
        if enable_retry_logic:
            api_stats = rate_manager.get_api_stats(hours=1)
            retry_queue_info = {
                "pending_retries": len(rate_manager.get_retry_requests()),
                "can_process_retries": True
            }
        
        # Create summary file
        summary_data = {
            "collection_timestamp": timestamp,
            "parameters": {
                "hours_from_end": hours_from_end,
                "resolution": res,
                "max_subnet_id": max_subnet_id,
                "batch_size": batch_size,
                "enable_retry_logic": enable_retry_logic
            },
            "results": {
                "total_subnets_requested": max_subnet_id,
                "successful_subnets": len(successful_subnets),
                "failed_subnets": len(failed_subnets),
                "total_rows_collected": total_rows,
                "execution_time_seconds": execution_time,
                "success_rate_percent": (len(successful_subnets) / max_subnet_id * 100) if max_subnet_id > 0 else 0
            },
            "successful_subnet_ids": successful_subnets,
            "failed_subnets": failed_subnets,
            "file_paths": file_paths,
            "api_stats": api_stats,
            "retry_queue_info": retry_queue_info
        }
        
        # Save summary
        import json
        summary_file = f"data/subnetOHLC/{filename_prefix}_collection_summary_{timestamp}.json"
        with open(summary_file, 'w') as f:
            json.dump(summary_data, f, indent=2)
        
        # Provide retry information in response
        retry_message = ""
        if enable_retry_logic and failed_subnets:
            pending_retries = len(rate_manager.get_retry_requests())
            retry_message = f" | {len(failed_subnets)} failed subnets added to retry queue ({pending_retries} total pending)"
        
        return {
            "success": True,
            "collection_summary": summary_data,
            "summary_file": summary_file,
            "total_files_created": len(file_paths),
            "total_rows_collected": total_rows,
            "execution_time": execution_time,
            "success_rate": (len(successful_subnets) / max_subnet_id * 100) if max_subnet_id > 0 else 0,
            "retry_info": retry_queue_info,
            "message": f"Successfully collected {res} OHLC data for {len(successful_subnets)}/{max_subnet_id} subnets ({hours_from_end}h duration, {total_rows} total rows) in {execution_time:.2f}s{retry_message}"
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to collect all-subnet OHLC data: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("save_all_subnets_live_comprehensive")
def save_all_subnets_live_comprehensive(
    filename_prefix: str = "comprehensive_market",
    include_tao_data: bool = True,
    include_performance_metrics: bool = True
) -> Dict[str, Any]:
    """
    Collect comprehensive live data for all subnets including current prices, volumes, and performance metrics.
    
    Args:
        filename_prefix: Prefix for output files (default: "comprehensive_market")
        include_tao_data: Include TAO price data (default: True)
        include_performance_metrics: Include calculated performance metrics (default: True)
    
    Returns:
        Dict with success status, file paths, and market summary
    """
    try:
        from datetime import datetime
        import time as _time
        
        start_time = _time.time()
        timestamp = datetime.now().strftime("%Y%m%d_%H%M")
        
        # Get live subnet data
        subnets_data = st.fetch_subnets_live()
        if not subnets_data:
            return {
                "success": False,
                "error": "Failed to fetch live subnet data",
                "message": "Could not retrieve current subnet information"
            }
        
        # Get TAO price data if requested
        tao_data = None
        if include_tao_data:
            tao_data = tt.fetch_TAO_live()
        
        # Process and enhance subnet data
        enhanced_data = []
        total_market_cap = 0
        total_volume_24h = 0
        
        for subnet in subnets_data:
            subnet_info = {
                "timestamp": timestamp,
                "subnet_id": subnet.get("netuid", 0),
                "name": subnet.get("name", "Unknown"),
                "price": subnet.get("price", 0),
                "volume_24h": subnet.get("volume_24h", 0),
                "price_change_24h": subnet.get("price_change_24h", 0),
                "price_change_7d": subnet.get("price_change_7d", 0),
                "market_cap": subnet.get("market_cap", 0),
                "liquidity": subnet.get("liquidity", 0),
                "alpha_price": subnet.get("alpha_price", 0),
                "total_staked": subnet.get("total_staked", 0)
            }
            
            # Add performance metrics if requested
            if include_performance_metrics:
                price = subnet_info["price"]
                volume = subnet_info["volume_24h"]
                market_cap = subnet_info["market_cap"]
                
                subnet_info.update({
                    "volume_to_mcap_ratio": (volume / market_cap) if market_cap > 0 else 0,
                    "price_momentum_24h": subnet_info["price_change_24h"],
                    "price_momentum_7d": subnet_info["price_change_7d"],
                    "liquidity_ratio": (subnet_info["liquidity"] / market_cap) if market_cap > 0 else 0,
                    "performance_score": (
                        subnet_info["price_change_24h"] * 0.4 +
                        subnet_info["price_change_7d"] * 0.3 +
                        ((volume / market_cap) * 100 if market_cap > 0 else 0) * 0.3
                    )
                })
            
            # Add TAO correlation data if available
            if tao_data:
                subnet_info["tao_price"] = tao_data.get("price", 0)
                subnet_info["tao_change_24h"] = tao_data.get("price_change_24h", 0)
            
            enhanced_data.append(subnet_info)
            total_market_cap += subnet_info["market_cap"]
            total_volume_24h += subnet_info["volume_24h"]
        
        # Sort by performance score if calculated
        if include_performance_metrics:
            enhanced_data.sort(key=lambda x: x.get("performance_score", 0), reverse=True)
        
        # Save comprehensive CSV
        csv_filename = f"{filename_prefix}_{timestamp}.csv"
        csv_path = f"data/subnetsCurrent/{csv_filename}"
        
        if enhanced_data:
            import pandas as pd
            df = pd.DataFrame(enhanced_data)
            df.to_csv(csv_path, index=False)
            rows_written = len(df)
        else:
            rows_written = 0
        
        # Create market summary
        market_summary = {
            "collection_timestamp": timestamp,
            "total_subnets": len(enhanced_data),
            "total_market_cap": total_market_cap,
            "total_volume_24h": total_volume_24h,
            "top_performers": enhanced_data[:10] if include_performance_metrics else [],
            "market_metrics": {
                "avg_price_change_24h": sum(s.get("price_change_24h", 0) for s in enhanced_data) / len(enhanced_data) if enhanced_data else 0,
                "avg_volume_to_mcap": sum(s.get("volume_to_mcap_ratio", 0) for s in enhanced_data) / len(enhanced_data) if enhanced_data else 0,
                "total_liquidity": sum(s.get("liquidity", 0) for s in enhanced_data)
            }
        }
        
        # Save market summary
        import json
        summary_filename = f"{filename_prefix}_market_summary_{timestamp}.json"
        summary_path = f"data/subnetsCurrent/{summary_filename}"
        with open(summary_path, 'w') as f:
            json.dump(market_summary, f, indent=2)
        
        execution_time = _time.time() - start_time
        
        return {
            "success": True,
            "csv_file": csv_path,
            "summary_file": summary_path,
            "rows_written": rows_written,
            "market_summary": market_summary,
            "execution_time": execution_time,
            "message": f"Successfully collected comprehensive data for {len(enhanced_data)} subnets (Total Market Cap: ${total_market_cap:,.2f}, 24h Volume: ${total_volume_24h:,.2f}) in {execution_time:.2f}s"
        }
        
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "message": f"Failed to collect comprehensive subnet data: {str(e)}"
        }
