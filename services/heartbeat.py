#!/usr/bin/env python3
"""
Lightweight heartbeat registry for background services.

Provides a simple, in-process store to track last_start and last_heartbeat
timestamps for each named service, plus whether it is enabled and the
expected interval in seconds.

This avoids invasive edits to each service loop by allowing an external
watchdog to update heartbeats periodically based on service.status().
"""

from __future__ import annotations

import threading
import time
from typing import Dict, Any

_lock = threading.RLock()
_store: Dict[str, Dict[str, Any]] = {}


def register_service(name: str, enabled: bool = True, interval_seconds: int | None = None) -> None:
    now = time.time()
    with _lock:
        rec = _store.get(name, {})
        rec.update({
            "name": name,
            "enabled": bool(enabled),
            "interval_seconds": int(interval_seconds) if interval_seconds else None,
            "last_start": rec.get("last_start", now),
            # initialize heartbeat when registering if not set
            "last_heartbeat": rec.get("last_heartbeat", None),
        })
        _store[name] = rec


def update_heartbeat(name: str) -> None:
    with _lock:
        if name not in _store:
            _store[name] = {"name": name, "enabled": True, "interval_seconds": None, "last_start": time.time()}
        _store[name]["last_heartbeat"] = time.time()


def set_interval(name: str, interval_seconds: int | None) -> None:
    with _lock:
        if name in _store:
            _store[name]["interval_seconds"] = int(interval_seconds) if interval_seconds else None


def snapshot() -> Dict[str, Any]:
    with _lock:
        # return a copy to avoid external mutation
        out = {}
        for k, v in _store.items():
            out[k] = dict(v)
        return out

