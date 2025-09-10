from __future__ import annotations

import asyncio
import time
from typing import Awaitable, Callable, TypeVar

T = TypeVar("T")


class CircuitBreaker:
    """Simple circuit breaker implementation.

    States: CLOSED -> OPEN -> HALF_OPEN -> CLOSED
    """

    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: float = 60.0,
        half_open_max_calls: int = 3,
    ) -> None:
        self.failure_threshold = int(failure_threshold)
        self.recovery_timeout = float(recovery_timeout)
        self.half_open_max_calls = int(half_open_max_calls)

        self.state = "CLOSED"
        self.failures = 0
        self.opened_at = 0.0
        self.half_open_calls = 0

    def _to_open(self) -> None:
        self.state = "OPEN"
        self.opened_at = time.time()
        self.failures = 0
        self.half_open_calls = 0

    def _to_half_open(self) -> None:
        self.state = "HALF_OPEN"
        self.half_open_calls = 0

    def _to_closed(self) -> None:
        self.state = "CLOSED"
        self.failures = 0
        self.half_open_calls = 0

    async def call(self, func: Callable[..., Awaitable[T]], *args, **kwargs) -> T:
        now = time.time()
        if self.state == "OPEN":
            if now - self.opened_at < self.recovery_timeout:
                raise RuntimeError("circuit_open")
            self._to_half_open()

        try:
            if self.state == "HALF_OPEN":
                self.half_open_calls += 1
                if self.half_open_calls > self.half_open_max_calls:
                    raise RuntimeError("half_open_limit")
            result = await func(*args, **kwargs)
        except Exception:
            self.failures += 1
            if self.state in ("CLOSED", "HALF_OPEN") and self.failures >= self.failure_threshold:
                self._to_open()
            raise
        else:
            if self.state == "HALF_OPEN":
                self._to_closed()
            return result
