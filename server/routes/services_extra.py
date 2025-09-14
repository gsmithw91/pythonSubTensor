from __future__ import annotations

from typing import Any, Dict

from flask import Blueprint, jsonify, request

from config.logging_config import get_logger
from server.service_hub import (
    get_ohlc_service,
    get_minute_spike_service,
    get_anomaly_service,
    get_price_alert_service,
    get_all_subnet_alert_service,
    get_rebalance_exec_service,
    get_service,
)


bp_services_extra = Blueprint("services_extra", __name__, url_prefix="/api")
logger = get_logger("routes.services_extra", extra={"service": "routes.services_extra"})


def _status_of(svc: Any) -> Dict[str, Any]:
    if svc is None:
        return {"running": False}
    try:
        if hasattr(svc, "status"):
            st = svc.status()
            return st if isinstance(st, dict) else {"running": True}
    except Exception:
        pass
    return {"running": True}


def _run_now(svc: Any) -> Dict[str, Any]:
    if svc is None:
        return {"success": False, "error": "Service not initialized"}
    for name in ("run_now", "run_cycle_now", "execute_now", "tick", "run"):
        fn = getattr(svc, name, None)
        if callable(fn):
            try:
                res = fn()  # type: ignore[misc]
                return {"success": True, "method": name, "result": res}
            except Exception as e:  # noqa: BLE001
                return {"success": False, "method": name, "error": str(e)}
    return {"success": False, "error": "No supported run method"}


# --- Status endpoints ---

@bp_services_extra.get("/services/ohlc-minute/status")
def ohlc_status():
    try:
        svc = get_ohlc_service()
        return jsonify({"success": True, "service": _status_of(svc)})
    except Exception as e:  # noqa: BLE001
        logger.error(f"ohlc status failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_services_extra.get("/services/minute-spike/status")
def minute_spike_status():
    try:
        svc = get_minute_spike_service()
        return jsonify({"success": True, "service": _status_of(svc)})
    except Exception as e:  # noqa: BLE001
        logger.error(f"minute spike status failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_services_extra.get("/services/anomaly/status")
def anomaly_status():
    try:
        svc = get_anomaly_service()
        return jsonify({"success": True, "service": _status_of(svc)})
    except Exception as e:  # noqa: BLE001
        logger.error(f"anomaly status failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_services_extra.post("/services/anomaly/run-now")
def anomaly_run_now():
    try:
        svc = get_anomaly_service()
        return jsonify(_run_now(svc))
    except Exception as e:  # noqa: BLE001
        logger.error(f"anomaly run-now failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_services_extra.get("/anomalies/recent")
def anomalies_recent():
    try:
        from tools.tools_anomalies_db import list_recent_anomalies as _list_anoms
        limit = int((request.args.get("limit") or "50").split()[0])
        res = _list_anoms(limit=limit)
        return jsonify({"success": bool(res.get("success", True)), "rows": res.get("rows", [])})
    except Exception as e:  # noqa: BLE001
        logger.error(f"anomalies recent failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_services_extra.get("/services/price-alert/status")
def price_alert_status():
    try:
        svc = get_price_alert_service()
        return jsonify({"success": True, "service": _status_of(svc)})
    except Exception as e:  # noqa: BLE001
        logger.error(f"price alert status failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_services_extra.get("/services/five-minute-alert/status")
def five_minute_alert_status():
    try:
        svc = get_service("five_minute_alert_service")
        return jsonify({"success": True, "service": _status_of(svc)})
    except Exception as e:  # noqa: BLE001
        logger.error(f"five-minute alert status failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_services_extra.get("/services/all-subnet-alert/status")
def all_subnet_alert_status():
    try:
        svc = get_all_subnet_alert_service()
        return jsonify({"success": True, "service": _status_of(svc)})
    except Exception as e:  # noqa: BLE001
        logger.error(f"all-subnet alert status failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_services_extra.get("/services/rebalance-exec/status")
def rebalance_exec_status():
    try:
        svc = get_rebalance_exec_service()
        if svc is None:
            from os import getenv
            return jsonify({"success": True, "running": False, "enabled": getenv("ENABLE_REBALANCE_EXECUTION_SERVICE", "0") in ("1", "true", "True")})
        st = _status_of(svc)
        return jsonify({"success": True, **st})
    except Exception as e:  # noqa: BLE001
        return jsonify({"success": False, "error": str(e)}), 500


@bp_services_extra.get("/services/portfolio-risk/status")
def portfolio_risk_status():
    try:
        svc = get_service("portfolio_risk_service")
        if svc is None:
            return jsonify({"success": False, "running": False, "error": "Service not initialized"}), 503
        return jsonify({"success": True, "service": _status_of(svc)})
    except Exception as e:  # noqa: BLE001
        logger.error(f"portfolio risk status failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_services_extra.get("/services/discord-bot/status")
def discord_bot_status():
    try:
        svc = get_service("discord_service")
        if svc is None:
            return jsonify({"running": False, "error": "Service not initialized"}), 503
        return jsonify({"success": True, "service": _status_of(svc)})
    except Exception as e:  # noqa: BLE001
        logger.error(f"discord bot status failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


# --- Action endpoints ---

@bp_services_extra.post("/services/minute-spike/run-now")
def minute_spike_run_now():
    try:
        return jsonify(_run_now(get_minute_spike_service()))
    except Exception as e:  # noqa: BLE001
        logger.error(f"minute spike run-now failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_services_extra.post("/services/price-alert/run-now")
def price_alert_run_now():
    try:
        return jsonify(_run_now(get_price_alert_service()))
    except Exception as e:  # noqa: BLE001
        logger.error(f"price alert run-now failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_services_extra.post("/services/five-minute-alert/run-now")
def five_minute_alert_run_now():
    try:
        return jsonify(_run_now(get_service("five_minute_alert_service")))
    except Exception as e:  # noqa: BLE001
        logger.error(f"five-minute alert run-now failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_services_extra.post("/services/all-subnet-alert/run-now")
def all_subnet_alert_run_now():
    try:
        return jsonify(_run_now(get_all_subnet_alert_service()))
    except Exception as e:  # noqa: BLE001
        logger.error(f"all-subnet alert run-now failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_services_extra.post("/services/rebalance-exec/run-now")
def rebalance_exec_run_now():
    try:
        return jsonify(_run_now(get_rebalance_exec_service()))
    except Exception as e:  # noqa: BLE001
        logger.error(f"rebalance-exec run-now failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_services_extra.route("/services/portfolio-risk/config", methods=["GET", "POST"])
def portfolio_risk_config():
    try:
        svc = get_service("portfolio_risk_service")
        if svc is None:
            return jsonify({"success": False, "error": "Service not initialized"}), 503
        if request.method == "GET":
            return jsonify({"success": True, "config": svc.get_config()})
        data = request.get_json(force=True) or {}
        res = svc.update_config(data)
        return jsonify(res), (200 if res.get("success") else 400)
    except Exception as e:  # noqa: BLE001
        logger.error(f"portfolio risk config failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_services_extra.get("/services/portfolio-risk/run-now")
def portfolio_risk_run_now():
    try:
        return jsonify(_run_now(get_service("portfolio_risk_service")))
    except Exception as e:  # noqa: BLE001
        logger.error(f"portfolio risk run-now failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

