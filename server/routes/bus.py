from __future__ import annotations

from flask import Blueprint, jsonify, request

from config.logging_config import get_logger
from services.events.message_bus import get_global_bus


bp_bus = Blueprint("bus", __name__, url_prefix="/api/bus")
logger = get_logger("routes.bus", extra={"service": "api"})


@bp_bus.get("/topics")
def bus_topics():
    bus = get_global_bus()
    return jsonify({"success": True, "topics": bus.topics(), "stats": bus.stats()})


@bp_bus.post("/publish")
def bus_publish():
    try:
        data = request.get_json(silent=True) or {}
        topic = (data.get("topic") or "").strip()
        payload = data.get("payload") or {}
        if not topic:
            return jsonify({"success": False, "error": "missing topic"}), 400
        bus = get_global_bus()
        out = bus.publish(topic, payload)
        return jsonify({"success": True, "delivered": len(out)})
    except Exception as e:  # noqa: BLE001
        logger.error(f"/api/bus/publish failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

