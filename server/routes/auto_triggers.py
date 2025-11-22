#!/usr/bin/env python3
"""Placeholder routes for automated trigger management.

The historic implementation was lost; this file offers minimal endpoints so the
API surface remains stable for the frontend and tests.  Routes intentionally
return simple JSON payloads describing current status until a richer workflow is
reintroduced.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict

from flask import Blueprint, jsonify, request

from config.logging_config import get_logger

logger = get_logger("routes.auto_triggers", extra={"service": "api"})

bp_auto_triggers = Blueprint("auto_triggers", __name__, url_prefix="/api/auto-triggers")

# In-memory stub store (process-local)
_TRIGGERS: Dict[str, Dict[str, Any]] = {}


@bp_auto_triggers.get("/")
def list_triggers():
    """Return the currently registered stub triggers."""
    return jsonify({"success": True, "triggers": list(_TRIGGERS.values())})


@bp_auto_triggers.post("/")
def create_trigger():
    payload = request.get_json(silent=True) or {}
    name = str(payload.get("name") or f"trigger-{len(_TRIGGERS)+1}")
    trigger = {
        "name": name,
        "created_at": datetime.utcnow().isoformat(),
        "enabled": bool(payload.get("enabled", True)),
        "conditions": payload.get("conditions", {}),
        "actions": payload.get("actions", []),
    }
    _TRIGGERS[name] = trigger
    logger.info("Stub trigger registered", extra={"name": name})
    return jsonify({"success": True, "trigger": trigger}), 201


@bp_auto_triggers.delete("/<string:name>")
def delete_trigger(name: str):
    removed = _TRIGGERS.pop(name, None)
    if not removed:
        return jsonify({"success": False, "error": "not_found"}), 404
    logger.info("Stub trigger removed", extra={"name": name})
    return jsonify({"success": True})


__all__ = ["bp_auto_triggers"]
