from __future__ import annotations

from typing import Dict, Any

from flask import Blueprint, jsonify, request

from config.logging_config import (
    update_root_level,
    update_module_levels,
    set_console_format,
    get_current_logging_config,
    get_logger,
)


bp_admin_logging = Blueprint("admin_logging", __name__)
_logger = get_logger("server.admin_logging", extra={"service": "server"})


@bp_admin_logging.route("/api/admin/logging/level", methods=["GET"])  # type: ignore[misc]
def get_logging_level() -> Any:
    try:
        return jsonify({"success": True, **get_current_logging_config()})
    except Exception as e:
        _logger.error(f"Failed to get logging config: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_admin_logging.route("/api/admin/logging/level", methods=["POST"])  # type: ignore[misc]
def set_logging_level() -> Any:
    try:
        payload: Dict[str, Any] = request.get_json(force=True) or {}
        level = str(payload.get("level", "INFO"))
        update_root_level(level)
        return jsonify({"success": True, **get_current_logging_config()})
    except Exception as e:
        _logger.error(f"Failed to set root log level: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_admin_logging.route("/api/admin/logging/modules", methods=["POST"])  # type: ignore[misc]
def set_module_levels() -> Any:
    try:
        payload: Dict[str, Any] = request.get_json(force=True) or {}
        levels = payload.get("levels", {}) or {}
        if not isinstance(levels, dict):
            return jsonify({"success": False, "error": "levels must be an object"}), 400
        update_module_levels({str(k): str(v) for k, v in levels.items()})
        return jsonify({"success": True, **get_current_logging_config()})
    except Exception as e:
        _logger.error(f"Failed to set module levels: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_admin_logging.route("/api/admin/logging/format", methods=["POST"])  # type: ignore[misc]
def set_logging_format() -> Any:
    try:
        payload: Dict[str, Any] = request.get_json(force=True) or {}
        fmt = str(payload.get("format", "console")).lower()
        if fmt not in ("console", "json"):
            return jsonify({"success": False, "error": "format must be 'console' or 'json'"}), 400
        set_console_format(fmt)
        return jsonify({"success": True, **get_current_logging_config()})
    except Exception as e:
        _logger.error(f"Failed to set format: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

