from __future__ import annotations

import json
import os
import glob
import re
from datetime import datetime
from typing import Any, Dict, List

from flask import Blueprint, jsonify, request

from config.logging_config import get_logger

# Import shared state from the main app module for now (step-2 coupling)
from pathlib import Path
from server.service_hub import (
    get_discord_service as _hub_discord,
    get_price_alert_service as _hub_price_alert,
    get_all_subnet_alert_service as _hub_all_subnet,
    get_ohlc_service as _hub_ohlc,
    get_rebalance_alert_service as _hub_rebalance_alert,
    get_rebalance_exec_service as _hub_rebalance_exec,
    get_anomaly_service as _hub_anomaly,
    get_alerts_router_service as _hub_alerts_router,
    get_minute_spike_service as _hub_minute_spike,
)
from config.logging_config import get_logger as _get_logger

_server_logger = _get_logger("server", extra={"service": "server"})
project_root = Path(__file__).resolve().parents[1]
APP_ENV = os.getenv("APP_ENV", "development")


bp_health = Blueprint("health", __name__)
logger = get_logger("server.health", extra={"service": "server"})


def _bool_env(name: str, default: bool = False) -> bool:
    try:
        val = os.getenv(name)
        if val is None:
            return default
        return str(val).strip() in ("1", "true", "True")
    except Exception:
        return default


def _fb(name: str):
    """Prefer server.app_enhanced globals (tests often override these)."""
    try:
        import server.app_enhanced as _mod
        return getattr(_mod, name, None)
    except Exception:
        return None


def _prefer_global(name: str, hub_getter):
    g = _fb(name)
    return g if g is not None else hub_getter()


def compute_health_checklist() -> Dict[str, Any]:
    checks: List[Dict[str, Any]] = []

    # Discord bot
    try:
        enabled = _bool_env("ENABLE_DISCORD_BOT", True)
        running = False
        default_channel_id = None
        log_channel_id = None
        ds = _prefer_global('discord_service', _hub_discord)
        if ds is not None:
            try:
                if hasattr(ds, 'is_running'):
                    running = bool(ds.is_running())
                else:
                    st = ds.status()
                    running = bool(st.get('running'))
                default_channel_id = getattr(getattr(ds, 'config', None), 'default_channel_id', None) or getattr(ds, 'default_channel_id', None)
                log_channel_id = getattr(getattr(ds, 'config', None), 'log_channel_id', None)
            except Exception:
                pass
        checks.append({
            "name": "discord_bot",
            "ok": bool(running if enabled else True),
            "enabled": enabled,
            "details": {"running": running, "default_channel_id": default_channel_id, "log_channel_id": log_channel_id},
        })
    except Exception:
        checks.append({"name": "discord_bot", "ok": False, "enabled": _bool_env("ENABLE_DISCORD_BOT", True), "details": {"error": "check_failed"}})

    # Price Alert Service
    try:
        enabled = _bool_env("ENABLE_PRICE_ALERT_SERVICE", True)
        st = {}
        pas = _prefer_global('price_alert_service', _hub_price_alert)
        if pas is not None:
            try:
                st = pas.status() or {}
            except Exception:
                st = {"running": False}
        interval = int((os.getenv("PRICE_ALERT_INTERVAL_SECONDS") or "900").split()[0])
        checks.append({
            "name": "price_alert_service",
            "ok": bool((st.get('running') if isinstance(st, dict) else False) if enabled else True),
            "enabled": enabled,
            "details": {
                "running": bool(st.get('running')) if isinstance(st, dict) else False,
                "interval_seconds": st.get('interval_seconds', interval),
                "alert_channel_id": st.get('alert_channel_id') if isinstance(st, dict) else None,
                "min_change_pct": st.get('min_change_pct') if isinstance(st, dict) else None,
            },
        })
    except Exception:
        checks.append({"name": "price_alert_service", "ok": False, "enabled": _bool_env("ENABLE_PRICE_ALERT_SERVICE", True), "details": {"error": "check_failed"}})

    # All Subnets Alert Service
    try:
        enabled = _bool_env("ENABLE_ALL_SUBNET_ALERT_SERVICE", True)
        st = {}
        asa = _prefer_global('all_subnet_alert_service', _hub_all_subnet)
        if asa is not None:
            try:
                st = asa.status() or {}
            except Exception:
                st = {"running": False}
        interval = int((os.getenv("ALL_SUBNET_ALERT_INTERVAL_SECONDS") or "3600").split()[0])
        checks.append({
            "name": "all_subnet_alert_service",
            "ok": bool((st.get('running') if isinstance(st, dict) else False) if enabled else True),
            "enabled": enabled,
            "details": {
                "running": bool(st.get('running')) if isinstance(st, dict) else False,
                "interval_seconds": st.get('interval_seconds', interval),
                "alert_channel_id": st.get('alert_channel_id') if isinstance(st, dict) else None,
                "top_n": st.get('top_n') if isinstance(st, dict) else None,
            },
        })
    except Exception:
        checks.append({"name": "all_subnet_alert_service", "ok": False, "enabled": _bool_env("ENABLE_ALL_SUBNET_ALERT_SERVICE", True), "details": {"error": "check_failed"}})

    # OHLC minute service
    try:
        st = {}
        ohlc = _prefer_global('ohlc_service', _hub_ohlc)
        if ohlc is not None:
            try:
                st = ohlc.status() or {}
            except Exception:
                st = {"running": False}
        checks.append({
            "name": "ohlc_minute_service",
            "ok": bool(st.get('running')) if isinstance(st, dict) else False,
            "enabled": True,
            "details": {
                "running": bool(st.get('running')) if isinstance(st, dict) else False,
                "interval_seconds": st.get('interval_seconds'),
                "resolution": st.get('resolution'),
                "last_cycle": (st.get('stats') or {}).get('last_cycle') if isinstance(st.get('stats'), dict) else None,
            },
        })
    except Exception:
        checks.append({"name": "ohlc_minute_service", "ok": False, "enabled": True, "details": {"error": "check_failed"}})

    # Minute Spike Collector
    try:
        st = {}
        mss = _prefer_global('minute_spike_service', _hub_minute_spike)
        if mss is not None:
            try:
                st = mss.status() or {}
            except Exception:
                st = {"running": False}
        checks.append({
            "name": "minute_spike_service",
            "ok": bool(st.get('running')) if isinstance(st, dict) else False,
            "enabled": True,
            "details": st if isinstance(st, dict) else {"running": False},
        })
    except Exception:
        checks.append({"name": "minute_spike_service", "ok": False, "enabled": True, "details": {"error": "check_failed"}})

    # Alerts Router
    try:
        ars = _prefer_global('alerts_router_service', _hub_alerts_router)
        cfg = ars.get_config() if ars is not None else None
        checks.append({"name": "alerts_router", "ok": True if cfg else False, "enabled": True, "details": {"channels": (cfg.get('channels') or {}) if cfg else {}}})
    except Exception:
        checks.append({"name": "alerts_router", "ok": False, "enabled": True, "details": {"error": "check_failed"}})

    # Rebalance Execution Service running check (optional)
    try:
        reb = _prefer_global('rebalance_exec_service', _hub_rebalance_exec)
        reb_status = reb.status() if reb and hasattr(reb, 'status') else {"running": False}
        checks.append({"name": "rebalance_exec_service", "ok": bool(reb_status.get('running')), "enabled": True, "details": reb_status})
    except Exception:
        checks.append({"name": "rebalance_exec_service", "ok": False, "enabled": True, "details": {"error": "check_failed"}})

    errors = [c for c in checks if not c.get('ok')]
    ok_all = len(errors) == 0
    summary = "OK" if ok_all else (", ".join([c['name'] for c in errors]) + " not healthy")
    env_summary = {
        "ENABLE_DISCORD_BOT": _bool_env("ENABLE_DISCORD_BOT", True),
        "ENABLE_PRICE_ALERT_SERVICE": _bool_env("ENABLE_PRICE_ALERT_SERVICE", True),
        "ENABLE_ALL_SUBNET_ALERT_SERVICE": _bool_env("ENABLE_ALL_SUBNET_ALERT_SERVICE", True),
        "PRICE_ALERT_INTERVAL_SECONDS": int((os.getenv("PRICE_ALERT_INTERVAL_SECONDS") or "900").split()[0]),
        "ALL_SUBNET_ALERT_INTERVAL_SECONDS": int((os.getenv("ALL_SUBNET_ALERT_INTERVAL_SECONDS") or "3600").split()[0]),
    }
    return {"ok": ok_all, "summary": summary, "checks": checks, "env": env_summary}


@bp_health.route('/api/health/checklist', methods=['GET'])
def api_health_checklist():
    try:
        data = compute_health_checklist()
        return jsonify({"success": True, "health": data, "checks": data.get("checks", [])})
    except Exception as e:
        _server_logger.error(f"Error computing health checklist: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


def _collect_service_health() -> Dict[str, Any]:
    services: Dict[str, Any] = {}

    def add(name: str, svc):
        try:
            if svc is None:
                services[name] = {"status": "degraded", "details": {"running": False}}
                return
            if hasattr(svc, 'health_check'):
                services[name] = svc.health_check()
            elif hasattr(svc, 'status'):
                st = svc.status()
                services[name] = {"status": "ok" if st.get('running') else "degraded", "details": st}
            else:
                services[name] = {"status": "unknown"}
        except Exception as e:
            services[name] = {"status": "error", "message": str(e)}

    add('ohlc_minute', _prefer_global('ohlc_service', _hub_ohlc))
    add('price_alert', _prefer_global('price_alert_service', _hub_price_alert))
    add('minute_spike', _prefer_global('minute_spike_service', _hub_minute_spike))
    add('all_subnet_alert', _prefer_global('all_subnet_alert_service', _hub_all_subnet))
    add('portfolio_risk', None)
    add('rebalance_alert', _prefer_global('rebalance_alert_service', _hub_rebalance_alert))
    add('anomaly_detector', _prefer_global('anomaly_detector_service', _hub_anomaly) or _prefer_global('anomaly_service', _hub_anomaly))
    add('alerts_router', _prefer_global('alerts_router_service', _hub_alerts_router))
    add('rebalance_exec', _prefer_global('rebalance_exec_service', _hub_rebalance_exec))
    add('discord_bot', _prefer_global('discord_service', _hub_discord))
    return services


def _collect_service_metrics() -> Dict[str, Any]:
    services: Dict[str, Any] = {}
    _fb = globals().get('_fallback')
    if _fb is None:
        def _fb(name: str):
            return None

    def add(name: str, svc):
        try:
            if svc is None:
                services[name] = {}
                return
            if hasattr(svc, 'get_metrics'):
                m = svc.get_metrics()
                try:
                    st = getattr(svc, 'stats', None)
                    if isinstance(st, dict):
                        cyc = int(st.get('cycles', 0) or 0)
                        if isinstance(m, dict) and int(m.get('cycles', 0) or 0) < cyc:
                            m['cycles'] = cyc
                except Exception:
                    pass
                services[name] = m
            elif hasattr(svc, 'status'):
                st = svc.status()
                metrics = {}
                for k in ('cycles', 'total_rows', 'total_files', 'last_imported_rows'):
                    v = (st.get('stats') or {}).get(k) if isinstance(st.get('stats'), dict) else None
                    if isinstance(v, (int, float)):
                        metrics[k] = v
                services[name] = metrics
            else:
                services[name] = {}
        except Exception:
            services[name] = {}

    add('ohlc_minute', _prefer_global('ohlc_service', _hub_ohlc))
    add('price_alert', _prefer_global('price_alert_service', _hub_price_alert))
    add('minute_spike', _prefer_global('minute_spike_service', _hub_minute_spike))
    add('all_subnet_alert', _prefer_global('all_subnet_alert_service', _hub_all_subnet))
    add('portfolio_risk', None)
    add('rebalance_alert', _prefer_global('rebalance_alert_service', _hub_rebalance_alert))
    add('anomaly_detector', _prefer_global('anomaly_detector_service', _hub_anomaly) or _prefer_global('anomaly_service', _hub_anomaly))
    add('alerts_router', _prefer_global('alerts_router_service', _hub_alerts_router))
    add('rebalance_exec', _prefer_global('rebalance_exec_service', _hub_rebalance_exec))
    add('discord_bot', _prefer_global('discord_service', _hub_discord))
    return services


@bp_health.route('/api/health', methods=['GET'])
def api_health():
    try:
        services = _collect_service_health()
        statuses = [s.get('status', 'unknown') for s in services.values()]
        overall = 'ok'
        if any(s == 'error' for s in statuses):
            overall = 'error'
        elif any(s == 'degraded' for s in statuses):
            overall = 'degraded'
        counts = {
            'ok': sum(1 for s in services.values() if s.get('status') == 'ok'),
            'degraded': sum(1 for s in services.values() if s.get('status') == 'degraded'),
            'error': sum(1 for s in services.values() if s.get('status') == 'error'),
        }
        data = {'status': overall, 'overall': {'status': overall, 'counts': counts}, 'services': services, 'env': APP_ENV}
        return jsonify({'success': True, **data})
    except Exception as e:
        _server_logger.error(f"/api/health failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@bp_health.route('/api/metrics', methods=['GET'])
def api_metrics():
    try:
        services = _collect_service_metrics()
        return jsonify({'success': True, 'services': services})
    except Exception as e:
        _server_logger.error(f"/api/metrics failed: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500


@bp_health.route('/api/metrics/price-snapshot', methods=['GET'])
def api_metrics_price_snapshot():
    try:
        metrics_path = project_root / 'data' / 'metrics' / 'price_snapshot.json'
        if metrics_path.exists():
            with open(metrics_path, 'r') as f:
                data = json.load(f)
            return jsonify({'success': True, 'snapshot': data, 'source': 'file'})
        try:
            from services.data.price_snapshot_service import run_once as snapshot_once
            data = snapshot_once(discord_notify=False)
            return jsonify({'success': True, 'snapshot': data, 'source': 'computed'})
        except Exception as e:
            _server_logger.error(f"Failed computing price snapshot: {e}")
            return jsonify({'success': False, 'error': str(e)}), 500
    except Exception as e:
        _server_logger.error(f"Error in /api/metrics/price-snapshot: {e}")
        return jsonify({'success': False, 'error': str(e)}), 500
