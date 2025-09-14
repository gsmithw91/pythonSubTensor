#!/usr/bin/env python3
from __future__ import annotations

"""
Lightweight helpers for tools to read YAML-first configuration with env fallback.
"""

from typing import Any, Dict, Optional


def load_cfg() -> Dict[str, Any]:
    try:
        from config.loader import load_config
        return load_config()
    except Exception:
        return {}


def get_cfg_path(cfg: Dict[str, Any], path: str, default: Any = None) -> Any:
    cur: Any = cfg
    try:
        for part in path.split('.'):
            if not isinstance(cur, dict) or part not in cur:
                return default
            cur = cur[part]
        return cur if cur is not None else default
    except Exception:
        return default


def get_str(cfg: Dict[str, Any], path: str, env_name: Optional[str] = None, default: str = "") -> str:
    import os
    val = get_cfg_path(cfg, path, None)
    if val is None and env_name:
        val = os.getenv(env_name)
    return str(val) if val is not None else default


def get_bool(cfg: Dict[str, Any], path: str, env_name: Optional[str] = None, default: bool = False) -> bool:
    import os
    val = get_cfg_path(cfg, path, None)
    if val is None and env_name is not None:
        raw = os.getenv(env_name)
        if raw is not None:
            val = raw
    if isinstance(val, bool):
        return val
    if isinstance(val, (int, float)):
        return bool(val)
    if isinstance(val, str):
        return val.lower() in ("1","true","yes","on")
    return default


def get_int(cfg: Dict[str, Any], path: str, env_name: Optional[str] = None, default: int = 0) -> int:
    import os
    val = get_cfg_path(cfg, path, None)
    if val is None and env_name:
        raw = os.getenv(env_name)
        if raw is not None:
            val = raw
    try:
        if val is None:
            return default
        if isinstance(val, (int,)):
            return int(val)
        if isinstance(val, float):
            return int(val)
        s = str(val).strip()
        if s == "":
            return default
        return int(float(s))
    except Exception:
        return default

