from __future__ import annotations

"""Lightweight service hub to avoid circular imports during stepwise refactor.

app_enhanced (or future bootstrap) assigns instances via set_* functions.
Blueprints read them via get_* accessors without importing app_enhanced.
"""

from typing import Any, Optional

_services: dict[str, Any] = {}


def set_service(name: str, value: Any) -> None:
    _services[name] = value


def get_service(name: str) -> Optional[Any]:
    return _services.get(name)


# Convenience wrappers for common services used in routes
def get_discord_service():
    return get_service("discord_service")


def get_price_alert_service():
    return get_service("price_alert_service")


def get_all_subnet_alert_service():
    return get_service("all_subnet_alert_service")


def get_ohlc_service():
    return get_service("ohlc_service")


def get_rebalance_alert_service():
    return get_service("rebalance_alert_service")


def get_rebalance_exec_service():
    return get_service("rebalance_exec_service")


def get_anomaly_service():
    return get_service("anomaly_service")


def get_alerts_router_service():
    return get_service("alerts_router_service")


def get_minute_spike_service():
    return get_service("minute_spike_service")

