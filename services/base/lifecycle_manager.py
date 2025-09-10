from __future__ import annotations

import asyncio
from typing import Dict, Optional

from .service_interface import BaseService


class LifecycleManager:
    """Coordinates start/stop for multiple services and ensures timeouts."""

    def __init__(self, start_timeout: float = 15.0, stop_timeout: float = 10.0) -> None:
        self._services: Dict[str, BaseService] = {}
        self._start_timeout = float(start_timeout)
        self._stop_timeout = float(stop_timeout)

    def register(self, service: BaseService) -> None:
        self._services[service.name] = service

    def get(self, name: str) -> Optional[BaseService]:
        return self._services.get(name)

    async def start_all(self) -> Dict[str, bool]:
        results: Dict[str, bool] = {}
        for name, svc in self._services.items():
            try:
                results[name] = await asyncio.wait_for(svc.start(), timeout=self._start_timeout)
            except Exception:
                results[name] = False
        return results

    async def stop_all(self) -> Dict[str, bool]:
        results: Dict[str, bool] = {}
        for name, svc in self._services.items():
            try:
                results[name] = await asyncio.wait_for(svc.stop(), timeout=self._stop_timeout)
            except Exception:
                results[name] = False
        return results
