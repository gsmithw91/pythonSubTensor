from __future__ import annotations

import glob
import json
import os
import re
from datetime import datetime
from typing import Any, Dict

from flask import Blueprint, jsonify, request

from config.logging_config import get_logger

bp_portfolio = Blueprint("portfolio", __name__)
logger = get_logger("server.portfolio", extra={"service": "server"})

import server.app_enhanced as mod


@bp_portfolio.route('/api/portfolio/rebalance_suggestions')
def api_portfolio_rebalance_suggestions():
    try:
        from tools.tools_trading_advisor import analyze_portfolio_recommendations
        res = analyze_portfolio_recommendations.invoke({})
        return jsonify(res)
    except Exception as e:
        logger.error(f"rebalance suggestions failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_portfolio.route('/api/portfolio/snapshots')
def api_portfolio_snapshots():
    try:
        data = mod.get_portfolio_snapshots_list()
        return jsonify({"success": True, "snapshots": data})
    except Exception as e:
        logger.error(f"snapshots list failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_portfolio.route('/api/portfolio/snapshot/latest')
def api_portfolio_snapshot_latest():
    try:
        latest = mod.get_latest_portfolio_snapshot()
        return jsonify({"success": latest is not None, "snapshot": latest})
    except Exception as e:
        logger.error(f"snapshot latest failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_portfolio.route('/api/portfolio/live-status')
def api_portfolio_live_status():
    try:
        res = mod.get_portfolio_live_status()
        return jsonify(res)
    except Exception as e:
        logger.error(f"live status failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_portfolio.route('/api/portfolio/snapshot/<filename>')
def api_portfolio_snapshot_file(filename: str):
    try:
        data = mod.load_portfolio_snapshot_file(filename)
        return jsonify({"success": data is not None, "snapshot": data})
    except Exception as e:
        logger.error(f"snapshot file failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_portfolio.route('/api/portfolio/comparison')
def api_portfolio_comparison():
    try:
        res = mod.get_portfolio_comparison()
        return jsonify(res)
    except Exception as e:
        logger.error(f"comparison failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_portfolio.route('/api/portfolio/positions/active', methods=['GET'])
def api_portfolio_positions_active():
    try:
        res = mod.get_active_positions()
        return jsonify(res)
    except Exception as e:
        logger.error(f"positions active failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_portfolio.route('/api/portfolio/trades/recent', methods=['GET'])
def api_portfolio_trades_recent():
    try:
        res = mod.get_recent_trades()
        return jsonify(res)
    except Exception as e:
        logger.error(f"trades recent failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_portfolio.route('/api/portfolio/positions/refresh', methods=['GET'])
def api_portfolio_positions_refresh():
    try:
        res = mod.refresh_positions()
        return jsonify(res)
    except Exception as e:
        logger.error(f"positions refresh failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

