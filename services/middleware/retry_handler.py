from __future__ import annotations

import asyncio
from typing import Awaitable, Callable, TypeVar

T = TypeVar("T")


async def retry(
    func: Callable[..., Awaitable[T]],
    *args,
    retries: int = 3,
    delay: float = 0.5,
    backoff: float = 2.0,
    **kwargs,
) -> T:
    """Exponential backoff retry helper for async callables."""
    attempt = 0
    current_delay = float(delay)
    while True:
        try:
            return await func(*args, **kwargs)
        except Exception:
            attempt += 1
            if attempt > retries:
                raise
            await asyncio.sleep(current_delay)
            current_delay *= backoff
