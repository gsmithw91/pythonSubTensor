#!/usr/bin/env python3
"""
Enhanced Service Lifecycle Management Routes

Provides comprehensive service control endpoints for starting, stopping, restarting,
and managing all Bittensor services. Designed for integration with Discord, React,
and other frontends.
"""

from __future__ import annotations
import asyncio
import inspect
import json
import os
import threading
import time
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Callable
from flask import Blueprint, jsonify, request

from config.logging_config import get_logger
from services.service_registry import (
    get_service_registry,
    ServiceStatus,
    ServiceCategory,
    ServiceInfo
)
from server.service_hub import get_service, set_service

bp_lifecycle = Blueprint("service_lifecycle", __name__, url_prefix="/api/services/lifecycle")
logger = get_logger("service_lifecycle", extra={"service": "service_lifecycle"})

class ServiceLifecycleManager:
    """Manages service lifecycle operations with safety checks and monitoring"""
    
    def __init__(self):
        self.registry = get_service_registry()
        self._operation_lock = threading.RLock()
        self._operation_history: List[Dict[str, Any]] = []
        self._max_history = 100
    
    def _log_operation(self, service_name: str, operation: str, result: Dict[str, Any]):
        """Log service operation for audit trail"""
        entry = {
            "timestamp": datetime.utcnow().isoformat(),
            "service": service_name,
            "operation": operation,
            "result": result,
            "user": request.headers.get("X-User-Id", "unknown")
        }
        
        with self._operation_lock:
            self._operation_history.append(entry)
            if len(self._operation_history) > self._max_history:
                self._operation_history = self._operation_history[-self._max_history:]
    
    async def start_service_async(self, service_name: str, config: Optional[Dict] = None) -> Dict[str, Any]:
        """Start a service asynchronously with configuration"""
        try:
            service_info = self.registry.get_service(service_name)
            if not service_info:
                return {"success": False, "error": f"Service {service_name} not found"}
            
            # Check if already running
            instance = get_service(service_name)
            if instance and hasattr(instance, 'is_running') and instance.is_running():
                return {"success": True, "message": "Service already running", "status": "running"}
            
            # Apply configuration if provided
            if config:
                await self._apply_service_config(service_name, config)
            
            # Create or get instance
            if not instance:
                instance = await self._create_service_instance(service_info)
                if not instance:
                    return {"success": False, "error": "Failed to create service instance"}
                set_service(service_name, instance)
            
            # Start the service
            if hasattr(instance, 'start'):
                if inspect.iscoroutinefunction(instance.start):
                    result = await instance.start()
                else:
                    result = instance.start()
                
                self.registry.update_service_status(service_name, ServiceStatus.RUNNING)
                return {
                    "success": True,
                    "message": f"Service {service_name} started",
                    "status": "running",
                    "result": result
                }
            
            return {"success": False, "error": "Service has no start method"}
            
        except Exception as e:
            logger.error(f"Failed to start service {service_name}: {e}")
            self.registry.update_service_status(service_name, ServiceStatus.ERROR, str(e))
            return {"success": False, "error": str(e)}
    
    async def stop_service_async(self, service_name: str, force: bool = False) -> Dict[str, Any]:
        """Stop a service asynchronously with optional force flag"""
        try:
            instance = get_service(service_name)
            if not instance:
                self.registry.update_service_status(service_name, ServiceStatus.STOPPED)
                return {"success": True, "message": "Service not running", "status": "stopped"}
            
            # Graceful shutdown attempt
            if hasattr(instance, 'stop'):
                self.registry.update_service_status(service_name, ServiceStatus.STOPPING)
                
                if inspect.iscoroutinefunction(instance.stop):
                    result = await instance.stop()
                else:
                    result = instance.stop()
                
                self.registry.update_service_status(service_name, ServiceStatus.STOPPED)
                return {
                    "success": True,
                    "message": f"Service {service_name} stopped",
                    "status": "stopped",
                    "result": result
                }
            
            # Force stop if requested
            if force:
                set_service(service_name, None)
                self.registry.update_service_status(service_name, ServiceStatus.STOPPED)
                return {
                    "success": True,
                    "message": f"Service {service_name} force stopped",
                    "status": "stopped"
                }
            
            return {"success": False, "error": "Service has no stop method"}
            
        except Exception as e:
            logger.error(f"Failed to stop service {service_name}: {e}")
            return {"success": False, "error": str(e)}
    
    async def restart_service_async(self, service_name: str, config: Optional[Dict] = None) -> Dict[str, Any]:
        """Restart a service with optional new configuration"""
        stop_result = await self.stop_service_async(service_name)
        if not stop_result.get("success"):
            return {"success": False, "error": f"Failed to stop: {stop_result.get('error')}"}
        
        # Wait briefly for cleanup
        await asyncio.sleep(1)
        
        start_result = await self.start_service_async(service_name, config)
        return start_result
    
    async def _create_service_instance(self, service_info: ServiceInfo) -> Optional[Any]:
        """Create a new service instance"""
        try:
            import importlib
            module = importlib.import_module(service_info.module_path)
            service_class = getattr(module, service_info.class_name)
            
            # Check for async initialization
            if hasattr(service_class, '__ainit__'):
                instance = service_class()
                await instance.__ainit__()
            else:
                instance = service_class()
            
            return instance
            
        except Exception as e:
            logger.error(f"Failed to create instance of {service_info.name}: {e}")
            return None
    
    async def _apply_service_config(self, service_name: str, config: Dict[str, Any]):
        """Apply configuration to a service"""
        try:
            # Set environment variables if specified
            for key, value in config.get("env", {}).items():
                os.environ[key] = str(value)
            
            # Store config in registry for service to access
            service_info = self.registry.get_service(service_name)
            if service_info:
                service_info.config = config
            
        except Exception as e:
            logger.error(f"Failed to apply config for {service_name}: {e}")
    
    def get_operation_history(self, service_name: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get operation history, optionally filtered by service"""
        with self._operation_lock:
            if service_name:
                return [op for op in self._operation_history if op["service"] == service_name]
            return self._operation_history.copy()

# Create singleton manager
lifecycle_manager = ServiceLifecycleManager()

# API Routes

@bp_lifecycle.route("/start/<service_name>", methods=["POST"])
def start_service(service_name: str):
    """Start a service with optional configuration
    
    Request body (optional):
    {
        "config": {
            "env": {"KEY": "value"},
            "params": {...}
        }
    }
    """
    try:
        data = request.get_json() or {}
        config = data.get("config")
        
        # Run async operation
        loop = asyncio.new_event_loop()
        result = loop.run_until_complete(
            lifecycle_manager.start_service_async(service_name, config)
        )
        loop.close()
        
        # Log operation
        lifecycle_manager._log_operation(service_name, "start", result)
        
        status_code = 200 if result.get("success") else 400
        return jsonify(result), status_code
        
    except Exception as e:
        logger.error(f"Start service failed for {service_name}: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@bp_lifecycle.route("/stop/<service_name>", methods=["POST"])
def stop_service(service_name: str):
    """Stop a service
    
    Request body (optional):
    {
        "force": false
    }
    """
    try:
        data = request.get_json() or {}
        force = data.get("force", False)
        
        # Run async operation
        loop = asyncio.new_event_loop()
        result = loop.run_until_complete(
            lifecycle_manager.stop_service_async(service_name, force)
        )
        loop.close()
        
        # Log operation
        lifecycle_manager._log_operation(service_name, "stop", result)
        
        status_code = 200 if result.get("success") else 400
        return jsonify(result), status_code
        
    except Exception as e:
        logger.error(f"Stop service failed for {service_name}: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@bp_lifecycle.route("/restart/<service_name>", methods=["POST"])
def restart_service(service_name: str):
    """Restart a service with optional new configuration"""
    try:
        data = request.get_json() or {}
        config = data.get("config")
        
        # Run async operation
        loop = asyncio.new_event_loop()
        result = loop.run_until_complete(
            lifecycle_manager.restart_service_async(service_name, config)
        )
        loop.close()
        
        # Log operation
        lifecycle_manager._log_operation(service_name, "restart", result)
        
        status_code = 200 if result.get("success") else 400
        return jsonify(result), status_code
        
    except Exception as e:
        logger.error(f"Restart service failed for {service_name}: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@bp_lifecycle.route("/batch", methods=["POST"])
def batch_service_operation():
    """Perform batch operations on multiple services
    
    Request body:
    {
        "operation": "start|stop|restart",
        "services": ["service1", "service2"],
        "config": {...},  # Optional, for start/restart
        "parallel": false  # Execute in parallel if true
    }
    """
    try:
        data = request.get_json() or {}
        operation = data.get("operation")
        services = data.get("services", [])
        config = data.get("config")
        parallel = data.get("parallel", False)
        
        if operation not in ["start", "stop", "restart"]:
            return jsonify({"success": False, "error": "Invalid operation"}), 400
        
        if not services:
            return jsonify({"success": False, "error": "No services specified"}), 400
        
        results = {}
        
        async def execute_operations():
            if parallel:
                # Execute in parallel
                tasks = []
                for service_name in services:
                    if operation == "start":
                        task = lifecycle_manager.start_service_async(service_name, config)
                    elif operation == "stop":
                        task = lifecycle_manager.stop_service_async(service_name)
                    else:  # restart
                        task = lifecycle_manager.restart_service_async(service_name, config)
                    tasks.append((service_name, task))
                
                for service_name, task in tasks:
                    results[service_name] = await task
            else:
                # Execute sequentially
                for service_name in services:
                    if operation == "start":
                        results[service_name] = await lifecycle_manager.start_service_async(service_name, config)
                    elif operation == "stop":
                        results[service_name] = await lifecycle_manager.stop_service_async(service_name)
                    else:  # restart
                        results[service_name] = await lifecycle_manager.restart_service_async(service_name, config)
        
        # Run async operations
        loop = asyncio.new_event_loop()
        loop.run_until_complete(execute_operations())
        loop.close()
        
        # Log batch operation
        for service_name, result in results.items():
            lifecycle_manager._log_operation(service_name, f"batch_{operation}", result)
        
        # Summary
        successful = sum(1 for r in results.values() if r.get("success"))
        total = len(results)
        
        return jsonify({
            "success": True,
            "operation": operation,
            "summary": {
                "total": total,
                "successful": successful,
                "failed": total - successful
            },
            "results": results
        })
        
    except Exception as e:
        logger.error(f"Batch operation failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@bp_lifecycle.route("/history", methods=["GET"])
def get_operation_history():
    """Get service operation history
    
    Query params:
    - service: Filter by service name (optional)
    """
    try:
        service_name = request.args.get("service")
        history = lifecycle_manager.get_operation_history(service_name)
        
        return jsonify({
            "success": True,
            "count": len(history),
            "history": history
        })
        
    except Exception as e:
        logger.error(f"Failed to get operation history: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@bp_lifecycle.route("/status", methods=["GET"])
def get_all_services_status():
    """Get current status of all services"""
    try:
        registry = get_service_registry()
        all_services = registry.get_all_services()
        
        status_summary = {
            "timestamp": datetime.utcnow().isoformat(),
            "total": len(all_services),
            "by_status": {},
            "by_category": {},
            "services": {}
        }
        
        for service_name, service_info in all_services.items():
            # Get instance and check actual status
            instance = get_service(service_name)
            
            if instance and hasattr(instance, 'is_running'):
                is_running = instance.is_running()
                status = ServiceStatus.RUNNING if is_running else ServiceStatus.STOPPED
            else:
                status = service_info.status
            
            # Update counts
            status_str = status.value
            status_summary["by_status"][status_str] = status_summary["by_status"].get(status_str, 0) + 1
            
            category_str = service_info.category.value
            status_summary["by_category"][category_str] = status_summary["by_category"].get(category_str, 0) + 1
            
            # Service details
            status_summary["services"][service_name] = {
                "name": service_name,
                "category": category_str,
                "status": status_str,
                "description": service_info.description,
                "dependencies": service_info.dependencies,
                "has_instance": instance is not None
            }
        
        return jsonify({"success": True, "status": status_summary})
        
    except Exception as e:
        logger.error(f"Failed to get services status: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@bp_lifecycle.route("/categories", methods=["GET"])
def get_service_categories():
    """Get all service categories with their services"""
    try:
        registry = get_service_registry()
        all_services = registry.get_all_services()
        
        categories = {}
        for service_name, service_info in all_services.items():
            category = service_info.category.value
            if category not in categories:
                categories[category] = []
            categories[category].append({
                "name": service_name,
                "description": service_info.description,
                "status": service_info.status.value
            })
        
        return jsonify({
            "success": True,
            "categories": categories,
            "total_categories": len(categories)
        })
        
    except Exception as e:
        logger.error(f"Failed to get service categories: {e}")
        return jsonify({"success": False, "error": str(e)}), 500
