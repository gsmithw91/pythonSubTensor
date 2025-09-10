from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass
class PriceAlertConfig:
    interval: int = 900
    min_change_pct: float = 0.0


@dataclass
class DiscordConfig:
    enabled: bool = False
    channel_id: Optional[str] = None


@dataclass
class LoggingConfig:
    level: str = "INFO"


@dataclass
class ServicesConfig:
    alerts_price_alert: PriceAlertConfig = PriceAlertConfig()
    discord: DiscordConfig = DiscordConfig()


@dataclass
class AppConfig:
    services: ServicesConfig = ServicesConfig()
    logging: LoggingConfig = LoggingConfig()
