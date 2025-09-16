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


@bp_admin_logging.route("/api/admin/logging/preset", methods=["POST"])  # type: ignore[misc]
def apply_logging_preset() -> Any:
    """Apply a logging preset: quiet | normal | debug.

    Body: { "preset": "quiet|normal|debug", "include_discord_debug": false? }
    Returns the effective logging configuration after applying the preset.
    """
    try:
        payload: Dict[str, Any] = request.get_json(force=True) or {}
        preset = str(payload.get("preset", "quiet")).lower()
        include_discord_debug = bool(payload.get("include_discord_debug", False))

        if preset not in ("quiet", "normal", "debug"):
            return jsonify({"success": False, "error": "preset must be one of: quiet|normal|debug"}), 400

        if preset == "quiet":
            # Minimize console noise; keep errors and critical warnings only
            update_root_level("WARNING")
            update_module_levels({
                # First-party modules
                "server": "WARNING",
                "orchestrator": "WARNING",
                "alerts": "WARNING",
                "stake_tools": "WARNING",
                "stake_tools_enhanced": "WARNING",
                "bittensor": "WARNING",
                "data_export": "WARNING",
                "tools.tools_subnet": "WARNING",
                "api": "ERROR",
                # Conversation summaries to file; quiet on console
                "discord_conversation": "WARNING",
                # Third-party
                "werkzeug": "WARNING",
                "sqlalchemy.engine": "WARNING",
                # Discord library is very chatty; suppress most logs
                "discord": "ERROR",
                "discord.http": "ERROR",
                "discord.gateway": "ERROR",
                "discord.client": "ERROR",
                "discord.webhook": "ERROR",
                "discord.webhook.async_": "ERROR",
                "asyncio": "WARNING",
            })
            set_console_format("console")
        elif preset == "normal":
            # Balanced defaults suitable for day-to-day dev
            update_root_level("INFO")
            update_module_levels({
                "server": "INFO",
                "orchestrator": "INFO",
                "alerts": "INFO",
                "stake_tools": "INFO",
                "stake_tools_enhanced": "INFO",
                "bittensor": "INFO",
                "data_export": "INFO",
                "tools.tools_subnet": "INFO",
                "api": "INFO",
                "discord_conversation": "INFO",
                "werkzeug": "WARNING",
                "sqlalchemy.engine": "WARNING",
                "discord": "WARNING",
                "discord.http": "WARNING",
                "discord.gateway": "WARNING",
                "discord.client": "WARNING",
                "discord.webhook": "WARNING",
                "discord.webhook.async_": "WARNING",
                "asyncio": "WARNING",
            })
            set_console_format("console")
        else:  # debug
            update_root_level("DEBUG")
            # Keep discord suppressed unless explicitly requested
            discord_level = "DEBUG" if include_discord_debug else "WARNING"
            update_module_levels({
                "server": "DEBUG",
                "orchestrator": "DEBUG",
                "alerts": "DEBUG",
                "stake_tools": "DEBUG",
                "stake_tools_enhanced": "DEBUG",
                "bittensor": "DEBUG",
                "data_export": "DEBUG",
                "tools.tools_subnet": "DEBUG",
                "api": "DEBUG",
                "discord_conversation": "INFO",
                "werkzeug": "WARNING",
                "sqlalchemy.engine": "WARNING",
                "discord": discord_level,
                "discord.http": discord_level,
                "discord.gateway": discord_level,
                "discord.client": discord_level,
                "discord.webhook": discord_level,
                "discord.webhook.async_": discord_level,
                "asyncio": "WARNING",
            })
            set_console_format("console")

        return jsonify({"success": True, "preset": preset, **get_current_logging_config()})
    except Exception as e:
        _logger.error(f"Failed to apply preset: {e}")
        return jsonify({"success": False, "error": str(e)}), 500
