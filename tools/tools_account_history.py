"""
TaoStats Account & Stake History Tools - Historical balance and stake tracking.

This module provides tools for accessing TaoStats account and stake history APIs:
- Account balance history tracking
- Stake balance history monitoring
- Position event tracking
- TradingView data integration

All tools are designed for LangChain integration and agent usage.
"""

import requests
import time
from typing import Dict, List, Any, Optional, Union
from datetime import datetime

from logs.logger import logger, data_export_logger
from tools.api_rate_manager import rate_limit
from config.config import HEADER

# TaoStats API base URL
TAOSTATS_BASE_URL = "https://api.taostats.io/api"

def _make_taostats_request(endpoint: str, params: Dict[str, Any] = None) -> Dict[str, Any]:
    """Make a rate-limited request to TaoStats API with authentication."""
    try:
        url = f"{TAOSTATS_BASE_URL}{endpoint}"
        # Use the same authentication headers as OHLC tools
        headers = HEADER.copy()
        
        # Apply rate limiting
        rate_limit("taostats", requests_per_minute=60)
        
        response = requests.get(url, headers=headers, params=params, timeout=30)
        response.raise_for_status()
        
        return {
            "success": True,
            "data": response.json(),
            "status_code": response.status_code
        }
        
    except requests.exceptions.RequestException as e:
        return {
            "success": False,
            "error": str(e),
            "status_code": getattr(e.response, 'status_code', None) if hasattr(e, 'response') else None
        }

# ---------------------------
# Position Events Tools
# ---------------------------

def fetch_position_events(
    position_id: Optional[str] = None,
    coldkey: Optional[str] = None,
    netuid: Optional[int] = None,
    position_type: Optional[str] = None,
    page: int = 1,
    limit: int = 50,
    order: str = "block_number_desc"
) -> Dict[str, Any]:
    """
    Fetch liquidity position events.
    
    Args:
        position_id: Specific position ID
        coldkey: Coldkey address
        netuid: Subnet ID
        position_type: Event type ('open' or 'closed')
        page: Page number
        limit: Results per page
        order: Sort order
        
    Returns:
        Dict with position event data
    """
    params = {
        "page": page,
        "limit": min(limit, 200),
        "order": order
    }
    
    if position_id:
        params["position_id"] = position_id
    if coldkey:
        params["coldkey"] = coldkey
    if netuid:
        params["netuid"] = netuid
    if position_type:
        params["position_type"] = position_type
    
    result = _make_taostats_request("/dtao/liquidity/position_event/v1", params)
    
    if result["success"]:
        data = result["data"]
        result.update({
            "events": data,
            "event_count": len(data) if isinstance(data, list) else 0
        })
    
    data_export_logger.info(f"Fetched {result.get('event_count', 0)} position events")
    return result

def fetch_tradingview_history(
    symbol: str,
    resolution: str,
    from_timestamp: int,
    to_timestamp: int
) -> Dict[str, Any]:
    """
    Fetch TradingView OHLCV history data.
    
    Args:
        symbol: Symbol (e.g., "SUB-19")
        resolution: Time resolution (1,5,15,60 for minutes, 1D,7D,30D for days)
        from_timestamp: Start Unix timestamp
        to_timestamp: End Unix timestamp
        
    Returns:
        Dict with OHLCV data
    """
    params = {
        "symbol": symbol,
        "resolution": resolution,
        "from": from_timestamp,
        "to": to_timestamp
    }
    
    result = _make_taostats_request("/dtao/tradingview/udf/history", params)
    
    if result["success"]:
        data = result["data"]
        
        # Process TradingView format
        if data.get("s") == "ok":
            timestamps = data.get("t", [])
            closes = data.get("c", [])
            opens = data.get("o", [])
            highs = data.get("h", [])
            lows = data.get("l", [])
            volumes = data.get("v", [])
            
            # Convert to structured format
            ohlcv_data = []
            for i in range(len(timestamps)):
                ohlcv_data.append({
                    "timestamp": timestamps[i],
                    "open": opens[i] if i < len(opens) else None,
                    "high": highs[i] if i < len(highs) else None,
                    "low": lows[i] if i < len(lows) else None,
                    "close": closes[i] if i < len(closes) else None,
                    "volume": volumes[i] if i < len(volumes) else None
                })
            
            result.update({
                "symbol": symbol,
                "resolution": resolution,
                "data_points": len(ohlcv_data),
                "ohlcv_data": ohlcv_data,
                "raw_data": data
            })
    
    data_export_logger.info(f"Fetched TradingView data for {symbol}: {result.get('data_points', 0)} points")
    return result

def fetch_account_history(
    address: str,
    network: str = "finney",
    block_start: Optional[int] = None,
    block_end: Optional[int] = None,
    timestamp_start: Optional[int] = None,
    timestamp_end: Optional[int] = None,
    page: int = 1,
    limit: int = 50
) -> Dict[str, Any]:
    """
    Fetch account balance history.
    
    Args:
        address: Account address to query
        network: Network (default: finney)
        block_start: Start block number
        block_end: End block number
        timestamp_start: Start Unix timestamp
        timestamp_end: End Unix timestamp
        page: Page number
        limit: Results per page
        
    Returns:
        Dict with account history data
    """
    params = {
        "address": address,
        "network": network,
        "page": page,
        "limit": min(limit, 200)
    }
    
    if block_start:
        params["block_start"] = block_start
    if block_end:
        params["block_end"] = block_end
    if timestamp_start:
        params["timestamp_start"] = timestamp_start
    if timestamp_end:
        params["timestamp_end"] = timestamp_end
    
    result = _make_taostats_request("/account/history/v1", params)
    
    if result["success"]:
        data = result["data"]
        
        # Calculate balance trends if multiple records
        if isinstance(data, dict) and "data" in data:
            history_records = data["data"]
            
            if len(history_records) > 1:
                # Calculate balance changes
                latest = history_records[0]
                oldest = history_records[-1]
                
                balance_change = {
                    "free_change": float(latest.get("balance_free", 0)) - float(oldest.get("balance_free", 0)),
                    "staked_change": float(latest.get("balance_staked", 0)) - float(oldest.get("balance_staked", 0)),
                    "total_change": float(latest.get("balance_total", 0)) - float(oldest.get("balance_total", 0))
                }
                
                result.update({
                    "address": address,
                    "network": network,
                    "records_count": len(history_records),
                    "balance_trends": balance_change,
                    "history": history_records,
                    "pagination": data.get("pagination", {})
                })
    
    data_export_logger.info(f"Fetched account history for {address}: {result.get('records_count', 0)} records")
    return result

def fetch_stake_balance_history(
    coldkey: str,
    hotkey: str,
    netuid: int,
    block_start: Optional[int] = None,
    block_end: Optional[int] = None,
    timestamp_start: Optional[int] = None,
    timestamp_end: Optional[int] = None,
    page: int = 1,
    limit: int = 50,
    order: str = "timestamp_desc"
) -> Dict[str, Any]:
    """
    Fetch stake balance history.
    
    Args:
        coldkey: Coldkey of wallet owner
        hotkey: Hotkey of validator
        netuid: Subnet ID
        block_start: Start block number
        block_end: End block number
        timestamp_start: Start Unix timestamp
        timestamp_end: End Unix timestamp
        page: Page number
        limit: Results per page
        order: Sort order
        
    Returns:
        Dict with stake balance history
    """
    params = {
        "coldkey": coldkey,
        "hotkey": hotkey,
        "netuid": netuid,
        "page": page,
        "limit": min(limit, 200),
        "order": order
    }
    
    if block_start:
        params["block_start"] = block_start
    if block_end:
        params["block_end"] = block_end
    if timestamp_start:
        params["timestamp_start"] = timestamp_start
    if timestamp_end:
        params["timestamp_end"] = timestamp_end
    
    result = _make_taostats_request("/dtao/stake_balance/history/v1", params)
    
    if result["success"]:
        data = result["data"]
        
        # Calculate stake trends
        if isinstance(data, list) and len(data) > 1:
            latest = data[0]
            oldest = data[-1]
            
            balance_trend = float(latest.get("balance", 0)) - float(oldest.get("balance", 0))
            tao_trend = float(latest.get("balance_as_tao", 0)) - float(oldest.get("balance_as_tao", 0))
            
            result.update({
                "coldkey": coldkey,
                "hotkey": hotkey,
                "netuid": netuid,
                "records_count": len(data),
                "balance_trend": balance_trend,
                "tao_trend": tao_trend,
                "history": data
            })
    
    data_export_logger.info(f"Fetched stake history for {coldkey[:8]}.../{hotkey[:8]}... on subnet {netuid}")
    return result

# ---------------------------
# LangChain Tool Wrappers
# ---------------------------

from langchain_core.tools import tool as _lc_tool

@_lc_tool
def get_position_events_tool(
    coldkey: Optional[str] = None,
    netuid: Optional[int] = None,
    position_type: Optional[str] = None,
    limit: int = 50
) -> Dict[str, Any]:
    """
    Get liquidity position events with filtering.
    
    Args:
        coldkey: Optional coldkey filter
        netuid: Optional subnet ID filter
        position_type: Optional event type ('open' or 'closed')
        limit: Maximum results to return
        
    Returns:
        Position event data
    """
    try:
        result = fetch_position_events(
            coldkey=coldkey,
            netuid=netuid,
            position_type=position_type,
            limit=limit
        )
        
        log_tool_call("get_position_events_tool", {
            "coldkey": coldkey,
            "netuid": netuid,
            "position_type": position_type,
            "success": result.get("success", False),
            "event_count": result.get("event_count", 0)
        })
        
        return result
        
    except Exception as e:
        error_result = {
            "success": False,
            "error": str(e),
            "coldkey": coldkey,
            "netuid": netuid
        }
        
        log_tool_call("get_position_events_tool", {
            "coldkey": coldkey,
            "netuid": netuid,
            "error": str(e)
        })
        
        return error_result

@_lc_tool
def get_tradingview_data_tool(
    symbol: str,
    resolution: str = "60",
    hours_back: int = 24
) -> Dict[str, Any]:
    """
    Get TradingView OHLCV data for a subnet.
    
    Args:
        symbol: Subnet symbol (e.g., "SUB-19")
        resolution: Time resolution (1,5,15,60 for minutes)
        hours_back: Hours of historical data
        
    Returns:
        OHLCV data in structured format
    """
    try:
        to_timestamp = int(time.time())
        from_timestamp = to_timestamp - (hours_back * 3600)
        
        result = fetch_tradingview_history(
            symbol=symbol,
            resolution=resolution,
            from_timestamp=from_timestamp,
            to_timestamp=to_timestamp
        )
        
        log_tool_call("get_tradingview_data_tool", {
            "symbol": symbol,
            "resolution": resolution,
            "hours_back": hours_back,
            "success": result.get("success", False),
            "data_points": result.get("data_points", 0)
        })
        
        return result
        
    except Exception as e:
        error_result = {
            "success": False,
            "error": str(e),
            "symbol": symbol
        }
        
        log_tool_call("get_tradingview_data_tool", {
            "symbol": symbol,
            "error": str(e)
        })
        
        return error_result

@_lc_tool
def get_account_history_tool(
    address: str,
    days_back: int = 30,
    network: str = "finney"
) -> Dict[str, Any]:
    """
    Get account balance history with trend analysis.
    
    Args:
        address: Account address to analyze
        days_back: Days of historical data
        network: Network to query (default: finney)
        
    Returns:
        Account history with balance trends
    """
    try:
        timestamp_start = int(time.time()) - (days_back * 24 * 3600)
        
        result = fetch_account_history(
            address=address,
            network=network,
            timestamp_start=timestamp_start
        )
        
        log_tool_call("get_account_history_tool", {
            "address": address,
            "days_back": days_back,
            "network": network,
            "success": result.get("success", False),
            "records_count": result.get("records_count", 0)
        })
        
        return result
        
    except Exception as e:
        error_result = {
            "success": False,
            "error": str(e),
            "address": address
        }
        
        log_tool_call("get_account_history_tool", {
            "address": address,
            "error": str(e)
        })
        
        return error_result

@_lc_tool
def get_stake_history_tool(
    coldkey: str,
    hotkey: str,
    netuid: int,
    days_back: int = 30
) -> Dict[str, Any]:
    """
    Get stake balance history with trend analysis.
    
    Args:
        coldkey: Coldkey of wallet owner
        hotkey: Hotkey of validator
        netuid: Subnet ID
        days_back: Days of historical data
        
    Returns:
        Stake history with balance trends
    """
    try:
        timestamp_start = int(time.time()) - (days_back * 24 * 3600)
        
        result = fetch_stake_balance_history(
            coldkey=coldkey,
            hotkey=hotkey,
            netuid=netuid,
            timestamp_start=timestamp_start
        )
        
        log_tool_call("get_stake_history_tool", {
            "coldkey": coldkey,
            "hotkey": hotkey,
            "netuid": netuid,
            "days_back": days_back,
            "success": result.get("success", False),
            "records_count": result.get("records_count", 0)
        })
        
        return result
        
    except Exception as e:
        error_result = {
            "success": False,
            "error": str(e),
            "coldkey": coldkey,
            "hotkey": hotkey,
            "netuid": netuid
        }
        
        log_tool_call("get_stake_history_tool", {
            "coldkey": coldkey,
            "hotkey": hotkey,
            "netuid": netuid,
            "error": str(e)
        })
        
        return error_result
