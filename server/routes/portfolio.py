from __future__ import annotations

from typing import Any, Dict

from flask import Blueprint, jsonify, request

from config.logging_config import get_logger
from server.routes.portfolio_helpers import (
    get_portfolio_snapshots_list as _snapshots_list,
    load_portfolio_snapshot as _load_snapshot,
    format_portfolio_for_dashboard as _format_dashboard,
)

bp_portfolio = Blueprint("portfolio", __name__)
logger = get_logger("server.portfolio", extra={"service": "server"})


def _get_portfolio_live_status(wallet_name: str | None = None) -> Dict[str, Any]:
    """Collect live portfolio status via enhanced tools with safe fallbacks."""
    try:
        if not wallet_name:
            try:
                from config.config import get_default_wallet_name
                wallet_name = get_default_wallet_name()
            except Exception:
                wallet_name = None

        # Prefer enhanced stake tool
        try:
            from tools.tools_stake_enhanced import get_portfolio_status as _get_portfolio_status
            res = _get_portfolio_status.invoke({"wallet_name": wallet_name}) if hasattr(_get_portfolio_status, 'invoke') else _get_portfolio_status(wallet_name=wallet_name)
        except Exception as e:
            logger.warning(f"fallback to basic btcli flow for live-status: {e}")
            try:
                from tools.tools_btcli import btcli_stake_list, btcli_wallet_balance
                stake_res = btcli_stake_list.invoke({"wallet_name": wallet_name}) if hasattr(btcli_stake_list, 'invoke') else btcli_stake_list(wallet_name=wallet_name)
                bal_res = btcli_wallet_balance.invoke({"wallet_name": wallet_name}) if hasattr(btcli_wallet_balance, 'invoke') else btcli_wallet_balance(wallet_name=wallet_name)
                res = {"stakes": stake_res.get("rows", []) if isinstance(stake_res, dict) else [],
                       "balance": (bal_res.get("rows", [{}])[0] if isinstance(bal_res, dict) else {})}
            except Exception as e2:
                return {"success": False, "error": str(e2)}

        # format data for dashboard
        try:
            from server.app_enhanced import format_live_portfolio_for_dashboard as _fmt
            formatted = _fmt(res if isinstance(res, dict) else {})
        except Exception:
            formatted = {"total_value": 0, "total_stake": 0, "available_balance": 0, "positions": [], "performance": {}, "risk_metrics": {}, "_metadata": {}}
        return {"success": True, "data": formatted}
    except Exception as e:  # noqa: BLE001
        logger.error(f"get live status failed: {e}")
        return {"success": False, "error": str(e)}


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
        data = _snapshots_list()
        return jsonify({"success": True, "snapshots": data})
    except Exception as e:
        logger.error(f"snapshots list failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_portfolio.route('/api/portfolio/snapshot/latest')
def api_portfolio_snapshot_latest():
    try:
        snap = _load_snapshot()
        formatted = _format_dashboard(snap or {}) if snap else _format_dashboard({})
        return jsonify({"success": True, "snapshot": formatted})
    except Exception as e:
        logger.error(f"snapshot latest failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_portfolio.route('/api/portfolio/live-status')
def api_portfolio_live_status():
    try:
        wallet_name = request.args.get('wallet_name')
        res = _get_portfolio_live_status(wallet_name)
        return jsonify(res), (200 if res.get('success') else 500)
    except Exception as e:
        logger.error(f"live status failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_portfolio.route('/api/portfolio/snapshot/<filename>')
def api_portfolio_snapshot_file(filename: str):
    try:
        data = _load_snapshot(filename)
        formatted = _format_dashboard(data or {}) if data else _format_dashboard({})
        return jsonify({"success": True, "snapshot": formatted})
    except Exception as e:
        logger.error(f"snapshot file failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_portfolio.route('/api/portfolio/comparison')
def api_portfolio_comparison():
    try:
        return jsonify({"success": True, "data": {"comparisons": []}})
    except Exception as e:
        logger.error(f"comparison failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


# ---- Portfolio DB-backed Endpoints (migrated from app_enhanced) ----

@bp_portfolio.get('/api/portfolio/positions/active')
def api_portfolio_active_positions_db():
    """Return active positions from DB as dashboard-friendly payload."""
    try:
        from tools.tools_portfolio_db import get_active_positions
        wallet_name = request.args.get('wallet_name')
        res = get_active_positions(wallet_name)
        rows = res.get('rows', []) if isinstance(res, dict) else []
        total_stake = sum(float(r.get('tao_value') or 0.0) for r in rows)
        positions = []
        for r in rows:
            positions.append({
                'subnet_id': r.get('netuid'),
                'stake_amount': r.get('tao_value', 0.0),
                'percentage': r.get('percentage', 0.0),
                'alpha_amount': r.get('alpha_amount', 0.0),
                'hotkey': (r.get('hotkey') or '')[:8] + '...' if r.get('hotkey') else '',
                'performance_24h': 'N/A',
                'risk_score': 0.0,
            })
        payload = {
            'success': True,
            'data': {
                'total_value': total_stake,
                'total_stake': total_stake,
                'available_balance': 0.0,
                'positions': positions,
                'performance': {},
                'risk_metrics': {},
                '_metadata': {
                    'data_source': 'db_active_positions',
                }
            }
        }
        return jsonify(payload)
    except Exception as e:  # noqa: BLE001
        logger.error(f"portfolio active positions (db) failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_portfolio.get('/api/portfolio/trades/recent')
def api_portfolio_trades_recent_db():
    try:
        from tools.tools_portfolio_db import get_recent_trades
        wallet_name = request.args.get('wallet_name')
        try:
            limit = int(request.args.get('limit') or '50')
        except Exception:
            limit = 50
        res = get_recent_trades(wallet_name, limit)
        return jsonify({'success': True, 'trades': res.get('rows', [])})
    except Exception as e:  # noqa: BLE001
        logger.error(f"portfolio recent trades failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@bp_portfolio.get('/api/portfolio/positions/refresh')
def api_portfolio_positions_refresh_db():
    """Force-refresh active positions by calling btcli stake list then reading DB snapshot."""
    try:
        wallet_name = request.args.get('wallet_name')
        if not wallet_name:
            try:
                from config.config import get_default_wallet_name
                wallet_name = get_default_wallet_name()
            except Exception:
                wallet_name = None
        try:
            from tools.tools_btcli import btcli_stake_list
            if hasattr(btcli_stake_list, 'invoke'):
                _ = btcli_stake_list.invoke({"wallet_name": wallet_name})
            else:
                _ = btcli_stake_list(wallet_name=wallet_name)
        except Exception as e:
            logger.warning(f"btcli_stake_list failed during refresh: {e}")
        from tools.tools_portfolio_db import get_active_positions
        res = get_active_positions(wallet_name)
        rows = res.get('rows', []) if isinstance(res, dict) else []
        total_stake = sum(float(r.get('tao_value') or 0.0) for r in rows)
        positions = []
        for r in rows:
            positions.append({
                'subnet_id': r.get('netuid'),
                'stake_amount': r.get('tao_value', 0.0),
                'percentage': r.get('percentage', 0.0),
                'alpha_amount': r.get('alpha_amount', 0.0),
                'hotkey': (r.get('hotkey') or '')[:8] + '...' if r.get('hotkey') else '',
                'performance_24h': 'N/A',
                'risk_score': 0.0,
            })
        return jsonify({
            'success': True,
            'data': {
                'total_value': total_stake,
                'total_stake': total_stake,
                'available_balance': 0.0,
                'positions': positions,
            }
        })
    except Exception as e:  # noqa: BLE001
        logger.error(f"positions refresh (db) failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500
