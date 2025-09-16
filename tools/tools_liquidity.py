"""
TaoStats Liquidity Tools - Comprehensive liquidity analysis and monitoring tools.

This module provides tools for accessing TaoStats liquidity APIs including:
- Liquidity distribution analysis
- Position tracking and monitoring
- Position event history
- Account balance history
- Stake balance tracking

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
# Liquidity Distribution Tools
# ---------------------------

def fetch_liquidity_distribution(
    netuid: int,
    min_price: Optional[str] = None,
    max_price: Optional[str] = None,
    num_points: int = 200
) -> Dict[str, Any]:
    """
    Fetch liquidity distribution for a subnet.
    
    Args:
        netuid: Subnet ID
        min_price: Minimum price in Rao (optional)
        max_price: Maximum price in Rao (optional)
        num_points: Number of data points (default: 200, max: 1000)
        
    Returns:
        Dict with liquidity distribution data
    """
    params = {
        "netuid": netuid,
        "num_points": min(num_points, 1000)
    }
    
    if min_price:
        params["min_price"] = min_price
    if max_price:
        params["max_price"] = max_price
    
    result = _make_taostats_request("/dtao/liquidity/distribution/v1", params)
    
    if result["success"]:
        data = result["data"]
        
        # Calculate additional metrics
        if isinstance(data, list) and data:
            total_liquidity = sum(float(point.get("activeLiquidity", 0)) for point in data)
            price_range = {
                "min_price": min(float(point.get("price", 0)) for point in data),
                "max_price": max(float(point.get("price", 0)) for point in data)
            }
            
            result.update({
                "netuid": netuid,
                "total_points": len(data),
                "total_liquidity": str(total_liquidity),
                "price_range": price_range,
                "liquidity_distribution": data
            })
    
    data_export_logger.info(f"Fetched liquidity distribution for subnet {netuid}: {result.get('success')}")
    return result

def fetch_liquidity_positions(
    position_id: Optional[int] = None,
    coldkey: Optional[str] = None,
    netuid: Optional[int] = None,
    status: Optional[str] = None,
    page: int = 1,
    limit: int = 50,
    order: str = "opened_desc"
) -> Dict[str, Any]:
    """
    Fetch liquidity positions with filtering options.
    
    Args:
        position_id: Specific position ID
        coldkey: Coldkey address
        netuid: Subnet ID
        status: Position status ('open' or 'closed')
        page: Page number
        limit: Results per page
        order: Sort order
        
    Returns:
        Dict with position data
    """
    params = {
        "page": page,
        "limit": min(limit, 200),
        "order": order
    }
    
    if position_id:
        params["id"] = position_id
    if coldkey:
        params["coldkey"] = coldkey
    if netuid:
        params["netuid"] = netuid
    if status:
        params["status"] = status
    
    result = _make_taostats_request("/dtao/liquidity/position/v1", params)
    
    if result["success"]:
        data = result["data"]
        
        # Add summary metrics if data is a list
        if isinstance(data, list):
            total_positions = len(data)
            total_liquidity = sum(float(pos.get("liquidity", 0)) for pos in data)
            total_tao = sum(float(pos.get("tao", 0)) for pos in data)
            
            result.update({
                "summary": {
                    "total_positions": total_positions,
                    "total_liquidity": str(total_liquidity),
                    "total_tao": str(total_tao)
                },
                "positions": data
            })
    
    data_export_logger.info(f"Fetched {len(result.get('positions', []))} liquidity positions")
    return result

# ---------------------------
# LangChain Tool Wrappers
# ---------------------------

from langchain_core.tools import tool as _lc_tool

@_lc_tool
def get_liquidity_distribution_tool(
    netuid: int,
    num_points: int = 200,
    min_price: Optional[str] = None,
    max_price: Optional[str] = None
) -> Dict[str, Any]:
    """
    Get liquidity distribution for a subnet with price range analysis.
    
    Args:
        netuid: Subnet ID to analyze
        num_points: Number of data points (max 1000)
        min_price: Optional minimum price filter in Rao
        max_price: Optional maximum price filter in Rao
        
    Returns:
        Liquidity distribution data with metrics
    """
    try:
        result = fetch_liquidity_distribution(
            netuid=netuid,
            min_price=min_price,
            max_price=max_price,
            num_points=num_points
        )
        
        log_tool_call("get_liquidity_distribution_tool", {
            "netuid": netuid,
            "num_points": num_points,
            "success": result.get("success", False),
            "total_points": result.get("total_points", 0)
        })
        
        return result
        
    except Exception as e:
        error_result = {
            "success": False,
            "error": str(e),
            "netuid": netuid
        }
        
        log_tool_call("get_liquidity_distribution_tool", {
            "netuid": netuid,
            "error": str(e)
        })
        
        return error_result

@_lc_tool
def get_liquidity_positions_tool(
    netuid: Optional[int] = None,
    coldkey: Optional[str] = None,
    status: str = "open",
    limit: int = 50
) -> Dict[str, Any]:
    """
    Get liquidity positions with filtering and summary metrics.
    
    Args:
        netuid: Optional subnet ID filter
        coldkey: Optional coldkey address filter
        status: Position status ('open' or 'closed')
        limit: Maximum results to return
        
    Returns:
        Position data with summary metrics
    """
    try:
        result = fetch_liquidity_positions(
            netuid=netuid,
            coldkey=coldkey,
            status=status,
            limit=limit
        )
        
        log_tool_call("get_liquidity_positions_tool", {
            "netuid": netuid,
            "coldkey": coldkey,
            "status": status,
            "success": result.get("success", False),
            "positions_count": len(result.get("positions", []))
        })
        
        return result
        
    except Exception as e:
        error_result = {
            "success": False,
            "error": str(e),
            "netuid": netuid,
            "coldkey": coldkey
        }
        
        log_tool_call("get_liquidity_positions_tool", {
            "netuid": netuid,
            "coldkey": coldkey,
            "error": str(e)
        })
        
        return error_result
