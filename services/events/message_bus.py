from __future__ import annotations

import asyncio
import threading
import time
import uuid
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple

from config.logging_config import get_logger


logger = get_logger("message_bus", extra={"service": "bus"})


@dataclass
class Message:
    topic: str
    payload: Dict[str, Any]
    correlation_id: str
    ts: float
    reply_to: Optional[str] = None


class MessageBus:
    """Thread-safe in-process pub/sub bus with request-response helper.

    - subscribe(topic, handler): register a callable(message: Message) -> Any
    - publish(topic, payload, reply_to?): fan-out delivery to all handlers
    - ask(topic, payload, timeout): request-response helper; returns first non-None

    Handlers may return a value. If using ask(), the first non-None return value
    is captured and returned to the caller.
    """

    def __init__(self) -> None:
        self._subs: Dict[str, List[Callable[[Message], Any]]] = {}
        self._lock = threading.RLock()
        self._stats = {"published": 0, "delivered": 0}

    def _ensure_topic(self, topic: str) -> None:
        if topic not in self._subs:
            self._subs[topic] = []

    def subscribe(self, topic: str, handler: Callable[[Message], Any]) -> Tuple[str, Callable[[Message], Any]]:
        with self._lock:
            self._ensure_topic(topic)
            self._subs[topic].append(handler)
            sid = f"sub-{topic}-{len(self._subs[topic])}"
            logger.info(f"Subscribed handler to topic={topic}")
            return sid, handler

    def unsubscribe(self, topic: str, handler: Callable[[Message], Any]) -> bool:
        with self._lock:
            lst = self._subs.get(topic, [])
            try:
                lst.remove(handler)
                logger.info(f"Unsubscribed handler from topic={topic}")
                return True
            except ValueError:
                return False

    def publish(self, topic: str, payload: Dict[str, Any], *, reply_to: Optional[str] = None, correlation_id: Optional[str] = None) -> List[Any]:
        msg = Message(
            topic=topic,
            payload=payload,
            correlation_id=correlation_id or payload.get("correlation_id") or str(uuid.uuid4()),
            ts=time.time(),
            reply_to=reply_to,
        )
        with self._lock:
            handlers = list(self._subs.get(topic, []))
        self._stats["published"] += 1
        results: List[Any] = []
        for h in handlers:
            try:
                res = h(msg)
                self._stats["delivered"] += 1
                results.append(res)
            except Exception as e:  # noqa: BLE001
                logger.error(f"handler error topic={topic}: {e}")
        return results

    def ask(self, topic: str, payload: Dict[str, Any], timeout: float = 10.0) -> Any:
        """Publish and wait for first non-None handler response.

        Note: This is synchronous and executes handlers in-caller-thread.
        For long-running work, use AsyncMessageBus or delegate to background workers.
        """
        res = None
        for value in self.publish(topic, payload):
            if value is not None and res is None:
                res = value
        return res

    def topics(self) -> Dict[str, int]:
        with self._lock:
            return {k: len(v) for k, v in self._subs.items()}

    def stats(self) -> Dict[str, int]:
        return dict(self._stats)


class AsyncMessageBus:
    """Asyncio-based pub/sub bus with gather-style delivery and ask support."""

    def __init__(self) -> None:
        self._subs: Dict[str, List[Callable[[Message], Any]]] = {}
        self._lock = asyncio.Lock()
        self._stats = {"published": 0, "delivered": 0}

    async def _ensure_topic(self, topic: str) -> None:
        if topic not in self._subs:
            self._subs[topic] = []

    async def subscribe(self, topic: str, handler: Callable[[Message], Any]) -> Tuple[str, Callable[[Message], Any]]:
        async with self._lock:
            await self._ensure_topic(topic)
            self._subs[topic].append(handler)
            sid = f"sub-{topic}-{len(self._subs[topic])}"
            logger.info(f"[async] Subscribed handler to topic={topic}")
            return sid, handler

    async def unsubscribe(self, topic: str, handler: Callable[[Message], Any]) -> bool:
        async with self._lock:
            if topic not in self._subs:
                return False
            try:
                self._subs[topic].remove(handler)
                logger.info(f"[async] Unsubscribed handler from topic={topic}")
                return True
            except ValueError:
                return False

    async def publish(self, topic: str, payload: Dict[str, Any], *, reply_to: Optional[str] = None, correlation_id: Optional[str] = None) -> List[Any]:
        msg = Message(
            topic=topic,
            payload=payload,
            correlation_id=correlation_id or payload.get("correlation_id") or str(uuid.uuid4()),
            ts=time.time(),
            reply_to=reply_to,
        )
        async with self._lock:
            handlers = list(self._subs.get(topic, []))
        self._stats["published"] += 1

        async def _maybe_await(h: Callable[[Message], Any]) -> Any:
            try:
                res = h(msg)
                if asyncio.iscoroutine(res):
                    res = await res  # type: ignore[assignment]
                self._stats["delivered"] += 1
                return res
            except Exception as e:  # noqa: BLE001
                logger.error(f"[async] handler error topic={topic}: {e}")
                return None

        return await asyncio.gather(*[_maybe_await(h) for h in handlers])

    async def ask(self, topic: str, payload: Dict[str, Any], timeout: float = 10.0) -> Any:
        try:
            results = await asyncio.wait_for(self.publish(topic, payload), timeout=timeout)
        except asyncio.TimeoutError:
            return None
        for value in results:
            if value is not None:
                return value
        return None

    async def topics(self) -> Dict[str, int]:
        async with self._lock:
            return {k: len(v) for k, v in self._subs.items()}

    def stats(self) -> Dict[str, int]:
        return dict(self._stats)


_GLOBAL_BUS: Optional[MessageBus] = None


def get_global_bus() -> MessageBus:
    global _GLOBAL_BUS
    if _GLOBAL_BUS is None:
        _GLOBAL_BUS = MessageBus()
    return _GLOBAL_BUS
