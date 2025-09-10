"""
Bittensor Services Package

This package contains all services for the Bittensor multi-agent system,
organized into logical categories for better maintainability and scalability.

Service Categories:
- alerts: Alert and notification services
- discord: Discord bot integration services  
- notify: External notification services (email, Slack)
- core: Core infrastructure services
- data: Data collection and storage services
- monitoring: Monitoring and analysis services
- execution: Trading and execution services

For detailed documentation, see services/README.md
"""

# Import all service categories
from . import alerts
from . import discord
from . import notify
from . import core
from . import data
from . import monitoring
from . import execution

# Backward compatibility - expose commonly used services at package level
from .core.generic_db_service import GenericDBService
from .monitoring.anomaly_detector_service import AnomalyDetectorService
from .monitoring.ohlc_minute_service import OHLCMinuteService
from .data.subnet_docs_service import SubnetDocsService
from .execution.rebalance_execution_service import RebalanceExecutionService
# Note: price_snapshot_service is script-based, not class-based

__all__ = [
    # Service categories
    'alerts',
    'discord', 
    'notify',
    'core',
    'data',
    'monitoring',
    'execution',
    # Commonly used services (backward compatibility)
    'GenericDBService',
    'AnomalyDetectorService',
    'OHLCMinuteService',
    'RebalanceExecutionService',
    'SubnetDocsService'
]
