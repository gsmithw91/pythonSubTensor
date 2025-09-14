from __future__ import annotations

from flask import Blueprint, jsonify, request

from config.logging_config import get_logger


bp_alerts_admin = Blueprint("alerts_admin", __name__, url_prefix="/api")
logger = get_logger("routes.alerts_admin", extra={"service": "routes.alerts_admin"})


@bp_alerts_admin.route('/alerts/rules', methods=['GET', 'POST'])
def alert_rules():
    try:
        from tools.tools_alerts import (
            list_alert_rules,
            create_alert_rule,
            update_alert_rule,
            delete_alert_rule,  # noqa: F401 (used in /rules/<id>)
            get_recent_alerts,  # noqa: F401 (used below)
            create_price_change_alert,
            create_volume_spike_alert,
        )
        if request.method == 'GET':
            active_only = str(request.args.get('active_only', '1')).strip() in ('1', 'true', 'True')
            res = list_alert_rules.invoke({"active_only": active_only}) if hasattr(list_alert_rules, 'invoke') else list_alert_rules(active_only=active_only)
            return jsonify(res)
        data = request.get_json(force=True) or {}
        if data.get('preset') == 'price_change':
            res = create_price_change_alert.invoke(data) if hasattr(create_price_change_alert, 'invoke') else create_price_change_alert(**data)
            return jsonify(res), (200 if res.get('success') else 400)
        if data.get('preset') == 'volume_spike':
            res = create_volume_spike_alert.invoke(data) if hasattr(create_volume_spike_alert, 'invoke') else create_volume_spike_alert(**data)
            return jsonify(res), (200 if res.get('success') else 400)
        res = create_alert_rule.invoke(data) if hasattr(create_alert_rule, 'invoke') else create_alert_rule(**data)
        return jsonify(res), (200 if res.get('success') else 400)
    except Exception as e:  # noqa: BLE001
        logger.error(f"alert rules failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_alerts_admin.route('/alerts/rules/<rule_id>', methods=['PATCH', 'DELETE'])
def alert_rule_modify(rule_id: str):
    try:
        from tools.tools_alerts import update_alert_rule, delete_alert_rule
        if request.method == 'PATCH':
            data = request.get_json(force=True) or {}
            res = update_alert_rule.invoke({"rule_id": rule_id, **data}) if hasattr(update_alert_rule, 'invoke') else update_alert_rule(rule_id=rule_id, **data)
            return jsonify(res), (200 if res.get('success') else 400)
        res = delete_alert_rule.invoke({"rule_id": rule_id}) if hasattr(delete_alert_rule, 'invoke') else delete_alert_rule(rule_id)
        return jsonify(res), (200 if res.get('success') else 400)
    except Exception as e:  # noqa: BLE001
        logger.error(f"alert rule modify failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_alerts_admin.route('/alerts/recent', methods=['GET'])
def alerts_recent():
    try:
        from tools.tools_alerts import get_recent_alerts
        hours = int(str(request.args.get('hours', '24')).split()[0])
        res = get_recent_alerts.invoke({"hours": hours}) if hasattr(get_recent_alerts, 'invoke') else get_recent_alerts(hours=hours)
        return jsonify(res)
    except Exception as e:  # noqa: BLE001
        logger.error(f"alerts recent failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_alerts_admin.route('/services/alerts/tiers/snapshot', methods=['GET'])
def alerts_tiers_snapshot():
    try:
        from services.alerts.alert_tier_manager import AlertTierManager
        from server.service_hub import get_service
        atm = get_service('alert_tier_manager')
        if atm is None:
            # Best effort construct a temporary manager if not present
            atm = AlertTierManager()
        return jsonify({"success": True, "tiers": atm.snapshot()})
    except Exception as e:  # noqa: BLE001
        logger.error(f"tiers snapshot failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_alerts_admin.route('/services/alerts/tiers/promote', methods=['POST'])
def alerts_tiers_promote():
    try:
        from server.service_hub import get_service
        atm = get_service('alert_tier_manager')
        if atm is None:
            return jsonify({"success": False, "error": "tier manager unavailable"}), 503
        data = request.get_json(force=True) or {}
        return jsonify(atm.promote(**data))
    except Exception as e:  # noqa: BLE001
        logger.error(f"tiers promote failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_alerts_admin.route('/services/alerts/tiers/promote-batch', methods=['POST'])
def alerts_tiers_promote_batch():
    try:
        from server.service_hub import get_service
        atm = get_service('alert_tier_manager')
        if atm is None:
            return jsonify({"success": False, "error": "tier manager unavailable"}), 503
        data = request.get_json(force=True) or {}
        return jsonify(atm.promote_batch(**data))
    except Exception as e:  # noqa: BLE001
        logger.error(f"tiers promote-batch failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_alerts_admin.route('/services/alerts/tiers/demote', methods=['POST'])
def alerts_tiers_demote():
    try:
        from server.service_hub import get_service
        atm = get_service('alert_tier_manager')
        if atm is None:
            return jsonify({"success": False, "error": "tier manager unavailable"}), 503
        data = request.get_json(force=True) or {}
        return jsonify(atm.demote(**data))
    except Exception as e:  # noqa: BLE001
        logger.error(f"tiers demote failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_alerts_admin.route('/services/alerts/tiers/remove', methods=['POST'])
def alerts_tiers_remove():
    try:
        from server.service_hub import get_service
        atm = get_service('alert_tier_manager')
        if atm is None:
            return jsonify({"success": False, "error": "tier manager unavailable"}), 503
        data = request.get_json(force=True) or {}
        return jsonify(atm.remove(**data))
    except Exception as e:  # noqa: BLE001
        logger.error(f"tiers remove failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_alerts_admin.route('/services/alerts/config', methods=['GET','POST'])
def alerts_config():
    try:
        from server.service_hub import get_alerts_router_service
        ars = get_alerts_router_service()
        if ars is None:
            return jsonify({'success': False, 'error': 'alerts router not available'}), 503
        if request.method == 'GET':
            return jsonify({'success': True, 'config': ars.get_config()})
        data = request.get_json(force=True, silent=True) or {}
        res = ars.update_config(data)
        return jsonify(res), (200 if res.get('success') else 400)
    except Exception as e:  # noqa: BLE001
        logger.error(f"alerts config failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500

