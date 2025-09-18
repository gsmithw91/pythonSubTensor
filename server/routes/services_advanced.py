#!/usr/bin/env python3
"""
Advanced Service Management Routes

Provides additional service management capabilities including:
- Service templates and presets
- Dependency visualization
- Performance analytics
- Log streaming
- Service scheduling and automation
"""

import os
import json
import time
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from flask import Blueprint, jsonify, request, Response
import threading
from collections import defaultdict, deque

from config.logging_config import get_logger
from services.service_registry import get_service_registry, ServiceCategory
from services.core.generic_db_service import get_generic_db_service
from server.service_hub import get_service

bp_services_advanced = Blueprint("services_advanced", __name__, url_prefix="/api/services/advanced")
logger = get_logger("services_advanced", extra={"service": "services_advanced"})

# Performance monitoring
_performance_data = defaultdict(lambda: deque(maxlen=100))
_performance_lock = threading.RLock()

class ServiceTemplateManager:
    """Manage service configuration templates and presets"""
    
    @staticmethod
    def get_templates() -> Dict[str, Any]:
        """Get all available service templates"""
        templates = {
            "development": {
                "name": "Development Environment",
                "description": "Optimized for development with frequent updates",
                "services": {
                    "price_alert_service": {
                        "enabled": True,
                        "PRICE_ALERT_INTERVAL_SECONDS": 300,
                        "PRICE_ALERT_MIN_CHANGE_PCT": 1.0
                    },
                    "discord_bot_service": {
                        "enabled": True,
                        "DISCORD_RATE_LIMIT": 10
                    },
                    "rebalance_execution_service": {
                        "enabled": False,  # Disabled in dev
                        "REBALANCE_DRY_RUN": "1"
                    }
                }
            },
            "production": {
                "name": "Production Environment",
                "description": "Optimized for production with stability focus",
                "services": {
                    "price_alert_service": {
                        "enabled": True,
                        "PRICE_ALERT_INTERVAL_SECONDS": 900,
                        "PRICE_ALERT_MIN_CHANGE_PCT": 3.0
                    },
                    "all_subnets_alert_service": {
                        "enabled": True,
                        "ALL_SUBNETS_ALERT_INTERVAL_SECONDS": 1800
                    },
                    "rebalance_execution_service": {
                        "enabled": True,
                        "REBALANCE_DRY_RUN": "0"
                    },
                    "anomaly_detector_service": {
                        "enabled": True,
                        "ANOMALY_INTERVAL_SECONDS": 600
                    }
                }
            },
            "monitoring_only": {
                "name": "Monitoring Only",
                "description": "Only monitoring services, no execution",
                "services": {
                    "price_alert_service": {"enabled": True},
                    "all_subnets_alert_service": {"enabled": True},
                    "anomaly_detector_service": {"enabled": True},
                    "minute_spike_service": {"enabled": True},
                    "rebalance_execution_service": {"enabled": False},
                    "alerts_router_service": {"enabled": True}
                }
            },
            "high_frequency": {
                "name": "High Frequency Trading",
                "description": "Optimized for high-frequency operations",
                "services": {
                    "price_alert_service": {
                        "enabled": True,
                        "PRICE_ALERT_INTERVAL_SECONDS": 60,
                        "PRICE_ALERT_MIN_CHANGE_PCT": 0.5
                    },
                    "minute_spike_service": {
                        "enabled": True,
                        "MINUTE_SPIKE_INTERVAL_SECONDS": 30
                    },
                    "ohlc_minute_service": {
                        "enabled": True,
                        "OHLC_MINUTE_INTERVAL_SECONDS": 60
                    }
                }
            }
        }
        return templates
    
    @staticmethod
    def apply_template(template_name: str) -> Dict[str, Any]:
        """Apply a service template"""
        templates = ServiceTemplateManager.get_templates()
        if template_name not in templates:
            raise ValueError(f"Template '{template_name}' not found")
        
        template = templates[template_name]
        results = {}
        
        for service_name, config in template["services"].items():
            try:
                # Update service configuration
                from server.routes.service_config import ServiceConfigManager
                ServiceConfigManager.update_service_config(
                    service_name, config, "database", f"template:{template_name}"
                )
                results[service_name] = {"success": True, "applied": True}
            except Exception as e:
                results[service_name] = {"success": False, "error": str(e)}
        
        return {
            "template": template_name,
            "applied_at": datetime.utcnow().isoformat(),
            "results": results
        }

class ServiceDependencyAnalyzer:
    """Analyze and visualize service dependencies"""
    
    @staticmethod
    def get_dependency_graph() -> Dict[str, Any]:
        """Get complete service dependency graph"""
        registry = get_service_registry()
        all_services = registry.get_all_services()
        
        nodes = []
        edges = []
        
        for service_name, service_info in all_services.items():
            # Add node
            nodes.append({
                "id": service_name,
                "label": service_name,
                "category": service_info.category.value,
                "description": service_info.description,
                "status": ServiceDependencyAnalyzer._get_service_status(service_name)
            })
            
            # Add edges for dependencies
            for dep in service_info.dependencies:
                edges.append({
                    "from": service_name,
                    "to": dep,
                    "type": "depends_on"
                })
        
        return {
            "nodes": nodes,
            "edges": edges,
            "categories": list(set(node["category"] for node in nodes)),
            "stats": {
                "total_services": len(nodes),
                "total_dependencies": len(edges),
                "isolated_services": len([n for n in nodes if not any(e["from"] == n["id"] or e["to"] == n["id"] for e in edges)])
            }
        }
    
    @staticmethod
    def _get_service_status(service_name: str) -> str:
        """Get current service status"""
        try:
            instance = get_service(service_name)
            if not instance:
                return "stopped"
            
            if hasattr(instance, 'is_running') and callable(getattr(instance, 'is_running')):
                return "running" if instance.is_running() else "stopped"
            elif hasattr(instance, 'running'):
                return "running" if instance.running else "stopped"
            else:
                return "unknown"
        except Exception:
            return "error"
    
    @staticmethod
    def get_dependency_impact(service_name: str) -> Dict[str, Any]:
        """Analyze impact of stopping/starting a service"""
        registry = get_service_registry()
        all_services = registry.get_all_services()
        
        if service_name not in all_services:
            raise ValueError(f"Service '{service_name}' not found")
        
        # Find services that depend on this service
        dependents = []
        for name, info in all_services.items():
            if service_name in info.dependencies:
                dependents.append({
                    "name": name,
                    "category": info.category.value,
                    "status": ServiceDependencyAnalyzer._get_service_status(name)
                })
        
        # Find services this service depends on
        service_info = all_services[service_name]
        dependencies = []
        for dep_name in service_info.dependencies:
            if dep_name in all_services:
                dep_info = all_services[dep_name]
                dependencies.append({
                    "name": dep_name,
                    "category": dep_info.category.value,
                    "status": ServiceDependencyAnalyzer._get_service_status(dep_name)
                })
        
        return {
            "service": service_name,
            "dependents": dependents,
            "dependencies": dependencies,
            "impact_score": len(dependents) * 10 + len(dependencies) * 5,
            "recommendations": ServiceDependencyAnalyzer._generate_impact_recommendations(
                service_name, dependents, dependencies
            )
        }
    
    @staticmethod
    def _generate_impact_recommendations(service_name: str, dependents: List[Dict], 
                                       dependencies: List[Dict]) -> List[str]:
        """Generate recommendations based on dependency impact"""
        recommendations = []
        
        if len(dependents) > 0:
            recommendations.append(f"Stopping {service_name} will affect {len(dependents)} dependent services")
            
        unhealthy_deps = [d for d in dependencies if d["status"] in ["stopped", "error"]]
        if unhealthy_deps:
            recommendations.append(f"Fix {len(unhealthy_deps)} unhealthy dependencies before starting")
        
        if len(dependents) > 3:
            recommendations.append("Consider gradual shutdown to minimize impact")
        
        return recommendations

class ServicePerformanceAnalyzer:
    """Analyze service performance and generate insights"""
    
    @staticmethod
    def record_performance_metric(service_name: str, metric_name: str, value: float):
        """Record a performance metric"""
        with _performance_lock:
            timestamp = time.time()
            _performance_data[f"{service_name}:{metric_name}"].append({
                "timestamp": timestamp,
                "value": value
            })
    
    @staticmethod
    def get_performance_analytics(service_name: str = None, 
                                hours: int = 24) -> Dict[str, Any]:
        """Get performance analytics for services"""
        with _performance_lock:
            cutoff_time = time.time() - (hours * 3600)
            analytics = {}
            
            for key, data_points in _performance_data.items():
                if service_name and not key.startswith(f"{service_name}:"):
                    continue
                
                # Filter by time
                recent_points = [p for p in data_points if p["timestamp"] > cutoff_time]
                if not recent_points:
                    continue
                
                service, metric = key.split(":", 1)
                if service not in analytics:
                    analytics[service] = {}
                
                values = [p["value"] for p in recent_points]
                analytics[service][metric] = {
                    "count": len(values),
                    "min": min(values),
                    "max": max(values),
                    "avg": sum(values) / len(values),
                    "latest": values[-1] if values else None,
                    "trend": ServicePerformanceAnalyzer._calculate_trend(recent_points)
                }
            
            return {
                "analytics": analytics,
                "time_range_hours": hours,
                "generated_at": datetime.utcnow().isoformat()
            }
    
    @staticmethod
    def _calculate_trend(data_points: List[Dict]) -> str:
        """Calculate trend direction"""
        if len(data_points) < 2:
            return "stable"
        
        # Simple trend calculation
        first_half = data_points[:len(data_points)//2]
        second_half = data_points[len(data_points)//2:]
        
        first_avg = sum(p["value"] for p in first_half) / len(first_half)
        second_avg = sum(p["value"] for p in second_half) / len(second_half)
        
        diff_pct = ((second_avg - first_avg) / first_avg) * 100 if first_avg != 0 else 0
        
        if diff_pct > 10:
            return "increasing"
        elif diff_pct < -10:
            return "decreasing"
        else:
            return "stable"

# API Routes

@bp_services_advanced.route("/templates", methods=["GET"])
def get_service_templates():
    """Get all available service templates"""
    try:
        templates = ServiceTemplateManager.get_templates()
        return jsonify({"success": True, "templates": templates})
    except Exception as e:
        logger.error(f"Failed to get templates: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@bp_services_advanced.route("/templates/<template_name>/apply", methods=["POST"])
def apply_service_template(template_name: str):
    """Apply a service template"""
    try:
        result = ServiceTemplateManager.apply_template(template_name)
        return jsonify({"success": True, **result})
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except Exception as e:
        logger.error(f"Failed to apply template {template_name}: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@bp_services_advanced.route("/dependencies/graph", methods=["GET"])
def get_dependency_graph():
    """Get service dependency graph"""
    try:
        graph = ServiceDependencyAnalyzer.get_dependency_graph()
        return jsonify({"success": True, **graph})
    except Exception as e:
        logger.error(f"Failed to get dependency graph: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@bp_services_advanced.route("/dependencies/<service_name>/impact", methods=["GET"])
def get_dependency_impact(service_name: str):
    """Get dependency impact analysis for a service"""
    try:
        impact = ServiceDependencyAnalyzer.get_dependency_impact(service_name)
        return jsonify({"success": True, **impact})
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 404
    except Exception as e:
        logger.error(f"Failed to get dependency impact for {service_name}: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@bp_services_advanced.route("/performance", methods=["GET"])
def get_performance_analytics():
    """Get service performance analytics"""
    try:
        service_name = request.args.get("service")
        hours = int(request.args.get("hours", 24))
        
        analytics = ServicePerformanceAnalyzer.get_performance_analytics(service_name, hours)
        return jsonify({"success": True, **analytics})
    except Exception as e:
        logger.error(f"Failed to get performance analytics: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@bp_services_advanced.route("/performance/<service_name>/record", methods=["POST"])
def record_performance_metric(service_name: str):
    """Record a performance metric"""
    try:
        data = request.get_json() or {}
        metric_name = data.get("metric")
        value = float(data.get("value", 0))
        
        if not metric_name:
            return jsonify({"success": False, "error": "Missing metric name"}), 400
        
        ServicePerformanceAnalyzer.record_performance_metric(service_name, metric_name, value)
        return jsonify({"success": True, "recorded": True})
    except Exception as e:
        logger.error(f"Failed to record performance metric: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@bp_services_advanced.route("/logs/<service_name>/stream", methods=["GET"])
def stream_service_logs(service_name: str):
    """Stream service logs (Server-Sent Events)"""
    def generate_log_stream():
        try:
            # This is a simplified implementation
            # In a real system, you'd tail actual log files
            yield f"data: {json.dumps({'type': 'info', 'message': f'Starting log stream for {service_name}', 'timestamp': datetime.utcnow().isoformat()})}\n\n"
            
            # Simulate log entries
            import time
            for i in range(10):
                time.sleep(1)
                log_entry = {
                    "type": "info",
                    "message": f"Service {service_name} heartbeat {i+1}",
                    "timestamp": datetime.utcnow().isoformat(),
                    "service": service_name
                }
                yield f"data: {json.dumps(log_entry)}\n\n"
                
        except Exception as e:
            error_entry = {
                "type": "error",
                "message": f"Log stream error: {str(e)}",
                "timestamp": datetime.utcnow().isoformat()
            }
            yield f"data: {json.dumps(error_entry)}\n\n"
    
    return Response(
        generate_log_stream(),
        mimetype='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'Connection': 'keep-alive',
            'Access-Control-Allow-Origin': '*'
        }
    )

@bp_services_advanced.route("/presets", methods=["GET"])
def get_service_presets():
    """Get saved service configuration presets"""
    try:
        gdb = get_generic_db_service()
        
        # Create presets table if it doesn't exist
        gdb.create_table(
            table="service_presets",
            schema={
                "id": "INTEGER PRIMARY KEY AUTOINCREMENT",
                "name": "TEXT UNIQUE",
                "description": "TEXT",
                "config": "TEXT",
                "created_at": "TEXT",
                "created_by": "TEXT"
            },
            if_not_exists=True,
        )
        
        result = gdb.query(
            sql="SELECT name, description, config, created_at, created_by FROM service_presets ORDER BY created_at DESC",
        )
        
        presets = []
        for row in (result or {}).get("rows", []):
            presets.append({
                "name": row.get("name"),
                "description": row.get("description"),
                "config": json.loads(row.get("config", "{}")),
                "created_at": row.get("created_at"),
                "created_by": row.get("created_by")
            })
        
        return jsonify({"success": True, "presets": presets})
    except Exception as e:
        logger.error(f"Failed to get presets: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@bp_services_advanced.route("/presets", methods=["POST"])
def save_service_preset():
    """Save a service configuration preset"""
    try:
        data = request.get_json() or {}
        name = data.get("name", "").strip()
        description = data.get("description", "").strip()
        config = data.get("config", {})
        created_by = data.get("created_by", "api")
        
        if not name:
            return jsonify({"success": False, "error": "Preset name is required"}), 400
        
        gdb = get_generic_db_service()
        
        # Create presets table if it doesn't exist
        gdb.create_table(
            table="service_presets",
            schema={
                "id": "INTEGER PRIMARY KEY AUTOINCREMENT",
                "name": "TEXT UNIQUE",
                "description": "TEXT",
                "config": "TEXT",
                "created_at": "TEXT",
                "created_by": "TEXT"
            },
            if_not_exists=True,
        )
        
        # Save preset
        row = {
            "name": name,
            "description": description,
            "config": json.dumps(config),
            "created_at": datetime.utcnow().isoformat(),
            "created_by": created_by
        }
        
        gdb.upsert_rows("service_presets", [row], key_columns=["name"])
        
        return jsonify({"success": True, "preset": name, "saved_at": row["created_at"]})
    except Exception as e:
        logger.error(f"Failed to save preset: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@bp_services_advanced.route("/automation/schedule", methods=["GET", "POST"])
def manage_service_schedule():
    """Manage service scheduling and automation"""
    if request.method == "GET":
        try:
            # Get scheduled tasks
            gdb = get_generic_db_service()
            
            # Create schedule table if it doesn't exist
            gdb.create_table(
                table="service_schedules",
                schema={
                    "id": "INTEGER PRIMARY KEY AUTOINCREMENT",
                    "service_name": "TEXT",
                    "action": "TEXT",
                    "schedule_type": "TEXT",
                    "schedule_config": "TEXT",
                    "enabled": "INTEGER DEFAULT 1",
                    "created_at": "TEXT",
                    "last_run": "TEXT",
                    "next_run": "TEXT"
                },
                if_not_exists=True,
            )
            
            result = gdb.query("SELECT * FROM service_schedules ORDER BY created_at DESC")
            
            schedules = []
            for row in (result or {}).get("rows", []):
                schedules.append({
                    "id": row.get("id"),
                    "service_name": row.get("service_name"),
                    "action": row.get("action"),
                    "schedule_type": row.get("schedule_type"),
                    "schedule_config": json.loads(row.get("schedule_config", "{}")),
                    "enabled": bool(row.get("enabled", 1)),
                    "created_at": row.get("created_at"),
                    "last_run": row.get("last_run"),
                    "next_run": row.get("next_run")
                })
            
            return jsonify({"success": True, "schedules": schedules})
        except Exception as e:
            logger.error(f"Failed to get schedules: {e}")
            return jsonify({"success": False, "error": str(e)}), 500
    
    else:  # POST
        try:
            data = request.get_json() or {}
            service_name = data.get("service_name", "").strip()
            action = data.get("action", "").strip()
            schedule_type = data.get("schedule_type", "").strip()
            schedule_config = data.get("schedule_config", {})
            
            if not all([service_name, action, schedule_type]):
                return jsonify({"success": False, "error": "Missing required fields"}), 400
            
            gdb = get_generic_db_service()
            
            # Save schedule
            row = {
                "service_name": service_name,
                "action": action,
                "schedule_type": schedule_type,
                "schedule_config": json.dumps(schedule_config),
                "enabled": 1,
                "created_at": datetime.utcnow().isoformat(),
                "last_run": None,
                "next_run": None  # Would be calculated based on schedule_type
            }
            
            result = gdb.insert_rows("service_schedules", [row])
            
            return jsonify({"success": True, "schedule_id": result.get("inserted_ids", [None])[0]})
        except Exception as e:
            logger.error(f"Failed to create schedule: {e}")
            return jsonify({"success": False, "error": str(e)}), 500
