from __future__ import annotations

"""
Services Blueprint

Consolidated endpoints for background service status and lightweight actions.
This avoids importing server/app_enhanced.py directly and uses server.service_hub
for instance access to prevent circular imports during refactor.

Routes:
- GET /api/services/status            -> overall snapshot of known services
- POST /api/services/run-now          -> trigger a single-cycle run on a service (best-effort)

Planned (APP_ENHANCE.md):
- Additional actions (start/stop/restart), alerts tiers/rules, presets, etc.
"""

from typing import Any, Dict, Optional

from flask import Blueprint, jsonify, request

from config.logging_config import get_logger
from server.service_hub import (
    get_discord_service,
    get_price_alert_service,
    get_all_subnet_alert_service,
    get_ohlc_service,
    get_rebalance_alert_service,
    get_rebalance_exec_service,
    get_anomaly_service,
    get_alerts_router_service,
    get_minute_spike_service,
    get_service,
)

bp_services = Blueprint("services", __name__, url_prefix="/api/services")
logger = get_logger("services", extra={"service": "routes.services"})


# -------- Helpers ---------

def _service_status(name: str, svc: Any) -> Dict[str, Any]:
    """Return a normalized status dict for a service instance with best-effort introspection."""
    info: Dict[str, Any] = {"name": name, "available": svc is not None}
    if svc is None:
        return info
    # Prefer a standardized interface if present
    try:
        if hasattr(svc, "status") and callable(getattr(svc, "status")):
            info.update({"status": svc.status()})
    except Exception as e:
        info.setdefault("errors", []).append(f"status() failed: {e}")
    try:
        if hasattr(svc, "health_check") and callable(getattr(svc, "health_check")):
            info.update({"health": svc.health_check()})
    except Exception as e:
        info.setdefault("errors", []).append(f"health_check() failed: {e}")
    try:
        if hasattr(svc, "get_metrics") and callable(getattr(svc, "get_metrics")):
            info.update({"metrics": svc.get_metrics()})
    except Exception as e:
        info.setdefault("errors", []).append(f"get_metrics() failed: {e}")
    # Fallbacks commonly found on our services
    try:
        if "status" not in info:
            # Some services expose .running or .is_running
            if hasattr(svc, "is_running"):
                info["status"] = {"running": bool(getattr(svc, "is_running"))}
            elif hasattr(svc, "running"):
                info["status"] = {"running": bool(getattr(svc, "running"))}
    except Exception:
        pass
    return info


def _try_run_now(svc: Any) -> Dict[str, Any]:
    """Attempt a one-shot execution on a service via common method names."""
    if svc is None:
        return {"success": False, "error": "service not available"}
    # Common method names across our services
    for meth in ("run_now", "run_cycle", "execute_now", "tick", "run"):
        fn = getattr(svc, meth, None)
        if callable(fn):
            try:
                res = fn()  # type: ignore[misc]
                return {"success": True, "method": meth, "result": res}
            except TypeError:
                # Some run_now accept optional kwargs, retry with none
                try:
                    res = fn(**{})  # type: ignore[misc]
                    return {"success": True, "method": meth, "result": res}
                except Exception as e:  # noqa: BLE001
                    return {"success": False, "method": meth, "error": str(e)}
            except Exception as e:  # noqa: BLE001
                return {"success": False, "method": meth, "error": str(e)}
    return {"success": False, "error": "no supported action method found"}


# -------- Routes ---------

@bp_services.get("/status")
def services_status():
    """Aggregate service status/health/metrics for UI diagnostics.

    Response shape: { success, services: [ {name, available, status?, health?, metrics?, errors?} ] }
    """
    try:
        services: Dict[str, Optional[Any]] = {
            "discord_bot": get_discord_service(),
            "price_alert": get_price_alert_service(),
            "all_subnet_alert": get_all_subnet_alert_service(),
            "ohlc_minute": get_ohlc_service(),
            "rebalance_alert": get_rebalance_alert_service(),
            "rebalance_exec": get_rebalance_exec_service(),
            "anomaly_detector": get_anomaly_service(),
            "alerts_router": get_alerts_router_service(),
            "minute_spike": get_minute_spike_service(),
            # Extra references possibly set via set_service
            "subnet_docs": get_service("subnet_docs_service"),
            "price_snapshot": get_service("price_snapshot_service"),
        }
        result = [_service_status(k, v) for k, v in services.items()]
        return jsonify({"success": True, "services": result})
    except Exception as e:  # noqa: BLE001
        logger.error(f"/api/services/status failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_services.post("/run-now")
def services_run_now():
    """Trigger a best-effort single-cycle action on a named service.

    Body: { "service": "minute_spike" | "price_alert" | ... }
    """
    try:
        data = request.get_json(silent=True) or {}
        name = str(data.get("service") or "").strip()
        if not name:
            return jsonify({"success": False, "error": "missing 'service'"}), 400
        # Resolve by canonical names we used above
        svc_map = {
            "discord_bot": get_discord_service,
            "price_alert": get_price_alert_service,
            "all_subnet_alert": get_all_subnet_alert_service,
            "ohlc_minute": get_ohlc_service,
            "rebalance_alert": get_rebalance_alert_service,
            "rebalance_exec": get_rebalance_exec_service,
            "anomaly_detector": get_anomaly_service,
            "alerts_router": get_alerts_router_service,
            "minute_spike": get_minute_spike_service,
            "subnet_docs": lambda: get_service("subnet_docs_service"),
            "price_snapshot": lambda: get_service("price_snapshot_service"),
        }
        getter = svc_map.get(name)
        if getter is None:
            return jsonify({"success": False, "error": f"unknown service '{name}'"}), 400
        svc = getter()
        outcome = _try_run_now(svc)
        return jsonify({"success": outcome.get("success", False), "service": name, **outcome})
    except Exception as e:  # noqa: BLE001
        logger.error(f"/api/services/run-now failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500
