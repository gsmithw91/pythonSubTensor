#!/usr/bin/env python3
"""Runtime configuration helpers.

The configuration settings package was previously corrupted.  This replacement
keeps the API intentionally small—call :func:`load_runtime_settings` to obtain a
merged dictionary of environment-driven options.  Additional helpers can be
expanded as the broader configuration story is revisited.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Dict, Optional

from config.logging_config import get_logger

logger = get_logger("config.settings", extra={"service": "config"})

DEFAULT_PATH = Path(os.getenv("RUNTIME_SETTINGS_PATH", "config/settings/runtime.json"))


def _load_file(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except Exception as exc:  # pragma: no cover - defensive logging
        logger.warning("Failed to load runtime settings file", extra={"path": str(path), "error": str(exc)})
        return {}


def load_runtime_settings(path: Optional[Path] = None) -> Dict[str, Any]:
    """Return runtime settings overriding file values with environment vars."""

    payload = _load_file(path or DEFAULT_PATH)
    for key, value in os.environ.items():
        if not key.startswith("SETTINGS_"):
            continue
        payload[key[len("SETTINGS_"):].lower()] = value
    logger.info("Runtime settings loaded", extra={"source": str(path or DEFAULT_PATH), "keys": list(payload.keys())})
    return payload


__all__ = ["load_runtime_settings", "DEFAULT_PATH"]
