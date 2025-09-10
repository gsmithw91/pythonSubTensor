from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Dict


@dataclass
class TokenBucket:
    capacity: int
    refill_rate_per_sec: float
    tokens: float = 0.0
    last_refill: float = 0.0

    def allow(self, cost: float = 1.0) -> bool:
        now = time.time()
        if self.last_refill == 0.0:
            self.last_refill = now
            self.tokens = self.capacity
        delta = now - self.last_refill
        self.tokens = min(self.capacity, self.tokens + delta * self.refill_rate_per_sec)
        self.last_refill = now
        if self.tokens >= cost:
            self.tokens -= cost
            return True
        return False


class RateLimiter:
    def __init__(self) -> None:
        self._buckets: Dict[str, TokenBucket] = {}

    def configure(self, key: str, capacity: int, refill_rate_per_sec: float) -> None:
        self._buckets[key] = TokenBucket(capacity=capacity, refill_rate_per_sec=refill_rate_per_sec)

    def allow(self, key: str, cost: float = 1.0) -> bool:
        bucket = self._buckets.get(key)
        if not bucket:
            return True
        return bucket.allow(cost)
