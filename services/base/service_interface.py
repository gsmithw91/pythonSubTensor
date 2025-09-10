from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, Optional


class BaseService(ABC):
    """Standard interface for all long-running services.

    Services should implement async start/stop to enable cooperative multitasking
    and graceful shutdowns. Health and metrics allow the server and orchestrator
    to reason about service state.
    """

    name: str = "base_service"
    version: str = "0.1.0"

    def __init__(self) -> None:
        self._running: bool = False

    @abstractmethod
    async def start(self) -> bool:
        """Start the service. Should be idempotent.

        Returns True if the service transitioned to running, False otherwise.
        """

    @abstractmethod
    async def stop(self) -> bool:
        """Stop the service. Should be idempotent and fast."""

    def is_running(self) -> bool:
        return bool(self._running)

    @abstractmethod
    def health_check(self) -> Dict[str, Any]:
        """Return a compact health summary.

        Example:
        {"status": "ok|degraded|error", "details": {...}}
        """

    @abstractmethod
    def get_metrics(self) -> Dict[str, Any]:
        """Return lightweight metrics for monitoring/observability."""

    def status(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "version": self.version,
            "running": self.is_running(),
            "health": self.health_check(),
            "metrics": self.get_metrics(),
        }
