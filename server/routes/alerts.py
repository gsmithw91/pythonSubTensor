from __future__ import annotations

from typing import Any

from flask import Blueprint, jsonify, request

from config.logging_config import get_logger
from server.service_hub import get_alerts_router_service


bp_alerts = Blueprint("alerts", __name__)
logger = get_logger("server.alerts", extra={"service": "server"})


@bp_alerts.route('/api/alerts/emit', methods=['POST'])
def api_alerts_emit():
    try:
        alerts_router_service = get_alerts_router_service()
        if alerts_router_service is None:
            return jsonify({'success': False, 'error': 'alerts router not available'}), 503
        data = request.get_json(force=True, silent=True) or {}
        res = alerts_router_service.emit_alert(
            source=str(data.get('source') or 'unknown'),
            severity=str(data.get('severity') or 'info'),
            message=str(data.get('message') or ''),
            payload=data.get('payload') or {},
            channels=data.get('channels') or None,
        )
        return jsonify(res)
    except Exception as e:
        logger.error(f"alerts emit failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@bp_alerts.route('/api/alerts/router/recent', methods=['GET'])
def api_alerts_router_recent():
    try:
        from tools.tools_alerts_router_db import list_recent_alerts as _list_alerts
        limit = int((request.args.get('limit') or '50').split()[0])
        source = request.args.get('source')
        severity = request.args.get('severity')
        res = _list_alerts(limit=limit, source=source, severity=severity)
        return jsonify({'success': bool(res.get('success', True)), 'rows': res.get('rows', [])})
    except Exception as e:
        logger.error(f"alerts router recent failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@bp_alerts.route('/api/alerts/router/config', methods=['GET', 'POST'])
def api_alerts_router_config():
    try:
        alerts_router_service = get_alerts_router_service()
        if alerts_router_service is None:
            return jsonify({'success': False, 'error': 'alerts router not available'}), 503
        if request.method == 'GET':
            return jsonify({'success': True, 'config': alerts_router_service.get_config()})
        data = request.get_json(force=True, silent=True) or {}
        res = alerts_router_service.update_config(data)
        return jsonify(res), (200 if res.get('success') else 400)
    except Exception as e:
        logger.error(f"alerts router config failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500
