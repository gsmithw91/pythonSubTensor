from __future__ import annotations

from flask import Blueprint, jsonify, request

from config.logging_config import get_logger

bp_risk = Blueprint("risk", __name__)
logger = get_logger("server.risk", extra={"service": "server"})


@bp_risk.route('/api/risk/config', methods=['GET'])
def api_risk_config_get():
    try:
        from tools import tools_stake_enhanced as _tse
        res = _tse.get_risk_config.invoke({}) if hasattr(_tse.get_risk_config, 'invoke') else _tse.get_risk_config()
        return jsonify({"success": True, **(res or {})})
    except Exception as e:
        logger.error(f"risk config get failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_risk.route('/api/risk/config', methods=['POST'])
def api_risk_config_update():
    try:
        from tools import tools_stake_enhanced as _tse
        payload = request.get_json(force=True) or {}
        res = _tse.update_risk_config.invoke(payload) if hasattr(_tse.update_risk_config, 'invoke') else _tse.update_risk_config(**payload)
        return jsonify(res)
    except Exception as e:
        logger.error(f"risk config update failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_risk.route('/api/risk/profiles', methods=['GET'])
def api_risk_profiles():
    try:
        from tools import tools_stake_enhanced as _tse
        res = _tse.list_risk_profiles.invoke({}) if hasattr(_tse.list_risk_profiles, 'invoke') else _tse.list_risk_profiles()
        return jsonify(res)
    except Exception as e:
        logger.error(f"risk profiles failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_risk.route('/api/risk/profiles/save', methods=['POST'])
def api_risk_profiles_save():
    try:
        from tools import tools_stake_enhanced as _tse
        payload = request.get_json(force=True) or {}
        res = _tse.save_risk_profile.invoke(payload) if hasattr(_tse.save_risk_profile, 'invoke') else _tse.save_risk_profile(**payload)
        return jsonify(res)
    except Exception as e:
        logger.error(f"risk profile save failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_risk.route('/api/risk/profiles/activate', methods=['POST'])
def api_risk_profiles_activate():
    try:
        from tools import tools_stake_enhanced as _tse
        payload = request.get_json(force=True) or {}
        res = _tse.activate_risk_profile.invoke(payload) if hasattr(_tse.activate_risk_profile, 'invoke') else _tse.activate_risk_profile(**payload)
        return jsonify(res)
    except Exception as e:
        logger.error(f"risk profile activate failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_risk.route('/api/risk/profiles/<name>', methods=['DELETE'])
def api_risk_profile_delete(name: str):
    try:
        from tools import tools_stake_enhanced as _tse
        res = _tse.delete_risk_profile.invoke({"name": name}) if hasattr(_tse.delete_risk_profile, 'invoke') else _tse.delete_risk_profile(name=name)
        return jsonify(res)
    except Exception as e:
        logger.error(f"risk profile delete failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

