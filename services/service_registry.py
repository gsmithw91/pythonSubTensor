#!/usr/bin/env python3
"""
Service Registry for Bittensor Services Architecture

This module provides a centralized registry for all services in the Bittensor system,
enabling dynamic service discovery, lifecycle management, and integration with the server.
"""

import os
import threading
from typing import Dict, Any, List, Optional, Type, Callable
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

class ServiceCategory(Enum):
    """Service categories for organization"""
    ALERTS = "alerts"
    DISCORD = "discord"
    NOTIFY = "notify"
    CORE = "core"
    DATA = "data"
    MONITORING = "monitoring"
    EXECUTION = "execution"
    TESTING = "testing"

class ServiceStatus(Enum):
    """Service status states"""
    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    ERROR = "error"

@dataclass
class ServiceInfo:
    """Service information and metadata"""
    name: str
    category: ServiceCategory
    module_path: str
    class_name: str
    description: str
    dependencies: List[str]
    config_keys: List[str]
    api_endpoints: List[str]
    status: ServiceStatus = ServiceStatus.STOPPED
    instance: Optional[Any] = None
    error_message: Optional[str] = None

class ServiceRegistry:
    """Centralized service registry for the Bittensor system"""
    
    def __init__(self):
        self._services: Dict[str, ServiceInfo] = {}
        self._lock = threading.RLock()
        self._initialize_registry()
    
    def _initialize_registry(self):
        """Initialize the service registry with all known services"""
        
        # Alert Services
        self.register_service(ServiceInfo(
            name="price_alert_service",
            category=ServiceCategory.ALERTS,
            module_path="services.alerts.price_alert_service",
            class_name="PriceAlertService",
            description="Price-based alert monitoring and notifications",
            dependencies=["generic_db_service"],
            config_keys=["PRICE_ALERT_INTERVAL_SECONDS", "DISCORD_ALERT_CHANNEL_ID"],
            api_endpoints=["/api/alerts/price/*"]
        ))
        
        self.register_service(ServiceInfo(
            name="all_subnets_alert_service",
            category=ServiceCategory.ALERTS,
            module_path="services.alerts.all_subnets_alert_service",
            class_name="AllSubnetsAlertService",
            description="Comprehensive subnet monitoring and alerting",
            dependencies=["generic_db_service"],
            config_keys=["ALL_SUBNETS_ALERT_INTERVAL_SECONDS"],
            api_endpoints=["/api/alerts/subnets/*"]
        ))
        
        self.register_service(ServiceInfo(
            name="portfolio_risk_alert_service",
            category=ServiceCategory.ALERTS,
            module_path="services.alerts.portfolio_risk_alert_service",
            class_name="PortfolioRiskAlertService",
            description="Portfolio risk monitoring and alerts",
            dependencies=["generic_db_service"],
            config_keys=["PORTFOLIO_RISK_INTERVAL_SECONDS"],
            api_endpoints=["/api/alerts/portfolio/*"]
        ))
        
        self.register_service(ServiceInfo(
            name="rebalance_alert_service",
            category=ServiceCategory.ALERTS,
            module_path="services.alerts.rebalance_alert_service",
            class_name="RebalanceAlertService",
            description="Portfolio rebalancing opportunity alerts",
            dependencies=["generic_db_service"],
            config_keys=["REBALANCE_ALERT_INTERVAL_SECONDS"],
            api_endpoints=["/api/alerts/rebalance/*"]
        ))
        
        self.register_service(ServiceInfo(
            name="five_minute_alert_service",
            category=ServiceCategory.ALERTS,
            module_path="services.alerts.five_minute_alert_service",
            class_name="FiveMinuteAlertService",
            description="High-frequency 5-minute interval alerts",
            dependencies=["generic_db_service"],
            config_keys=["FIVE_MINUTE_ALERT_INTERVAL_SECONDS"],
            api_endpoints=["/api/alerts/five-minute/*"]
        ))
        
        self.register_service(ServiceInfo(
            name="multi_timeframe_alert_manager",
            category=ServiceCategory.ALERTS,
            module_path="services.alerts.multi_timeframe_alert_manager",
            class_name="MultiTimeframeAlertManager",
            description="Coordinated multi-timeframe alert management",
            dependencies=["generic_db_service"],
            config_keys=["MULTI_TIMEFRAME_ALERT_CONFIG"],
            api_endpoints=["/api/alerts/multi-timeframe/*"]
        ))
        
        self.register_service(ServiceInfo(
            name="strategy_alert_handler",
            category=ServiceCategory.ALERTS,
            module_path="services.alerts.strategy_alert_handler",
            class_name="StrategyAlertHandler",
            description="Strategy-based alert handling and execution",
            dependencies=["generic_db_service"],
            config_keys=["STRATEGY_ALERT_CONFIG"],
            api_endpoints=["/api/strategies/automated/handler/*"]
        ))
        
        self.register_service(ServiceInfo(
            name="alert_tier_manager",
            category=ServiceCategory.ALERTS,
            module_path="services.alerts.alert_tier_manager",
            class_name="AlertTierManager",
            description="Alert escalation and tier management",
            dependencies=["generic_db_service"],
            config_keys=["ALERT_TIER_CONFIG"],
            api_endpoints=["/api/services/alerts/tiers/*"]
        ))
        
        self.register_service(ServiceInfo(
            name="alerts_router_service",
            category=ServiceCategory.ALERTS,
            module_path="services.alerts.alerts_router_service",
            class_name="AlertsRouterService",
            description="Routes alerts to different notification channels",
            dependencies=["discord_bot_service", "email_notifier", "slack_notifier"],
            config_keys=["ALERTS_ROUTER_COOLDOWN"],
            api_endpoints=["/api/alerts/router/*"]
        ))
        
        # Discord Services
        self.register_service(ServiceInfo(
            name="discord_bot_service_enhanced",
            category=ServiceCategory.DISCORD,
            module_path="services.discord.discord_bot_service_enhanced",
            class_name="DiscordBotService",
            description="Enhanced modular Discord bot with orchestrator integration",
            dependencies=[],
            config_keys=["DISCORD_TOKEN", "DISCORD_CHANNEL_ID"],
            api_endpoints=["/api/discord/*"]
        ))
        
        # Notification Services
        self.register_service(ServiceInfo(
            name="email_notifier",
            category=ServiceCategory.NOTIFY,
            module_path="services.notify.email_notifier",
            class_name="EmailNotifier",
            description="SMTP email notification service",
            dependencies=[],
            config_keys=["EMAIL_SMTP_HOST", "EMAIL_SMTP_PORT", "EMAIL_USERNAME", "EMAIL_PASSWORD"],
            api_endpoints=[]
        ))
        
        self.register_service(ServiceInfo(
            name="slack_notifier",
            category=ServiceCategory.NOTIFY,
            module_path="services.notify.slack_notifier",
            class_name="SlackNotifier",
            description="Slack webhook notification service",
            dependencies=[],
            config_keys=["SLACK_WEBHOOK_URL"],
            api_endpoints=[]
        ))
        
        # Core Services
        self.register_service(ServiceInfo(
            name="generic_db_service",
            category=ServiceCategory.CORE,
            module_path="services.core.generic_db_service",
            class_name="GenericDBService",
            description="Generic database service for SQLite operations",
            dependencies=[],
            config_keys=["GENERIC_DB_PATH"],
            api_endpoints=["/api/db/*"]
        ))
        
        # Data Services
        self.register_service(ServiceInfo(
            name="ohlc_db_service",
            category=ServiceCategory.DATA,
            module_path="services.data.ohlc_db_service",
            class_name="OHLCDBService",
            description="OHLC data database operations and management",
            dependencies=["generic_db_service"],
            config_keys=["OHLC_DB_PATH"],
            api_endpoints=["/api/data/ohlc/*"]
        ))
        
        # Price Snapshot Service (now has a thin class wrapper)
        self.register_service(ServiceInfo(
            name="price_snapshot_service",
            category=ServiceCategory.DATA,
            module_path="services.data.price_snapshot_service",
            class_name="PriceSnapshotService",
            description="Price snapshot collection and storage (JSON metrics + DB)",
            dependencies=["generic_db_service"],
            config_keys=["ENABLE_PRICE_SNAPSHOT_SERVICE", "PRICE_SNAPSHOT_INTERVAL_SECONDS", "PRICE_SNAPSHOT_DISCORD_NOTIFY"],
            api_endpoints=["/api/metrics/price-snapshot"]
        ))
        
        self.register_service(ServiceInfo(
            name="subnet_docs_service",
            category=ServiceCategory.DATA,
            module_path="services.data.subnet_docs_service",
            class_name="SubnetDocsService",
            description="Subnet documentation discovery and management",
            dependencies=[],
            config_keys=["SUBNET_DOCS_PATH"],
            api_endpoints=["/api/data/subnet-docs/*"]
        ))
        
        # Monitoring Services
        self.register_service(ServiceInfo(
            name="anomaly_detector_service",
            category=ServiceCategory.MONITORING,
            module_path="services.monitoring.anomaly_detector_service",
            class_name="AnomalyDetectorService",
            description="Statistical anomaly detection for market data",
            dependencies=["generic_db_service"],
            config_keys=["ANOMALY_INTERVAL_SECONDS"],
            api_endpoints=["/api/monitoring/anomalies/*"]
        ))
        
        self.register_service(ServiceInfo(
            name="minute_spike_service",
            category=ServiceCategory.MONITORING,
            module_path="services.monitoring.minute_spike_service",
            class_name="MinuteSpikeCollectorService",
            description="Minute-level price spike detection and collection",
            dependencies=["generic_db_service"],
            config_keys=["MINUTE_SPIKE_INTERVAL_SECONDS", "MINUTE_SPIKE_HOURS_FROM_END"],
            api_endpoints=["/api/monitoring/spikes/*"]
        ))
        
        self.register_service(ServiceInfo(
            name="ohlc_minute_service",
            category=ServiceCategory.MONITORING,
            module_path="services.monitoring.ohlc_minute_service",
            class_name="OHLCMinuteService",
            description="Real-time OHLC data collection and monitoring",
            dependencies=["ohlc_db_service"],
            config_keys=["OHLC_MINUTE_INTERVAL_SECONDS"],
            api_endpoints=["/api/monitoring/ohlc/*"]
        ))
        
        # Execution Services
        self.register_service(ServiceInfo(
            name="rebalance_execution_service",
            category=ServiceCategory.EXECUTION,
            module_path="services.execution.rebalance_execution_service",
            class_name="RebalanceExecutionService",
            description="Portfolio rebalancing execution and management",
            dependencies=["generic_db_service"],
            config_keys=["REBALANCE_EXECUTION_CONFIG"],
            api_endpoints=["/api/execution/rebalance/*"]
        ))

        # Automated Trader Service
        self.register_service(ServiceInfo(
            name="automated_trading_service",
            category=ServiceCategory.EXECUTION,
            module_path="services.execution.automated_trading_service",
            class_name="AutomatedTradingService",
            description="Automated strategy execution and arbitrage rotation manager",
            dependencies=["generic_db_service", "ohlc_db_service"],
            config_keys=[
                "AUTO_TRADER_INTERVAL_SECONDS",
                "AUTO_TRADER_DEFAULT_STRATEGIES",
                "AUTO_TRADER_DRY_RUN",
                "AUTO_TRADER_MAX_TAO_PER_CYCLE",
            ],
            api_endpoints=["/api/services/automated_trading_service/*"]
        ))

        # Paper Trading (simulation/testing)
        self.register_service(ServiceInfo(
            name="paper_trading_service",
            category=ServiceCategory.TESTING,
            module_path="services.paper_trading.paper_trading_service",
            class_name="PaperTradingService",
            description="Simulated trading using USD, TAO, and subnet alpha",
            dependencies=["generic_db_service"],
            config_keys=[],
            api_endpoints=["/api/paper/*"]
        ))
        
        self.register_service(ServiceInfo(
            name="retry_processor",
            category=ServiceCategory.EXECUTION,
            module_path="services.execution.retry_processor",
            class_name="RetryProcessor",
            description="Retry logic processor for failed operations",
            dependencies=[],
            config_keys=["RETRY_PROCESSOR_CONFIG"],
            api_endpoints=[]
        ))
        
        # Testing Services
        # Note: backtest_scheduler_service not yet implemented
        # self.register_service(ServiceInfo(
        #     name="backtest_scheduler_service",
        #     category=ServiceCategory.EXECUTION,
        #     module_path="services.execution.backtest_scheduler_service",
        #     class_name="BacktestSchedulerService",
        #     description="Automated strategy backtesting scheduler",
        #     dependencies=["generic_db_service"],
        #     config_keys=["BACKTEST_SCHEDULER_INTERVAL"],
        #     api_endpoints=["/api/backtests/scheduler/*"]
        # ))
    
    def register_service(self, service_info: ServiceInfo):
        """Register a service in the registry"""
        with self._lock:
            self._services[service_info.name] = service_info
    
    def get_service(self, name: str) -> Optional[ServiceInfo]:
        """Get service information by name"""
        with self._lock:
            return self._services.get(name)
    
    def get_services_by_category(self, category: ServiceCategory) -> List[ServiceInfo]:
        """Get all services in a specific category"""
        with self._lock:
            return [service for service in self._services.values() if service.category == category]
    
    def get_all_services(self) -> Dict[str, ServiceInfo]:
        """Get all registered services"""
        with self._lock:
            return self._services.copy()
    
    def get_service_dependencies(self, name: str) -> List[str]:
        """Get dependencies for a specific service"""
        service = self.get_service(name)
        return service.dependencies if service else []
    
    def get_startup_order(self) -> List[str]:
        """Get services in dependency-resolved startup order"""
        # Simple topological sort for service dependencies
        visited = set()
        temp_visited = set()
        result = []
        
        def visit(service_name: str):
            if service_name in temp_visited:
                # Circular dependency detected - skip for now
                return
            if service_name in visited:
                return
            
            temp_visited.add(service_name)
            service = self.get_service(service_name)
            if service:
                for dep in service.dependencies:
                    if dep in self._services:
                        visit(dep)
            
            temp_visited.remove(service_name)
            visited.add(service_name)
            result.append(service_name)
        
        for service_name in self._services.keys():
            if service_name not in visited:
                visit(service_name)
        
        return result
    
    def get_service_status_summary(self) -> Dict[str, Any]:
        """Get summary of all service statuses"""
        with self._lock:
            summary = {
                "total_services": len(self._services),
                "by_status": {},
                "by_category": {},
                "services": {}
            }
            
            for service in self._services.values():
                # Count by status
                status_str = service.status.value
                summary["by_status"][status_str] = summary["by_status"].get(status_str, 0) + 1
                
                # Count by category
                category_str = service.category.value
                summary["by_category"][category_str] = summary["by_category"].get(category_str, 0) + 1
                
                # Service details
                summary["services"][service.name] = {
                    "status": status_str,
                    "category": category_str,
                    "description": service.description,
                    "error": service.error_message
                }
            
            return summary
    
    def update_service_status(self, name: str, status: ServiceStatus, error_message: Optional[str] = None):
        """Update service status"""
        with self._lock:
            if name in self._services:
                self._services[name].status = status
                self._services[name].error_message = error_message
    
    def set_service_instance(self, name: str, instance: Any):
        """Set service instance reference"""
        with self._lock:
            if name in self._services:
                self._services[name].instance = instance

# Global service registry instance
_service_registry = None

def get_service_registry() -> ServiceRegistry:
    """Get the global service registry instance"""
    global _service_registry
    if _service_registry is None:
        _service_registry = ServiceRegistry()
    return _service_registry

def get_service_info(name: str) -> Optional[ServiceInfo]:
    """Convenience function to get service info"""
    return get_service_registry().get_service(name)

def get_services_by_category(category: ServiceCategory) -> List[ServiceInfo]:
    """Convenience function to get services by category"""
    return get_service_registry().get_services_by_category(category)
