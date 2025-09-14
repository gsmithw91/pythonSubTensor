"""
Alert Services Package

Lightweight initializer — import concrete modules directly when needed, e.g.:
    from services.alerts.alerts_router_service import AlertsRouterService
"""

# Names for discoverability without importing heavy dependencies here
__all__ = [
    'alert_service',
    'alert_tier_manager',
    'all_subnets_alert_service',
    'price_alert_service',
    'alerts_router_service',
]
