"""
Liquidity API Routes - TaoStats liquidity data endpoints.

This module provides Flask routes for accessing TaoStats liquidity APIs:
- Liquidity distribution analysis
- Position tracking and monitoring
- Position event history
- Account balance history
- Stake balance tracking
"""

from flask import Blueprint, request, jsonify
from typing import Dict, Any, Optional
import time
from logs.logger import logger, data_export_logger

# Create blueprint
liquidity_bp = Blueprint('liquidity', __name__)

def _import_tools_or_503():
    """Import liquidity tools or return 503 if not available."""
    try:
        from tools.tools_liquidity import (
            fetch_liquidity_distribution,
            fetch_liquidity_positions
        )
        from tools.tools_account_history import (
            fetch_position_events,
            fetch_tradingview_history,
            fetch_account_history,
            fetch_stake_balance_history
        )
        return (
            fetch_liquidity_distribution,
            fetch_liquidity_positions,
            fetch_position_events,
            fetch_tradingview_history,
            fetch_account_history,
            fetch_stake_balance_history
        )
    except ImportError as e:
        logger.error(f"Failed to import liquidity tools: {e}")
        return None, None, None, None, None, None

# ---------------------------
# Liquidity Distribution Routes
# ---------------------------

@liquidity_bp.route("/distribution/<int:netuid>", methods=['GET'])
def get_liquidity_distribution(netuid: int):
    """Get liquidity distribution for a subnet."""
    try:
        fetch_distribution, *_ = _import_tools_or_503()
        if not fetch_distribution:
            return jsonify({"success": False, "error": "Liquidity tools not available"}), 503

        # Parse query parameters
        min_price = request.args.get('min_price')
        max_price = request.args.get('max_price')
        num_points = int(request.args.get('num_points', 200))
        
        logger.info(f"Liquidity distribution request: subnet={netuid}, points={num_points}")
        
        result = fetch_distribution(
            netuid=netuid,
            min_price=min_price,
            max_price=max_price,
            num_points=num_points
        )
        
        if result.get('success'):
            return jsonify({
                "success": True,
                "netuid": netuid,
                "data": result
            })
        else:
            return jsonify({
                "success": False,
                "error": result.get('error', 'Failed to fetch liquidity distribution')
            }), 500
            
    except Exception as e:
        logger.error(f"Liquidity distribution failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@bp_liquidity.post("/distribution/batch")
def get_batch_liquidity_distribution():
    """Get liquidity distribution for multiple subnets."""
    try:
        fetch_distribution, *_ = _import_tools_or_503()
        if not fetch_distribution:
            return jsonify({"success": False, "error": "Liquidity tools not available"}), 503

        data = request.get_json(force=True) or {}
        subnet_ids = data.get('subnet_ids', [])
        num_points = data.get('num_points', 200)
        
        if not subnet_ids:
            return jsonify({"success": False, "error": "subnet_ids required"}), 400
            
        logger.info(f"Batch liquidity distribution request: subnets={subnet_ids}")
        
        results = {}
        for netuid in subnet_ids:
            result = fetch_distribution(
                netuid=netuid,
                num_points=num_points
            )
            results[str(netuid)] = result
        
        return jsonify({
            "success": True,
            "subnet_count": len(subnet_ids),
            "results": results
        })
        
    except Exception as e:
        logger.error(f"Batch liquidity distribution failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

# ---------------------------
# Liquidity Position Routes
# ---------------------------

@bp_liquidity.get("/positions")
def get_liquidity_positions():
    """Get liquidity positions with filtering."""
    try:
        _, fetch_positions, *_ = _import_tools_or_503()
        if not fetch_positions:
            return jsonify({"success": False, "error": "Liquidity tools not available"}), 503

        # Parse query parameters
        position_id = request.args.get('position_id', type=int)
        coldkey = request.args.get('coldkey')
        netuid = request.args.get('netuid', type=int)
        status = request.args.get('status', 'open')
        page = request.args.get('page', 1, type=int)
        limit = request.args.get('limit', 50, type=int)
        order = request.args.get('order', 'opened_desc')
        
        logger.info(f"Liquidity positions request: netuid={netuid}, status={status}")
        
        result = fetch_positions(
            position_id=position_id,
            coldkey=coldkey,
            netuid=netuid,
            status=status,
            page=page,
            limit=limit,
            order=order
        )
        
        if result.get('success'):
            return jsonify({
                "success": True,
                "data": result
            })
        else:
            return jsonify({
                "success": False,
                "error": result.get('error', 'Failed to fetch positions')
            }), 500
            
    except Exception as e:
        logger.error(f"Liquidity positions failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

@bp_liquidity.get("/positions/<int:position_id>")
def get_position_by_id(position_id: int):
    """Get specific liquidity position by ID."""
    try:
        _, fetch_positions, *_ = _import_tools_or_503()
        if not fetch_positions:
            return jsonify({"success": False, "error": "Liquidity tools not available"}), 503

        logger.info(f"Position request: ID={position_id}")
        
        result = fetch_positions(position_id=position_id, limit=1)
        
        if result.get('success'):
            return jsonify({
                "success": True,
                "position_id": position_id,
                "data": result
            })
        else:
            return jsonify({
                "success": False,
                "error": result.get('error', 'Position not found')
            }), 404
            
    except Exception as e:
        logger.error(f"Position lookup failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

# ---------------------------
# Position Events Routes
# ---------------------------

@bp_liquidity.get("/events")
def get_position_events():
    """Get liquidity position events."""
    try:
        _, _, fetch_events, *_ = _import_tools_or_503()
        if not fetch_events:
            return jsonify({"success": False, "error": "Account history tools not available"}), 503

        # Parse query parameters
        position_id = request.args.get('position_id')
        coldkey = request.args.get('coldkey')
        netuid = request.args.get('netuid', type=int)
        position_type = request.args.get('position_type')
        page = request.args.get('page', 1, type=int)
        limit = request.args.get('limit', 50, type=int)
        
        logger.info(f"Position events request: netuid={netuid}, type={position_type}")
        
        result = fetch_events(
            position_id=position_id,
            coldkey=coldkey,
            netuid=netuid,
            position_type=position_type,
            page=page,
            limit=limit
        )
        
        if result.get('success'):
            return jsonify({
                "success": True,
                "data": result
            })
        else:
            return jsonify({
                "success": False,
                "error": result.get('error', 'Failed to fetch events')
            }), 500
            
    except Exception as e:
        logger.error(f"Position events failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

# ---------------------------
# TradingView Data Routes
# ---------------------------

@bp_liquidity.get("/tradingview/<symbol>")
def get_tradingview_data(symbol: str):
    """Get TradingView OHLCV data for a symbol."""
    try:
        _, _, _, fetch_tradingview, *_ = _import_tools_or_503()
        if not fetch_tradingview:
            return jsonify({"success": False, "error": "Account history tools not available"}), 503

        # Parse query parameters
        resolution = request.args.get('resolution', '60')
        hours_back = request.args.get('hours_back', 24, type=int)
        
        # Calculate timestamps
        to_timestamp = int(time.time())
        from_timestamp = to_timestamp - (hours_back * 3600)
        
        # Override with custom timestamps if provided
        from_timestamp = request.args.get('from', from_timestamp, type=int)
        to_timestamp = request.args.get('to', to_timestamp, type=int)
        
        logger.info(f"TradingView request: {symbol}, resolution={resolution}, hours={hours_back}")
        
        result = fetch_tradingview(
            symbol=symbol,
            resolution=resolution,
            from_timestamp=from_timestamp,
            to_timestamp=to_timestamp
        )
        
        if result.get('success'):
            return jsonify({
                "success": True,
                "symbol": symbol,
                "data": result
            })
        else:
            return jsonify({
                "success": False,
                "error": result.get('error', 'Failed to fetch TradingView data')
            }), 500
            
    except Exception as e:
        logger.error(f"TradingView data failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

# ---------------------------
# Account History Routes
# ---------------------------

@bp_liquidity.get("/account/<address>/history")
def get_account_history(address: str):
    """Get account balance history."""
    try:
        _, _, _, _, fetch_account_history, _ = _import_tools_or_503()
        if not fetch_account_history:
            return jsonify({"success": False, "error": "Account history tools not available"}), 503

        # Parse query parameters
        network = request.args.get('network', 'finney')
        days_back = request.args.get('days_back', 30, type=int)
        page = request.args.get('page', 1, type=int)
        limit = request.args.get('limit', 50, type=int)
        
        # Calculate timestamp range
        timestamp_start = int(time.time()) - (days_back * 24 * 3600)
        
        logger.info(f"Account history request: {address[:8]}..., days={days_back}")
        
        result = fetch_account_history(
            address=address,
            network=network,
            timestamp_start=timestamp_start,
            page=page,
            limit=limit
        )
        
        if result.get('success'):
            return jsonify({
                "success": True,
                "address": address,
                "data": result
            })
        else:
            return jsonify({
                "success": False,
                "error": result.get('error', 'Failed to fetch account history')
            }), 500
            
    except Exception as e:
        logger.error(f"Account history failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

# ---------------------------
# Stake Balance History Routes
# ---------------------------

@bp_liquidity.get("/stake/history")
def get_stake_balance_history():
    """Get stake balance history."""
    try:
        _, _, _, _, _, fetch_stake_history = _import_tools_or_503()
        if not fetch_stake_history:
            return jsonify({"success": False, "error": "Account history tools not available"}), 503

        # Parse query parameters
        coldkey = request.args.get('coldkey')
        hotkey = request.args.get('hotkey')
        netuid = request.args.get('netuid', type=int)
        days_back = request.args.get('days_back', 30, type=int)
        page = request.args.get('page', 1, type=int)
        limit = request.args.get('limit', 50, type=int)
        
        if not all([coldkey, hotkey, netuid]):
            return jsonify({
                "success": False,
                "error": "coldkey, hotkey, and netuid are required"
            }), 400
        
        # Calculate timestamp range
        timestamp_start = int(time.time()) - (days_back * 24 * 3600)
        
        logger.info(f"Stake history request: {coldkey[:8]}.../{hotkey[:8]}... subnet {netuid}")
        
        result = fetch_stake_history(
            coldkey=coldkey,
            hotkey=hotkey,
            netuid=netuid,
            timestamp_start=timestamp_start,
            page=page,
            limit=limit
        )
        
        if result.get('success'):
            return jsonify({
                "success": True,
                "coldkey": coldkey,
                "hotkey": hotkey,
                "netuid": netuid,
                "data": result
            })
        else:
            return jsonify({
                "success": False,
                "error": result.get('error', 'Failed to fetch stake history')
            }), 500
            
    except Exception as e:
        logger.error(f"Stake history failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

# ---------------------------
# Summary Routes
# ---------------------------

@bp_liquidity.get("/summary/<int:netuid>")
def get_liquidity_summary(netuid: int):
    """Get comprehensive liquidity summary for a subnet."""
    try:
        fetch_distribution, fetch_positions, *_ = _import_tools_or_503()
        if not all([fetch_distribution, fetch_positions]):
            return jsonify({"success": False, "error": "Liquidity tools not available"}), 503

        logger.info(f"Liquidity summary request: subnet={netuid}")
        
        # Fetch distribution data
        distribution_result = fetch_distribution(netuid=netuid, num_points=100)
        
        # Fetch open positions
        positions_result = fetch_positions(netuid=netuid, status='open', limit=100)
        
        summary = {
            "netuid": netuid,
            "distribution": distribution_result if distribution_result.get('success') else None,
            "positions": positions_result if positions_result.get('success') else None,
            "timestamp": int(time.time())
        }
        
        return jsonify({
            "success": True,
            "data": summary
        })
        
    except Exception as e:
        logger.error(f"Liquidity summary failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500
