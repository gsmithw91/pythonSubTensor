#!/usr/bin/env python3
"""
Service Health Monitoring System
Provides continuous health monitoring with alerting for all services
"""

import asyncio
import time
from typing import Dict, Any, List, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import defaultdict, deque

from config.logging_config import get_logger
from services.base.service_interface import BaseService

logger = get_logger("service_health_monitor")


@dataclass
class HealthRecord:
    """Individual health check record"""
    timestamp: float
    service_name: str
    status: str
    details: Dict[str, Any]
    response_time: float
    

@dataclass
class ServiceMetrics:
    """Service performance metrics"""
    name: str
    total_checks: int = 0
    successful_checks: int = 0
    failed_checks: int = 0
    avg_response_time: float = 0.0
    last_check: Optional[float] = None
    last_status: str = "unknown"
    uptime_percentage: float = 100.0
    health_history: deque = field(default_factory=lambda: deque(maxlen=100))


class ServiceHealthMonitor(BaseService):
    """
    Comprehensive service health monitoring with alerting
    """
    
    name: str = "service_health_monitor"
    version: str = "1.0.0"
    
    def __init__(
        self, 
        check_interval: int = 30,
        alert_threshold: int = 3,
        history_retention: int = 1000,
        enable_alerts: bool = True
    ):
        super().__init__()
        self.check_interval = check_interval
        self.alert_threshold = alert_threshold
        self.history_retention = history_retention
        self.enable_alerts = enable_alerts
        
        # Service registry and metrics
        self.service_registry: Dict[str, BaseService] = {}
        self.service_metrics: Dict[str, ServiceMetrics] = {}
        self.health_history: deque = deque(maxlen=history_retention)
        
        # Monitoring state
        self.monitoring_task: Optional[asyncio.Task] = None
        self.alert_callbacks: List[Callable] = []
        
        # Alert state tracking
        self.consecutive_failures: Dict[str, int] = defaultdict(int)
        self.alert_cooldowns: Dict[str, float] = {}

        # Socket emission namespace used by React hooks
        self._socket_namespace = '/service-events'

    def _emit_socket(self, event: str, payload: Dict[str, Any]) -> None:
        """Best-effort Socket.IO emit. No-op if socket is unavailable.

        Emits on a dedicated namespace used by the frontend (`/service-events`).
        """
        try:
            from server.app_enhanced import socketio  # type: ignore
        except Exception:
            socketio = None  # type: ignore
        try:
            if socketio:
                socketio.emit(event, payload, namespace=self._socket_namespace, broadcast=True)
        except Exception:
            # Never fail monitoring due to socket issues
            pass
        
    async def start(self) -> bool:
        """Start the health monitoring service"""
        try:
            if self.monitoring_task and not self.monitoring_task.done():
                logger.warning("Health monitor already running")
                return True
            
            self.monitoring_task = asyncio.create_task(self._monitoring_loop())
            self._running = True
            logger.info(f"Service health monitor started (interval: {self.check_interval}s)")
            return True
            
        except Exception as e:
            logger.error(f"Failed to start health monitor: {e}")
            return False
    
    async def stop(self) -> bool:
        """Stop the health monitoring service"""
        try:
            self._running = False
            
            if self.monitoring_task:
                self.monitoring_task.cancel()
                try:
                    await self.monitoring_task
                except asyncio.CancelledError:
                    pass
            
            logger.info("Service health monitor stopped")
            return True
            
        except Exception as e:
            logger.error(f"Failed to stop health monitor: {e}")
            return False
    
    def register_service(self, name: str, service: BaseService):
        """Register a service for monitoring"""
        self.service_registry[name] = service
        self.service_metrics[name] = ServiceMetrics(name=name)
        logger.info(f"Registered service for monitoring: {name}")
    
    def unregister_service(self, name: str):
        """Unregister a service from monitoring"""
        if name in self.service_registry:
            del self.service_registry[name]
        if name in self.service_metrics:
            del self.service_metrics[name]
        logger.info(f"Unregistered service from monitoring: {name}")
    
    def add_alert_callback(self, callback: Callable[[str, Dict[str, Any]], None]):
        """Add callback for health alerts"""
        self.alert_callbacks.append(callback)
    
    async def _monitoring_loop(self):
        """Main monitoring loop"""
        logger.info("Starting health monitoring loop")
        
        while self._running:
            try:
                start_time = time.time()
                
                # Check all registered services
                await self._check_all_services()
                
                # Process alerts
                if self.enable_alerts:
                    await self._process_alerts()
                
                # Calculate sleep time to maintain interval
                elapsed = time.time() - start_time
                sleep_time = max(0, self.check_interval - elapsed)
                
                if sleep_time > 0:
                    await asyncio.sleep(sleep_time)
                    
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in monitoring loop: {e}")
                await asyncio.sleep(5)  # Brief pause before retry
        
        logger.info("Health monitoring loop stopped")
    
    async def _check_all_services(self):
        """Check health of all registered services"""
        if not self.service_registry:
            return
        
        check_time = time.time()
        
        # Create tasks for concurrent health checks
        tasks = []
        for service_name, service in self.service_registry.items():
            task = asyncio.create_task(
                self._check_service_health(service_name, service, check_time)
            )
            tasks.append(task)

        # Wait for all health checks to complete
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)

        # Emit a consolidated update to clients
        try:
            summary = {
                'timestamp': check_time,
                'services': {
                    name: {
                        'status': m.last_status,
                        'last_check': m.last_check,
                        'avg_response_time': round(m.avg_response_time, 3),
                        'consecutive_failures': self.consecutive_failures.get(name, 0),
                    }
                    for name, m in self.service_metrics.items()
                }
            }
            self._emit_socket('service_health_update', summary)
            # Also emit an aggregate metrics snapshot
            agg = self.get_metrics() or {}
            self._emit_socket('service_metrics_update', agg)
        except Exception:
            pass
    
    async def _check_service_health(self, service_name: str, service: BaseService, check_time: float):
        """Check health of a single service"""
        start_time = time.time()
        
        try:
            # Perform health check with timeout
            health_check_task = asyncio.create_task(
                asyncio.to_thread(service.health_check)
            )
            
            health = await asyncio.wait_for(health_check_task, timeout=10.0)
            response_time = time.time() - start_time
            
            # Create health record
            record = HealthRecord(
                timestamp=check_time,
                service_name=service_name,
                status=health.get('status', 'unknown'),
                details=health.get('details', {}),
                response_time=response_time
            )
            
            # Update metrics
            self._update_service_metrics(service_name, record, success=True)
            
            # Add to history
            self.health_history.append(record)
            
            # Reset failure count on success
            if record.status in ('ok', 'healthy'):
                self.consecutive_failures[service_name] = 0
            else:
                self.consecutive_failures[service_name] += 1

            # Broadcast status change if changed
            try:
                prev = getattr(self.service_metrics.get(service_name), 'last_status', None)
                if prev is not None and prev != record.status:
                    self._emit_socket('service_status_change', {
                        'serviceName': service_name,
                        'status': record.status,
                        'previousStatus': prev,
                        'timestamp': check_time,
                    })
            except Exception:
                pass
            
        except asyncio.TimeoutError:
            response_time = time.time() - start_time
            record = HealthRecord(
                timestamp=check_time,
                service_name=service_name,
                status='timeout',
                details={'error': 'Health check timed out'},
                response_time=response_time
            )
            
            self._update_service_metrics(service_name, record, success=False)
            self.health_history.append(record)
            self.consecutive_failures[service_name] += 1
            try:
                prev = getattr(self.service_metrics.get(service_name), 'last_status', None)
                if prev is not None and prev != record.status:
                    self._emit_socket('service_status_change', {
                        'serviceName': service_name,
                        'status': record.status,
                        'previousStatus': prev,
                        'timestamp': check_time,
                    })
            except Exception:
                pass
            
        except Exception as e:
            response_time = time.time() - start_time
            record = HealthRecord(
                timestamp=check_time,
                service_name=service_name,
                status='error',
                details={'error': str(e)},
                response_time=response_time
            )
            
            self._update_service_metrics(service_name, record, success=False)
            self.health_history.append(record)
            self.consecutive_failures[service_name] += 1
            try:
                prev = getattr(self.service_metrics.get(service_name), 'last_status', None)
                if prev is not None and prev != record.status:
                    self._emit_socket('service_status_change', {
                        'serviceName': service_name,
                        'status': record.status,
                        'previousStatus': prev,
                        'timestamp': check_time,
                    })
            except Exception:
                pass
    
    def _update_service_metrics(self, service_name: str, record: HealthRecord, success: bool):
        """Update metrics for a service"""
        if service_name not in self.service_metrics:
            self.service_metrics[service_name] = ServiceMetrics(name=service_name)
        
        metrics = self.service_metrics[service_name]
        metrics.total_checks += 1
        metrics.last_check = record.timestamp
        metrics.last_status = record.status
        
        if success and record.status in ('ok', 'healthy'):
            metrics.successful_checks += 1
        else:
            metrics.failed_checks += 1
        
        # Update average response time
        if metrics.total_checks == 1:
            metrics.avg_response_time = record.response_time
        else:
            metrics.avg_response_time = (
                (metrics.avg_response_time * (metrics.total_checks - 1) + record.response_time) 
                / metrics.total_checks
            )
        
        # Calculate uptime percentage
        metrics.uptime_percentage = (metrics.successful_checks / metrics.total_checks) * 100
        
        # Add to service history
        metrics.health_history.append(record)
    
    async def _process_alerts(self):
        """Process and send alerts for unhealthy services"""
        current_time = time.time()
        
        for service_name, failure_count in self.consecutive_failures.items():
            if failure_count >= self.alert_threshold:
                # Check if we're in cooldown period
                last_alert = self.alert_cooldowns.get(service_name, 0)
                if current_time - last_alert < 300:  # 5-minute cooldown
                    continue
                
                # Send alert
                await self._send_alert(service_name, failure_count)
                self.alert_cooldowns[service_name] = current_time
    
    async def _send_alert(self, service_name: str, failure_count: int):
        """Send alert for service failure"""
        metrics = self.service_metrics.get(service_name)
        if not metrics:
            return
        
        alert_data = {
            'service_name': service_name,
            'failure_count': failure_count,
            'last_status': metrics.last_status,
            'uptime_percentage': metrics.uptime_percentage,
            'avg_response_time': metrics.avg_response_time,
            'timestamp': time.time()
        }
        
        logger.warning(f"Service alert: {service_name} has failed {failure_count} consecutive checks")
        
        # Call alert callbacks
        for callback in self.alert_callbacks:
            try:
                await asyncio.to_thread(callback, service_name, alert_data)
            except Exception as e:
                logger.error(f"Alert callback failed: {e}")
        # Also broadcast alert to UI (best-effort)
        try:
            self._emit_socket('service_alert', alert_data)
        except Exception:
            pass
    
    def get_system_health_summary(self) -> Dict[str, Any]:
        """Get comprehensive health summary for all services"""
        current_time = time.time()
        
        # Overall system status
        total_services = len(self.service_registry)
        healthy_services = sum(
            1 for metrics in self.service_metrics.values()
            if metrics.last_status in ('ok', 'healthy')
        )
        
        system_status = "healthy" if healthy_services == total_services else "degraded"
        if healthy_services == 0 and total_services > 0:
            system_status = "critical"
        
        # Service summaries
        service_summaries = {}
        for name, metrics in self.service_metrics.items():
            service_summaries[name] = {
                'status': metrics.last_status,
                'uptime_percentage': round(metrics.uptime_percentage, 2),
                'avg_response_time': round(metrics.avg_response_time, 3),
                'total_checks': metrics.total_checks,
                'last_check': metrics.last_check,
                'consecutive_failures': self.consecutive_failures.get(name, 0)
            }
        
        return {
            'system_status': system_status,
            'timestamp': current_time,
            'total_services': total_services,
            'healthy_services': healthy_services,
            'degraded_services': total_services - healthy_services,
            'services': service_summaries,
            'monitoring': {
                'check_interval': self.check_interval,
                'alert_threshold': self.alert_threshold,
                'total_health_records': len(self.health_history)
            }
        }
    
    def get_service_history(self, service_name: str, hours: int = 24) -> List[Dict[str, Any]]:
        """Get health history for a specific service"""
        cutoff_time = time.time() - (hours * 3600)
        
        history = []
        for record in self.health_history:
            if record.service_name == service_name and record.timestamp >= cutoff_time:
                history.append({
                    'timestamp': record.timestamp,
                    'status': record.status,
                    'response_time': record.response_time,
                    'details': record.details
                })
        
        return sorted(history, key=lambda x: x['timestamp'])
    
    def health_check(self) -> Dict[str, Any]:
        """Health check for the monitor itself"""
        try:
            is_running = self._running and (
                self.monitoring_task and not self.monitoring_task.done()
            )
            
            return {
                'status': 'ok' if is_running else 'stopped',
                'details': {
                    'monitoring_active': is_running,
                    'registered_services': len(self.service_registry),
                    'health_records': len(self.health_history),
                    'check_interval': self.check_interval,
                    'alerts_enabled': self.enable_alerts
                }
            }
        except Exception as e:
            return {
                'status': 'error',
                'details': {'error': str(e)}
            }
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get monitoring metrics"""
        try:
            total_checks = sum(m.total_checks for m in self.service_metrics.values())
            total_failures = sum(m.failed_checks for m in self.service_metrics.values())
            
            return {
                'total_services_monitored': len(self.service_registry),
                'total_health_checks': total_checks,
                'total_failures': total_failures,
                'failure_rate': (total_failures / total_checks * 100) if total_checks > 0 else 0,
                'avg_response_time': sum(m.avg_response_time for m in self.service_metrics.values()) / len(self.service_metrics) if self.service_metrics else 0,
                'alerts_sent': len(self.alert_cooldowns),
                'monitoring_uptime': time.time() - getattr(self, '_start_time', time.time())
            }
        except Exception as e:
            return {'error': str(e)}
