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
import importlib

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
from services.service_registry import get_service_registry
from services.core.generic_db_service import get_generic_db_service
from datetime import datetime
import json
import os
import yaml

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


def _resolve_service_instance(name: str) -> Optional[Any]:
    """Best-effort resolution of a service instance by registry name.

    Order:
    1) server.service_hub.get_service(name)
    2) ServiceRegistry instance reference (if set)
    3) Try to instantiate from registry metadata (if not exists)
    """
    try:
        svc = get_service(name)
        if svc is not None:
            return svc
    except Exception:
        pass
    
    try:
        registry = get_service_registry()
        info = registry.get_service(name)
        if info and getattr(info, "instance", None) is not None:
            return info.instance
        
        # Try to instantiate service from registry metadata if not available
        if info and not getattr(info, "instance", None):
            try:
                mod = importlib.import_module(info.module_path)
                cls = getattr(mod, info.class_name)
                instance = cls()
                
                # Store instance in registry for future use
                registry.set_service_instance(name, instance)
                
                # Also try to register in service hub if available
                try:
                    from server.service_hub import set_service
                    set_service(name, instance)
                except Exception:
                    pass
                
                logger.info(f"Instantiated service: {name}")
                return instance
            except Exception as e:
                logger.warning(f"Failed to instantiate service {name}: {e}")
                
    except Exception:
        pass
    return None


# -------- Routes ---------

@bp_services.get("/status")
def services_status():
    """Aggregate service status/health/metrics for UI diagnostics.

    Response shape: { success, services: [ {name, available, status?, health?, metrics?, errors?} ] }
    """
    try:
        # Get all services from registry and service hub
        registry = get_service_registry()
        all_registered = registry.get_all_services()
        
        services: Dict[str, Optional[Any]] = {}
        
        # Add services from service hub (legacy mapping)
        hub_services = {
            "discord_bot_service_enhanced": get_discord_service(),
            "price_alert_service": get_price_alert_service(),
            "all_subnets_alert_service": get_all_subnet_alert_service(),
            "ohlc_minute_service": get_ohlc_service(),
            "rebalance_alert_service": get_rebalance_alert_service(),
            "rebalance_execution_service": get_rebalance_exec_service(),
            "anomaly_detector_service": get_anomaly_service(),
            "alerts_router_service": get_alerts_router_service(),
            "minute_spike_service": get_minute_spike_service(),
            "subnet_docs_service": get_service("subnet_docs_service"),
            "price_snapshot_service": get_service("price_snapshot_service"),
        }
        
        # Add all registered services, preferring hub instances
        for service_name, service_info in all_registered.items():
            if service_name in hub_services:
                services[service_name] = hub_services[service_name]
            else:
                # Try to get from service hub or registry instance
                services[service_name] = _resolve_service_instance(service_name)
        result = [_service_status(k, v) for k, v in services.items()]
        return jsonify({"success": True, "services": result})
    except Exception as e:  # noqa: BLE001
        logger.error(f"/api/services/status failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_services.get("/registry")
def services_registry():
    """Return the full registry derived from ServiceRegistry.

    Response shape:
    {
      "success": true,
      "services": {
        "<service_name>": {
           "category": "alerts|discord|...",
           "description": str,
           "config_keys": [..],
           "api_endpoints": [..],
           "actions": {"status": "/api/services/<name>/status", "start": ..., "stop": ..., "restart": ..., "run_now": ...}
        }, ...
      }
    }
    """
    try:
        reg = get_service_registry()
        all_services = reg.get_all_services()
        payload: Dict[str, Dict[str, Any]] = {}
        for name, info in all_services.items():
            # Determine supported actions if instance is available
            inst = _resolve_service_instance(name)
            supports = {
                "start": bool(getattr(inst, "start", None)),
                "stop": bool(getattr(inst, "stop", None)),
                "restart": bool(getattr(inst, "restart", None)),
                "run_now": any(bool(getattr(inst, m, None)) for m in ("run_now", "run_cycle", "execute_now", "tick", "run")),
                "config_get": bool(getattr(inst, "get_config", None)),
                "config_update": bool(getattr(inst, "update_config", None)),
            } if inst is not None else {
                "start": False, "stop": False, "restart": False, "run_now": False, "config_get": False, "config_update": False
            }
            # If instance lacks config methods but registry declares config_keys, enable fallback
            try:
                if (not supports["config_get"] or not supports["config_update"]) and info.config_keys:
                    supports["config_get"] = True
                    supports["config_update"] = True
            except Exception:
                pass
            payload[name] = {
                "name": name,
                "category": info.category.value,
                "description": info.description,
                "config_keys": list(info.config_keys or []),
                "api_endpoints": list(info.api_endpoints or []),
                "supports": supports,
                "actions": {
                    "status": f"/api/services/{name}/status",
                    "start": f"/api/services/{name}/start",
                    "stop": f"/api/services/{name}/stop",
                    "restart": f"/api/services/{name}/restart",
                    "run_now": f"/api/services/{name}/run-now",
                    "config": f"/api/services/{name}/config",
                },
            }
        return jsonify({"success": True, "services": payload})
    except Exception as e:  # noqa: BLE001
        logger.error(f"/api/services/registry failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_services.get("/<name>/status")
def service_status(name: str):
    try:
        svc = _resolve_service_instance(name)
        st = _service_status(name, svc)
        return jsonify({"success": True, **st})
    except Exception as e:  # noqa: BLE001
        logger.error(f"status for {name} failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


def _call_method(svc: Any, method: str) -> Dict[str, Any]:
    if svc is None:
        return {"success": False, "error": "service not available"}
    fn = getattr(svc, method, None)
    if not callable(fn):
        return {"success": False, "error": f"service has no method '{method}'"}
    try:
        res = fn()  # type: ignore[misc]
        return {"success": True, "result": res}
    except Exception as e:  # noqa: BLE001
        return {"success": False, "error": str(e)}


@bp_services.post("/<name>/start")
def service_start(name: str):
    try:
        svc = _resolve_service_instance(name)
        out = _call_method(svc, "start")
        # Always 200; frontend can read success flag
        return jsonify({"service": name, **out}), 200
    except Exception as e:  # noqa: BLE001
        logger.error(f"start {name} failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_services.post("/<name>/stop")
def service_stop(name: str):
    try:
        svc = _resolve_service_instance(name)
        out = _call_method(svc, "stop")
        return jsonify({"service": name, **out}), 200
    except Exception as e:  # noqa: BLE001
        logger.error(f"stop {name} failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_services.post("/<name>/restart")
def service_restart(name: str):
    try:
        svc = _resolve_service_instance(name)
        # try restart, else stop+start
        out = _call_method(svc, "restart")
        if not out.get("success"):
            _call_method(svc, "stop")
            out = _call_method(svc, "start")
        return jsonify({"service": name, **out}), (200 if out.get("success") else 400)
    except Exception as e:  # noqa: BLE001
        logger.error(f"restart {name} failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_services.post("/<name>/run-now")
def service_run_now(name: str):
    try:
        svc = _resolve_service_instance(name)
        out = _try_run_now(svc)
        return jsonify({"service": name, **out}), 200
    except Exception as e:  # noqa: BLE001
        logger.error(f"run-now {name} failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_services.route("/<name>/config", methods=["GET", "POST"])
def service_config(name: str):
    try:
        svc = _resolve_service_instance(name)
        if svc is None:
            return jsonify({"success": False, "error": "service not available"}), 503
        reg = get_service_registry()
        info = reg.get_service(name)
        storage = (request.args.get("storage") or "").lower()
        if not storage:
            # Allow body override for POST; for GET default to 'db' if available, else env
            try:
                storage = (request.get_json(silent=True) or {}).get("storage", "")
            except Exception:
                storage = ""
        storage = storage or "db"

        if request.method == "GET":
            if storage == "db":
                try:
                    gdb = get_generic_db_service()
                    # Ensure table exists
                    gdb.create_table(
                        table="service_configs",
                        schema={
                            "service_name": "TEXT PRIMARY KEY",
                            "config": "TEXT",
                            "updated_at": "TEXT"
                        },
                        primary_key=["service_name"],
                        if_not_exists=True,
                    )
                    res = gdb.query(
                        sql="SELECT config, updated_at FROM service_configs WHERE service_name = ? LIMIT 1",
                        params=[name],
                        limit=1,
                    )
                    rows = (res or {}).get("rows") or []
                    if rows:
                        row = rows[0]
                        cfg = json.loads(row.get("config") or "{}")
                        if (request.args.get("format") or "").lower() == "yaml":
                            return bp_services.response_class(
                                response=yaml.safe_dump(cfg or {}, sort_keys=False),
                                status=200,
                                mimetype="text/yaml",
                            )
                        return jsonify({"success": True, "config": cfg, "source": "db", "updated_at": row.get("updated_at")}), 200
                except Exception as e:
                    # fall through to instance/env
                    logger.warning(f"DB config load failed for {name}: {e}")

            fn = getattr(svc, "get_config", None)
            if callable(fn):
                try:
                    cfg = fn()
                    if (request.args.get("format") or "").lower() == "yaml":
                        return bp_services.response_class(
                            response=yaml.safe_dump(cfg or {}, sort_keys=False),
                            status=200,
                            mimetype="text/yaml",
                        )
                    return jsonify({"success": True, "config": cfg, "source": "instance"})
                except Exception as e:  # noqa: BLE001
                    return jsonify({"success": False, "error": str(e)}), 200
            # Fallback: map config_keys to environment
            keys = list(getattr(info, "config_keys", []) or [])
            cfg = {k: os.getenv(k) for k in keys}
            if (request.args.get("format") or "").lower() == "yaml":
                return bp_services.response_class(
                    response=yaml.safe_dump(cfg or {}, sort_keys=False),
                    status=200,
                    mimetype="text/yaml",
                )
            return jsonify({"success": True, "config": cfg, "source": "env"}), 200
        # POST update
        fn = getattr(svc, "update_config", None)
        data = request.get_json(force=True) or {}
        # Support YAML import via {"yaml": "..."}
        if isinstance(data, dict) and "yaml" in data and isinstance(data["yaml"], str):
            try:
                data = yaml.safe_load(data["yaml"]) or {}
            except Exception as e:
                return jsonify({"success": False, "error": f"invalid yaml: {e}"}), 200
        if storage == "db":
            try:
                gdb = get_generic_db_service()
                gdb.create_table(
                    table="service_configs",
                    schema={
                        "service_name": "TEXT PRIMARY KEY",
                        "config": "TEXT",
                        "updated_at": "TEXT"
                    },
                    primary_key=["service_name"],
                    if_not_exists=True,
                )
                row = {
                    "service_name": name,
                    "config": json.dumps(data or {}),
                    "updated_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
                }
                gdb.upsert_rows("service_configs", [row], key_columns=["service_name"])
                # Optional: start/stop service based on 'enabled' flag in DB config
                try:
                    if isinstance(data, dict) and "enabled" in data:
                        want_enabled = bool(data.get("enabled"))
                        inst = _resolve_service_instance(name)
                        if want_enabled:
                            if inst is None:
                                # Attempt to construct instance from registry metadata
                                from services.service_registry import get_service_info
                                info = get_service_info(name)
                                if info is not None:
                                    mod = importlib.import_module(info.module_path)
                                    cls = getattr(mod, info.class_name)
                                    inst = cls()  # type: ignore[call-arg]
                                    try:
                                        from server.service_hub import set_service
                                        set_service(name, inst)
                                    except Exception:
                                        pass
                            if inst is not None:
                                _ = _call_method(inst, "start")
                        else:
                            if inst is not None:
                                _ = _call_method(inst, "stop")
                except Exception as _e:
                    logger.warning(f"Service enable toggle failed for {name}: {_e}")
                return jsonify({"success": True, "saved": True, "target": "db"}), 200
            except Exception as e:
                return jsonify({"success": False, "error": str(e)}), 200

        if callable(fn):
            try:
                res = fn(data)
                return jsonify(res), 200
            except Exception as e:  # noqa: BLE001
                return jsonify({"success": False, "error": str(e)}), 200
        # Fallback: update environment for known keys
        keys = list(getattr(info, "config_keys", []) or [])
        if not keys:
            return jsonify({"success": False, "error": "update_config not supported"}), 200
        updated = {}
        for k in keys:
            if k in data:
                try:
                    os.environ[k] = str(data[k]) if data[k] is not None else ""
                    updated[k] = os.environ.get(k)
                except Exception as e:  # noqa: BLE001
                    return jsonify({"success": False, "error": f"failed to set {k}: {e}"}), 200
        return jsonify({"success": True, "updated": updated, "target": "env"}), 200
    except Exception as e:  # noqa: BLE001
        logger.error(f"config {name} failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_services.post("/price_alert_service/toggle")
def toggle_price_alert_service():
    """
    Toggles the price alert service on or off by updating its database-backed configuration.
    """
    try:
        gdb = get_generic_db_service()
        # Ensure the service_configs table exists
        gdb.create_table(
            table="service_configs",
            schema={
                "service_name": "TEXT PRIMARY KEY",
                "config": "TEXT",
                "updated_at": "TEXT"
            },
            primary_key=["service_name"],
            if_not_exists=True,
        )

        # Get current config
        res = gdb.query(
            sql="SELECT config FROM service_configs WHERE service_name = ? LIMIT 1",
            params=["price_alert_service"],
            limit=1,
        )
        rows = (res or {}).get("rows") or []
        current_config = {}
        if rows:
            current_config = json.loads(rows[0].get("config") or "{}")

        # Toggle the 'enabled' flag
        # Default to enabled if not present, so first toggle disables it
        new_enabled_state = not current_config.get("enabled", True)
        current_config["enabled"] = new_enabled_state

        # Update the config in the database
        row = {
            "service_name": "price_alert_service",
            "config": json.dumps(current_config),
            "updated_at": datetime.utcnow().isoformat(timespec="seconds") + "Z",
        }
        gdb.upsert_rows("service_configs", [row], key_columns=["service_name"])

        # The config endpoint logic will handle starting/stopping the service
        svc = _resolve_service_instance("price_alert_service")
        if svc:
            if new_enabled_state:
                _call_method(svc, "start")
            else:
                _call_method(svc, "stop")

        return jsonify({
            "success": True,
            "service": "price_alert_service",
            "enabled": new_enabled_state
        }), 200

    except Exception as e:
        logger.error(f"toggle price_alert_service failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_services.get("/categories")
def service_categories():
    """Get all service categories with counts."""
    try:
        registry = get_service_registry()
        all_services = registry.get_all_services()
        
        categories = {}
        for service_info in all_services.values():
            cat = service_info.category.value
            if cat not in categories:
                categories[cat] = {
                    "name": cat,
                    "count": 0,
                    "services": []
                }
            categories[cat]["count"] += 1
            categories[cat]["services"].append(service_info.name)
        
        return jsonify({"success": True, "categories": categories})
    except Exception as e:
        logger.error(f"/api/services/categories failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_services.post("/bulk-action")
def services_bulk_action():
    """Perform bulk actions on multiple services.
    
    Body: { 
        "action": "start|stop|restart|run_now", 
        "services": ["service1", "service2", ...],
        "category": "optional_category_filter"
    }
    """
    try:
        data = request.get_json(silent=True) or {}
        action = str(data.get("action", "")).strip().lower()
        service_names = data.get("services", [])
        category_filter = data.get("category", "").strip()
        
        if not action or action not in ["start", "stop", "restart", "run_now"]:
            return jsonify({"success": False, "error": "invalid action"}), 400
        
        if not service_names and not category_filter:
            return jsonify({"success": False, "error": "must specify services or category"}), 400
        
        # If category filter is specified, get all services in that category
        if category_filter and not service_names:
            registry = get_service_registry()
            from services.service_registry import ServiceCategory
            try:
                cat_enum = ServiceCategory(category_filter)
                category_services = registry.get_services_by_category(cat_enum)
                service_names = [s.name for s in category_services]
            except ValueError:
                return jsonify({"success": False, "error": f"invalid category: {category_filter}"}), 400
        
        results = {}
        for service_name in service_names:
            try:
                svc = _resolve_service_instance(service_name)
                if action == "run_now":
                    result = _try_run_now(svc)
                else:
                    result = _call_method(svc, action)
                results[service_name] = result
            except Exception as e:
                results[service_name] = {"success": False, "error": str(e)}
        
        success_count = sum(1 for r in results.values() if r.get("success"))
        return jsonify({
            "success": True,
            "action": action,
            "total": len(service_names),
            "successful": success_count,
            "failed": len(service_names) - success_count,
            "results": results
        })
        
    except Exception as e:
        logger.error(f"/api/services/bulk-action failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_services.get("/health-summary")
def services_health_summary():
    """Get aggregated health summary across all services."""
    try:
        registry = get_service_registry()
        all_services = registry.get_all_services()
        
        summary = {
            "total_services": len(all_services),
            "by_status": {"ok": 0, "degraded": 0, "error": 0, "unknown": 0},
            "by_category": {},
            "running_services": 0,
            "stopped_services": 0,
            "unhealthy_services": []
        }
        
        for service_name, service_info in all_services.items():
            # Get service instance and check health
            svc = _resolve_service_instance(service_name)
            health_status = "unknown"
            is_running = False
            
            if svc:
                try:
                    if hasattr(svc, "health_check"):
                        health = svc.health_check()
                        health_status = health.get("status", "unknown")
                    
                    if hasattr(svc, "is_running"):
                        is_running = bool(svc.is_running())
                    elif hasattr(svc, "running"):
                        is_running = bool(svc.running)
                except Exception:
                    health_status = "error"
            
            # Update counters
            summary["by_status"][health_status] = summary["by_status"].get(health_status, 0) + 1
            
            category = service_info.category.value
            if category not in summary["by_category"]:
                summary["by_category"][category] = {"total": 0, "running": 0, "healthy": 0}
            summary["by_category"][category]["total"] += 1
            
            if is_running:
                summary["running_services"] += 1
                summary["by_category"][category]["running"] += 1
            else:
                summary["stopped_services"] += 1
            
            if health_status == "ok":
                summary["by_category"][category]["healthy"] += 1
            elif health_status in ["degraded", "error"]:
                summary["unhealthy_services"].append({
                    "name": service_name,
                    "category": category,
                    "status": health_status,
                    "running": is_running
                })
        
        return jsonify({"success": True, "summary": summary})
        
    except Exception as e:
        logger.error(f"/api/services/health-summary failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_services.post("/initialize")
def services_initialize():
    """Initialize all registered services that don't have instances.
    
    Body: { 
        "services": ["service1", "service2", ...] (optional - defaults to all),
        "force": false (optional - reinitialize existing instances)
    }
    """
    try:
        data = request.get_json(silent=True) or {}
        service_names = data.get("services", [])
        force_reinit = data.get("force", False)
        
        registry = get_service_registry()
        all_services = registry.get_all_services()
        
        # If no specific services requested, initialize all
        if not service_names:
            service_names = list(all_services.keys())
        
        results = {}
        initialized_count = 0
        
        for service_name in service_names:
            if service_name not in all_services:
                results[service_name] = {"success": False, "error": "service not in registry"}
                continue
            
            info = all_services[service_name]
            existing_instance = getattr(info, "instance", None)
            
            # Skip if already has instance and not forcing
            if existing_instance and not force_reinit:
                results[service_name] = {"success": True, "status": "already_initialized"}
                continue
            
            try:
                mod = importlib.import_module(info.module_path)
                cls = getattr(mod, info.class_name)
                instance = cls()
                
                # Store instance in registry
                registry.set_service_instance(service_name, instance)
                
                # Also register in service hub if available
                try:
                    from server.service_hub import set_service
                    set_service(service_name, instance)
                except Exception:
                    pass
                
                results[service_name] = {"success": True, "status": "initialized"}
                initialized_count += 1
                logger.info(f"Initialized service: {service_name}")
                
            except Exception as e:
                results[service_name] = {"success": False, "error": str(e)}
                logger.error(f"Failed to initialize service {service_name}: {e}")
        
        return jsonify({
            "success": True,
            "total": len(service_names),
            "initialized": initialized_count,
            "results": results
        })
        
    except Exception as e:
        logger.error(f"/api/services/initialize failed: {e}")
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
        # Try to resolve service by name from registry
        svc = _resolve_service_instance(name)
        if svc is None:
            return jsonify({"success": False, "error": f"service '{name}' not available or not running"}), 404
        outcome = _try_run_now(svc)
        return jsonify({"success": outcome.get("success", False), "service": name, **outcome})
    except Exception as e:  # noqa: BLE001
        logger.error(f"/api/services/run-now failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500
