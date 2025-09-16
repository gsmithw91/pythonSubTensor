#!/usr/bin/env python3
"""
Enhanced Service Management Routes

Provides comprehensive service health detection, control, and configuration endpoints
for managing all Bittensor services with detailed diagnostics and automated recovery.
"""

import os
import json
import time
import threading
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from flask import Blueprint, jsonify, request
import importlib
import traceback

from config.logging_config import get_logger
from services.service_registry import (
    get_service_registry, 
    ServiceStatus, 
    ServiceCategory,
    ServiceInfo
)
from server.service_hub import (
    get_service, 
    set_service,
    get_discord_service,
    get_price_alert_service,
    get_all_subnet_alert_service,
    get_ohlc_service,
    get_rebalance_alert_service,
    get_rebalance_exec_service,
    get_anomaly_service,
    get_alerts_router_service,
    get_minute_spike_service,
)
from services.core.generic_db_service import get_generic_db_service

bp_service_mgmt = Blueprint("service_management", __name__, url_prefix="/api/services/manage")
logger = get_logger("service_management", extra={"service": "service_management"})

# Service health monitoring cache
_health_cache = {}
_health_cache_lock = threading.RLock()
_last_health_check = {}

class ServiceHealthChecker:
    """Advanced service health detection and diagnostics"""
    
    @staticmethod
    def check_service_health(service_name: str, service_info: ServiceInfo) -> Dict[str, Any]:
        """Comprehensive health check for a service"""
        health_data = {
            "name": service_name,
            "status": "unknown",
            "health_score": 0,
            "last_check": datetime.utcnow().isoformat(),
            "diagnostics": {},
            "metrics": {},
            "errors": [],
            "recommendations": []
        }
        
        try:
            # Get service instance
            instance = ServiceHealthChecker._get_service_instance(service_name, service_info)
            
            if instance is None:
                health_data.update({
                    "status": "stopped",
                    "health_score": 0,
                    "diagnostics": {"instance": "not_available"},
                    "recommendations": ["Start service instance"]
                })
                return health_data
            
            # Check if service is running
            is_running = ServiceHealthChecker._check_running_status(instance)
            
            # Get service metrics
            metrics = ServiceHealthChecker._get_service_metrics(instance)
            
            # Check service health method
            health_check = ServiceHealthChecker._run_health_check(instance)
            
            # Check dependencies
            dependency_status = ServiceHealthChecker._check_dependencies(service_info.dependencies)
            
            # Calculate health score
            health_score = ServiceHealthChecker._calculate_health_score(
                is_running, metrics, health_check, dependency_status
            )
            
            # Determine overall status
            status = ServiceHealthChecker._determine_status(
                is_running, health_score, dependency_status
            )
            
            # Generate recommendations
            recommendations = ServiceHealthChecker._generate_recommendations(
                service_name, is_running, health_score, dependency_status, metrics
            )
            
            health_data.update({
                "status": status,
                "health_score": health_score,
                "diagnostics": {
                    "running": is_running,
                    "health_check": health_check,
                    "dependencies": dependency_status,
                    "instance_type": type(instance).__name__
                },
                "metrics": metrics,
                "recommendations": recommendations
            })
            
        except Exception as e:
            health_data.update({
                "status": "error",
                "health_score": 0,
                "errors": [f"Health check failed: {str(e)}"],
                "diagnostics": {"error": str(e), "traceback": traceback.format_exc()},
                "recommendations": ["Investigate service errors", "Restart service"]
            })
        
        return health_data
    
    @staticmethod
    def _get_service_instance(service_name: str, service_info: ServiceInfo) -> Optional[Any]:
        """Get service instance using multiple methods"""
        # Try service hub first
        instance = get_service(service_name)
        if instance is not None:
            return instance
        
        # Try service registry instance
        if service_info.instance is not None:
            return service_info.instance
        
        # Try specific service getters
        service_getters = {
            "discord_bot_service_enhanced": get_discord_service,
            "price_alert_service": get_price_alert_service,
            "all_subnets_alert_service": get_all_subnet_alert_service,
            "ohlc_minute_service": get_ohlc_service,
            "rebalance_alert_service": get_rebalance_alert_service,
            "rebalance_execution_service": get_rebalance_exec_service,
            "anomaly_detector_service": get_anomaly_service,
            "alerts_router_service": get_alerts_router_service,
            "minute_spike_service": get_minute_spike_service,
        }
        
        getter = service_getters.get(service_name)
        if getter:
            try:
                return getter()
            except Exception:
                pass
        
        return None
    
    @staticmethod
    def _check_running_status(instance: Any) -> bool:
        """Check if service is running using multiple methods"""
        # Try is_running method
        if hasattr(instance, 'is_running') and callable(getattr(instance, 'is_running')):
            try:
                return bool(instance.is_running())
            except Exception:
                pass
        
        # Try running attribute
        if hasattr(instance, 'running'):
            try:
                return bool(instance.running)
            except Exception:
                pass
        
        # Try status method
        if hasattr(instance, 'status') and callable(getattr(instance, 'status')):
            try:
                status = instance.status()
                if isinstance(status, dict):
                    return bool(status.get('running', False))
            except Exception:
                pass
        
        # Default to False if we can't determine
        return False
    
    @staticmethod
    def _get_service_metrics(instance: Any) -> Dict[str, Any]:
        """Get service metrics if available"""
        metrics = {}
        
        # Try get_metrics method
        if hasattr(instance, 'get_metrics') and callable(getattr(instance, 'get_metrics')):
            try:
                metrics = instance.get_metrics() or {}
            except Exception as e:
                metrics["metrics_error"] = str(e)
        
        # Try status method for additional metrics
        if hasattr(instance, 'status') and callable(getattr(instance, 'status')):
            try:
                status = instance.status()
                if isinstance(status, dict):
                    metrics.update(status)
            except Exception:
                pass
        
        return metrics
    
    @staticmethod
    def _run_health_check(instance: Any) -> Dict[str, Any]:
        """Run service health check if available"""
        health_result = {"available": False}
        
        if hasattr(instance, 'health_check') and callable(getattr(instance, 'health_check')):
            try:
                result = instance.health_check()
                health_result = {"available": True, "result": result}
            except Exception as e:
                health_result = {"available": True, "error": str(e)}
        
        return health_result
    
    @staticmethod
    def _check_dependencies(dependencies: List[str]) -> Dict[str, Any]:
        """Check status of service dependencies"""
        dep_status = {
            "total": len(dependencies),
            "healthy": 0,
            "unhealthy": 0,
            "details": {}
        }
        
        for dep_name in dependencies:
            try:
                dep_instance = get_service(dep_name)
                if dep_instance is not None:
                    is_running = ServiceHealthChecker._check_running_status(dep_instance)
                    if is_running:
                        dep_status["healthy"] += 1
                        dep_status["details"][dep_name] = "healthy"
                    else:
                        dep_status["unhealthy"] += 1
                        dep_status["details"][dep_name] = "stopped"
                else:
                    dep_status["unhealthy"] += 1
                    dep_status["details"][dep_name] = "not_available"
            except Exception as e:
                dep_status["unhealthy"] += 1
                dep_status["details"][dep_name] = f"error: {str(e)}"
        
        return dep_status
    
    @staticmethod
    def _calculate_health_score(is_running: bool, metrics: Dict, health_check: Dict, 
                              dependency_status: Dict) -> int:
        """Calculate overall health score (0-100)"""
        score = 0
        
        # Base score for running
        if is_running:
            score += 40
        
        # Health check score
        if health_check.get("available") and not health_check.get("error"):
            score += 30
        elif health_check.get("available"):
            score += 15  # Available but has errors
        
        # Dependency score
        total_deps = dependency_status.get("total", 0)
        if total_deps > 0:
            healthy_deps = dependency_status.get("healthy", 0)
            dep_ratio = healthy_deps / total_deps
            score += int(20 * dep_ratio)
        else:
            score += 20  # No dependencies = full score
        
        # Metrics score (basic check for any metrics)
        if metrics and len(metrics) > 0:
            score += 10
        
        return min(score, 100)
    
    @staticmethod
    def _determine_status(is_running: bool, health_score: int, dependency_status: Dict) -> str:
        """Determine overall service status"""
        if not is_running:
            return "stopped"
        
        if health_score >= 80:
            return "healthy"
        elif health_score >= 60:
            return "degraded"
        elif health_score >= 40:
            return "unhealthy"
        else:
            return "critical"
    
    @staticmethod
    def _generate_recommendations(service_name: str, is_running: bool, health_score: int,
                                dependency_status: Dict, metrics: Dict) -> List[str]:
        """Generate actionable recommendations"""
        recommendations = []
        
        if not is_running:
            recommendations.append("Start the service")
        
        if health_score < 60:
            recommendations.append("Investigate service health issues")
        
        unhealthy_deps = dependency_status.get("unhealthy", 0)
        if unhealthy_deps > 0:
            recommendations.append(f"Fix {unhealthy_deps} unhealthy dependencies")
        
        if not metrics:
            recommendations.append("Enable service metrics collection")
        
        if health_score < 40:
            recommendations.append("Consider restarting the service")
            recommendations.append("Check service logs for errors")
        
        return recommendations

class ServiceController:
    """Service lifecycle management and control"""
    
    @staticmethod
    def start_service(service_name: str) -> Dict[str, Any]:
        """Start a service with comprehensive error handling"""
        try:
            registry = get_service_registry()
            service_info = registry.get_service(service_name)
            
            if not service_info:
                return {"success": False, "error": f"Service '{service_name}' not found in registry"}
            
            # Check if already running
            instance = ServiceHealthChecker._get_service_instance(service_name, service_info)
            if instance and ServiceHealthChecker._check_running_status(instance):
                return {"success": True, "message": "Service already running", "action": "none"}
            
            # Try to start existing instance
            if instance and hasattr(instance, 'start') and callable(getattr(instance, 'start')):
                try:
                    result = instance.start()
                    registry.update_service_status(service_name, ServiceStatus.RUNNING)
                    return {"success": True, "message": "Service started", "action": "started", "result": result}
                except Exception as e:
                    return {"success": False, "error": f"Failed to start existing instance: {str(e)}"}
            
            # Create new instance if needed
            try:
                module = importlib.import_module(service_info.module_path)
                service_class = getattr(module, service_info.class_name)
                new_instance = service_class()
                
                # Set in service hub
                set_service(service_name, new_instance)
                registry.set_service_instance(service_name, new_instance)
                
                # Start the service
                if hasattr(new_instance, 'start') and callable(getattr(new_instance, 'start')):
                    result = new_instance.start()
                    registry.update_service_status(service_name, ServiceStatus.RUNNING)
                    return {"success": True, "message": "Service created and started", "action": "created_and_started", "result": result}
                else:
                    registry.update_service_status(service_name, ServiceStatus.RUNNING)
                    return {"success": True, "message": "Service created (no start method)", "action": "created"}
                    
            except Exception as e:
                registry.update_service_status(service_name, ServiceStatus.ERROR, str(e))
                return {"success": False, "error": f"Failed to create service instance: {str(e)}"}
                
        except Exception as e:
            return {"success": False, "error": f"Unexpected error: {str(e)}"}
    
    @staticmethod
    def stop_service(service_name: str) -> Dict[str, Any]:
        """Stop a service safely"""
        try:
            registry = get_service_registry()
            service_info = registry.get_service(service_name)
            
            if not service_info:
                return {"success": False, "error": f"Service '{service_name}' not found in registry"}
            
            instance = ServiceHealthChecker._get_service_instance(service_name, service_info)
            if not instance:
                registry.update_service_status(service_name, ServiceStatus.STOPPED)
                return {"success": True, "message": "Service already stopped", "action": "none"}
            
            # Try to stop the service
            if hasattr(instance, 'stop') and callable(getattr(instance, 'stop')):
                try:
                    result = instance.stop()
                    registry.update_service_status(service_name, ServiceStatus.STOPPED)
                    return {"success": True, "message": "Service stopped", "action": "stopped", "result": result}
                except Exception as e:
                    registry.update_service_status(service_name, ServiceStatus.ERROR, str(e))
                    return {"success": False, "error": f"Failed to stop service: {str(e)}"}
            else:
                registry.update_service_status(service_name, ServiceStatus.STOPPED)
                return {"success": True, "message": "Service marked as stopped (no stop method)", "action": "marked_stopped"}
                
        except Exception as e:
            return {"success": False, "error": f"Unexpected error: {str(e)}"}
    
    @staticmethod
    def restart_service(service_name: str) -> Dict[str, Any]:
        """Restart a service"""
        try:
            # Stop first
            stop_result = ServiceController.stop_service(service_name)
            if not stop_result.get("success", False):
                return {"success": False, "error": f"Failed to stop service: {stop_result.get('error')}"}
            
            # Wait a moment
            time.sleep(1)
            
            # Start again
            start_result = ServiceController.start_service(service_name)
            if not start_result.get("success", False):
                return {"success": False, "error": f"Failed to start service: {start_result.get('error')}"}
            
            return {"success": True, "message": "Service restarted", "action": "restarted"}
            
        except Exception as e:
            return {"success": False, "error": f"Unexpected error during restart: {str(e)}"}

# API Routes

@bp_service_mgmt.route("/health/<service_name>", methods=["GET"])
def get_service_health(service_name: str):
    """Get detailed health information for a specific service"""
    try:
        registry = get_service_registry()
        service_info = registry.get_service(service_name)
        
        if not service_info:
            return jsonify({"success": False, "error": f"Service '{service_name}' not found"}), 404
        
        # Check cache first
        with _health_cache_lock:
            cache_key = service_name
            last_check = _last_health_check.get(cache_key, 0)
            cache_ttl = 30  # 30 seconds cache
            
            if time.time() - last_check < cache_ttl and cache_key in _health_cache:
                return jsonify({"success": True, "health": _health_cache[cache_key]})
        
        # Perform health check
        health_data = ServiceHealthChecker.check_service_health(service_name, service_info)
        
        # Update cache
        with _health_cache_lock:
            _health_cache[cache_key] = health_data
            _last_health_check[cache_key] = time.time()
        
        return jsonify({"success": True, "health": health_data})
        
    except Exception as e:
        logger.error(f"Health check failed for {service_name}: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@bp_service_mgmt.route("/health", methods=["GET"])
def get_all_services_health():
    """Get health information for all services"""
    try:
        registry = get_service_registry()
        all_services = registry.get_all_services()
        
        health_summary = {
            "total_services": len(all_services),
            "healthy": 0,
            "degraded": 0,
            "unhealthy": 0,
            "stopped": 0,
            "error": 0,
            "services": {}
        }
        
        for service_name, service_info in all_services.items():
            health_data = ServiceHealthChecker.check_service_health(service_name, service_info)
            health_summary["services"][service_name] = health_data
            
            # Count by status
            status = health_data["status"]
            if status in health_summary:
                health_summary[status] += 1
        
        return jsonify({"success": True, "health_summary": health_summary})
        
    except Exception as e:
        logger.error(f"All services health check failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@bp_service_mgmt.route("/control/<service_name>/<action>", methods=["POST"])
def control_service(service_name: str, action: str):
    """Control service lifecycle (start/stop/restart)"""
    try:
        if action not in ["start", "stop", "restart"]:
            return jsonify({"success": False, "error": f"Invalid action: {action}"}), 400
        
        if action == "start":
            result = ServiceController.start_service(service_name)
        elif action == "stop":
            result = ServiceController.stop_service(service_name)
        elif action == "restart":
            result = ServiceController.restart_service(service_name)
        
        status_code = 200 if result.get("success", False) else 400
        return jsonify(result), status_code
        
    except Exception as e:
        logger.error(f"Service control failed for {service_name}/{action}: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@bp_service_mgmt.route("/diagnostics/<service_name>", methods=["GET"])
def get_service_diagnostics(service_name: str):
    """Get comprehensive diagnostics for a service"""
    try:
        registry = get_service_registry()
        service_info = registry.get_service(service_name)
        
        if not service_info:
            return jsonify({"success": False, "error": f"Service '{service_name}' not found"}), 404
        
        # Get health data
        health_data = ServiceHealthChecker.check_service_health(service_name, service_info)
        
        # Additional diagnostics
        diagnostics = {
            "service_info": {
                "name": service_info.name,
                "category": service_info.category.value,
                "module_path": service_info.module_path,
                "class_name": service_info.class_name,
                "description": service_info.description,
                "dependencies": service_info.dependencies,
                "config_keys": service_info.config_keys,
                "api_endpoints": service_info.api_endpoints
            },
            "health": health_data,
            "environment": {
                key: os.getenv(key, "NOT_SET") 
                for key in service_info.config_keys
            },
            "timestamp": datetime.utcnow().isoformat()
        }
        
        return jsonify({"success": True, "diagnostics": diagnostics})
        
    except Exception as e:
        logger.error(f"Diagnostics failed for {service_name}: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@bp_service_mgmt.route("/batch-control", methods=["POST"])
def batch_control_services():
    """Control multiple services at once"""
    try:
        data = request.get_json() or {}
        services = data.get("services", [])
        action = data.get("action", "")
        
        if not services or not action:
            return jsonify({"success": False, "error": "Missing services or action"}), 400
        
        if action not in ["start", "stop", "restart"]:
            return jsonify({"success": False, "error": f"Invalid action: {action}"}), 400
        
        results = {}
        for service_name in services:
            try:
                if action == "start":
                    result = ServiceController.start_service(service_name)
                elif action == "stop":
                    result = ServiceController.stop_service(service_name)
                elif action == "restart":
                    result = ServiceController.restart_service(service_name)
                
                results[service_name] = result
            except Exception as e:
                results[service_name] = {"success": False, "error": str(e)}
        
        # Summary
        successful = sum(1 for r in results.values() if r.get("success", False))
        total = len(results)
        
        return jsonify({
            "success": True,
            "summary": {
                "total": total,
                "successful": successful,
                "failed": total - successful
            },
            "results": results
        })
        
    except Exception as e:
        logger.error(f"Batch control failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@bp_service_mgmt.route("/auto-heal", methods=["POST"])
def auto_heal_services():
    """Automatically attempt to heal unhealthy services"""
    try:
        data = request.get_json() or {}
        target_services = data.get("services", [])  # Empty list means all services
        
        registry = get_service_registry()
        all_services = registry.get_all_services()
        
        if target_services:
            services_to_heal = {k: v for k, v in all_services.items() if k in target_services}
        else:
            services_to_heal = all_services
        
        healing_results = {}
        
        for service_name, service_info in services_to_heal.items():
            try:
                # Check health
                health_data = ServiceHealthChecker.check_service_health(service_name, service_info)
                
                healing_action = "none"
                healing_result = {"success": True, "message": "Service is healthy"}
                
                # Determine healing action based on health
                if health_data["status"] == "stopped":
                    healing_result = ServiceController.start_service(service_name)
                    healing_action = "start"
                elif health_data["status"] in ["critical", "unhealthy"]:
                    healing_result = ServiceController.restart_service(service_name)
                    healing_action = "restart"
                elif health_data["health_score"] < 70:
                    # Try restart for degraded services
                    healing_result = ServiceController.restart_service(service_name)
                    healing_action = "restart"
                
                healing_results[service_name] = {
                    "action": healing_action,
                    "result": healing_result,
                    "health_before": health_data
                }
                
            except Exception as e:
                healing_results[service_name] = {
                    "action": "error",
                    "result": {"success": False, "error": str(e)},
                    "health_before": None
                }
        
        # Summary
        actions_taken = sum(1 for r in healing_results.values() if r["action"] != "none")
        successful_actions = sum(1 for r in healing_results.values() 
                               if r["action"] != "none" and r["result"].get("success", False))
        
        return jsonify({
            "success": True,
            "summary": {
                "services_checked": len(healing_results),
                "actions_taken": actions_taken,
                "successful_actions": successful_actions
            },
            "results": healing_results
        })
        
    except Exception as e:
        logger.error(f"Auto-heal failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500
