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

from . import taoTools as tt
from logs.logger import log_tool_call
from config.logging_config import get_logger
tao_logger = get_logger("tao_tools", extra={"service":"tao"})
import time as _time

"""
TAO Tools - TAO-specific data collection and processing toolkit providing TAO price history, OHLC data, market metrics, and price analysis functionality. Complements subnet tools by focusing specifically on TAO token data and market analysis.

Core Functions:
- fetch_tao_price_history
- fetch_tao_ohlc
- get_tao_market_metrics
- calculate_tao_returns
- export_tao_data

LangChain Tools:
- fetch_tao_price_history()
- fetch_tao_ohlc()
- get_tao_market_metrics()
- calculate_tao_returns()
- export_tao_data()

Type: Core
Status: Production
Priority: Medium
Used by: subnet_data_agent, analysis_agent, strategy_agent


Documentation: tools_tao.md
"""
# Function Documentation Guidelines:
# - Clear parameter descriptions with date ranges and timeframe options
# - Return value specifications with price data structures
# - Usage examples for market analysis scenarios
# - Error handling for API failures and data validation
# - Performance considerations for large historical datasets
# - Integration patterns with analysis tools

# Function Documentation Guidelines:
# - Clear parameter descriptions with date ranges and timeframe options
# - Return value specifications with price data structures
# - Usage examples for market analysis scenarios
# - Error handling for API failures and data validation
# - Performance considerations for large historical datasets
# - Integration patterns with analysis tools

# Function Documentation Guidelines:
# - Clear parameter descriptions with date ranges and timeframe options
# - Return value specifications with price data structures
# - Usage examples for market analysis scenarios
# - Error handling for API failures and data validation
# - Performance considerations for large historical datasets
# - Integration patterns with analysis tools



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
@log_tool_wrapper("fetch_tao_live")
def fetch_tao_live(asset: str = "tao") -> Dict[str, Any]:
    """Get current TAO price and market stats. Args: asset (default: 'tao')."""
    return tt.fetch_TAO_live(asset=asset)


@_lc_tool
@log_tool_wrapper("fetch_tao_price")
def fetch_tao_price(asset: str = "tao") -> Dict[str, Any]:
    """Get current TAO price (alias for fetch_tao_live). Args: asset (default: 'tao')."""
    return tt.fetch_TAO_live(asset=asset)


@_lc_tool
@log_tool_wrapper("fetch_tao_history")
def fetch_tao_history(
    timestamp_start: Optional[int] = None,
    timestamp_end: Optional[int] = None,
    page: int = 1,
    limit: int = 200,
    order: Optional[str] = None,
    asset: str = "tao",
) -> List[Dict[str, Any]]:
    """Get historical TAO price data with pagination. Args: timestamp_start, timestamp_end, page, limit, order, asset."""
    return tt.fetch_TAO_history(
        timestamp_start=timestamp_start,
        timestamp_end=timestamp_end,
        page=page,
        limit=limit,
        order=order,
        asset=asset,
    )


@_lc_tool
@log_tool_wrapper("fetch_tao_ohlc")
def fetch_tao_ohlc(
    period: str = "1d",
    timestamp_start: Optional[int] = None,
    timestamp_end: Optional[int] = None,
    page: int = 1,
    limit: int = 200,
    asset: str = "tao",
) -> List[Dict[str, Any]]:
    """Get TAO OHLC candlestick data. Args: period ('1h'|'1d'|'1m'), timestamp_start, timestamp_end, page, limit, asset."""
    return tt.fetch_TAO_ohlc(
        period=period,
        timestamp_start=timestamp_start,
        timestamp_end=timestamp_end,
        page=page,
        limit=limit,
        asset=asset,
    )


@_lc_tool
@log_tool_wrapper("fetch_tao_ohlc_last_hours")
def fetch_tao_ohlc_last_hours(
    hours_from_end: int,
    period: str = "1h",
    limit: int = 200,
    asset: str = "tao",
) -> List[Dict[str, Any]]:
    """Get TAO OHLC candles for the last N hours. Args: hours_from_end, period ('1h'|'1d'|'1m'), limit, asset."""
    end = int(_time.time())
    start = end - int(hours_from_end) * 3600
    return tt.fetch_TAO_ohlc(
        period=period,
        timestamp_start=start,
        timestamp_end=end,
        page=1,
        limit=limit,
        asset=asset,
    )


@_lc_tool
@log_tool_wrapper("save_tao_history_csv")
def save_tao_history_csv(
    filename: str,
    hours_from_end: Optional[int] = None,
    end_unix: Optional[int] = None,
    page: int = 1,
    limit: int = 200,
    order: Optional[str] = None,
) -> Dict[str, Any]:
    """Save TAO historical data to CSV file in data/taoHistory/. Args: filename, hours_from_end, end_unix, page, limit, order."""
    try:
        # Standardize filename if blank
        if not filename or not str(filename).strip():
            from tools.file_naming import tao_history_filename
            filename = tao_history_filename(hours_from_end=hours_from_end)
        rows_written = tt.fetch_TAO_history_to_csv(
            path=filename,
            hours_from_end=hours_from_end,
            end_unix=end_unix,
            page=page,
            limit=limit,
            order=order,
        )
        return {
            "success": True,
            "rows_written": rows_written,
            "file_path": f"data/taoHistory/{filename}",
            "message": f"Successfully saved {rows_written} rows to data/taoHistory/{filename}"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "file_path": f"data/taoHistory/{filename}",
            "message": f"Failed to save TAO history: {str(e)}"
        }


@_lc_tool
@log_tool_wrapper("save_tao_ohlc_csv")
def save_tao_ohlc_csv(
    filename: str,
    period: str = "1d",
    hours_from_end: Optional[int] = None,
    end_unix: Optional[int] = None,
    page: int = 1,
    limit: int = 200,
) -> Dict[str, Any]:
    """Save TAO OHLC data to CSV file in data/taoOHLC/. Args: filename, period ('1h'|'1d'|'1m'), hours_from_end, end_unix, page, limit."""
    try:
        # Standardize filename if blank
        if not filename or not str(filename).strip():
            from tools.file_naming import tao_ohlc_filename
            filename = tao_ohlc_filename(period=period, hours_from_end=hours_from_end)
        rows_written = tt.fetch_TAO_ohlc_to_csv(
            path=filename,
            period=period,
            hours_from_end=hours_from_end,
            end_unix=end_unix,
            page=page,
            limit=limit,
        )
        return {
            "success": True,
            "rows_written": rows_written,
            "file_path": f"data/taoOHLC/{filename}",
            "period": period,
            "message": f"Successfully saved {rows_written} rows of {period} OHLC data to data/taoOHLC/{filename}"
        }
    except Exception as e:
        return {
            "success": False,
            "error": str(e),
            "file_path": f"data/taoOHLC/{filename}",
            "period": period,
            "message": f"Failed to save TAO OHLC data: {str(e)}"
        }
