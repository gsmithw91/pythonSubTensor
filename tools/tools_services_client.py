#!/usr/bin/env python3
"""
Service Client Helpers

Lightweight HTTP client to invoke backend service endpoints from agents.
Primarily used for OHLC minute service control and backfills.

Env vars:
- BACKEND_BASE_URL (default http://127.0.0.1:5001)
"""

from __future__ import annotations

import os
import json
from typing import Any, Dict, List, Optional

import requests

# Optional LangChain tool decorator support
try:
    from langchain_core.tools import tool as _lc_tool
except Exception:  # pragma: no cover - optional
    def _lc_tool(fn=None, **kwargs):  # type: ignore
        if fn is None:
            def wrapper(f):
                return f
            return wrapper
        return fn

try:
    from tools.config_utils import load_cfg, get_str
    _cfg = load_cfg()
    DEFAULT_BASE = get_str(_cfg, "urls.backend_base_url", env_name="BACKEND_BASE_URL", default="http://127.0.0.1:5001")
except Exception:
    DEFAULT_BASE = os.getenv("BACKEND_BASE_URL", "http://127.0.0.1:5001")


def _url(path: str, base_url: Optional[str] = None) -> str:
    base = (base_url or DEFAULT_BASE).rstrip("/")
    path = path if path.startswith("/") else f"/{path}"
    return f"{base}{path}"


def discord_send_file(path: str, channel_id: Optional[int] = None, base_url: Optional[str] = None, timeout: float = 30.0) -> Dict[str, Any]:
    """Ask backend Discord service to send a file from data/ to the default or specified channel.

    Path must be under data/ (e.g., 'analysis_ready/combined_subnets.csv' or 'combined/subnets_82_94.csv').
    """
    payload: Dict[str, Any] = {"path": str(path)}
    if channel_id is not None:
        payload["channel_id"] = int(channel_id)
    r = requests.post(_url("/api/services/discord/send-file", base_url), json=payload, timeout=timeout)
    r.raise_for_status()
    return r.json()


def discord_send_message(message: str, channel_id: Optional[int] = None, base_url: Optional[str] = None, timeout: float = 30.0) -> Dict[str, Any]:
    """Ask backend Discord service to send a plain text message to the default or specified channel."""
    payload: Dict[str, Any] = {"message": str(message)}
    if channel_id is not None:
        payload["channel_id"] = int(channel_id)
    r = requests.post(_url("/api/services/discord/send-message", base_url), json=payload, timeout=timeout)
    r.raise_for_status()
    return r.json()


def run_ohlc_now(base_url: Optional[str] = None, timeout: float = 60.0) -> Dict[str, Any]:
    """Trigger an immediate OHLC cycle using current service configuration."""
    r = requests.post(_url("/api/services/ohlc-minute/run-now", base_url), timeout=timeout)
    r.raise_for_status()
    return r.json()


def backfill_ohlc(
    *,
    hours_from_end: int,
    res: str = "1m",
    netuids: Optional[List[int]] = None,
    max_subnet_id: Optional[int] = None,
    parallelism: int = 4,
    merge_to_db: bool = True,
    snapshot: bool = True,
    db_path: Optional[str] = None,
    snapshot_dir: Optional[str] = None,
    base_url: Optional[str] = None,
    timeout: float = 600.0,
) -> Dict[str, Any]:
    """Manual OHLC backfill wrapper.

    When `netuids` is provided, fetches only those subnets; otherwise runs for all up to `max_subnet_id`.
    """
    payload: Dict[str, Any] = {
        "hours_from_end": int(hours_from_end),
        "res": str(res),
        "parallelism": int(parallelism),
        "merge_to_db": bool(merge_to_db),
        "snapshot": bool(snapshot),
    }
    if netuids is not None:
        payload["netuids"] = [int(n) for n in netuids]
    if max_subnet_id is not None:
        payload["max_subnet_id"] = int(max_subnet_id)
    if db_path is not None:
        payload["db_path"] = db_path
    if snapshot_dir is not None:
        payload["snapshot_dir"] = snapshot_dir

    r = requests.post(_url("/api/services/ohlc/backfill", base_url), json=payload, timeout=timeout)
    r.raise_for_status()
    return r.json()


# ----- LangChain Tools -----

@_lc_tool
def discord_send_file_tool(path: str) -> Dict[str, Any]:
    """Send a file from the backend's data/ folder to Discord (path relative to data/)."""
    return discord_send_file(path)

@_lc_tool
def discord_send_message_tool(message: str) -> Dict[str, Any]:
    """Send a plain text message to Discord via the backend service."""
    return discord_send_message(message)
def ohlc_run_now_tool() -> Dict[str, Any]:
    """Trigger an immediate OHLC minute service run (aligned scheduler still applies for next cycles)."""
    return run_ohlc_now()


@_lc_tool
def ohlc_backfill_tool(
    hours_from_end: int,
    res: str = "1m",
    netuids: Optional[List[int]] = None,
    max_subnet_id: Optional[int] = None,
    parallelism: int = 4,
    merge_to_db: bool = True,
    snapshot: bool = True,
) -> Dict[str, Any]:
    """Backfill subnet OHLC. Args: hours_from_end, res ('1m','5m','1h',...), optional netuids list or max_subnet_id, and merge/snapshot flags."""
    return backfill_ohlc(
        hours_from_end=hours_from_end,
        res=res,
        netuids=netuids,
        max_subnet_id=max_subnet_id,
        parallelism=parallelism,
        merge_to_db=merge_to_db,
        snapshot=snapshot,
    )


@_lc_tool
def ohlc_backfill_preset_tool(preset: str) -> Dict[str, Any]:
    """Backfill OHLC using a named preset: 'last_1h_1m', 'last_24h_1h', 'last_7d_4h', 'last_30d_1d'."""
    presets = {
        "last_1h_1m": {"hours_from_end": 1, "res": "1m"},
        "last_24h_1h": {"hours_from_end": 24, "res": "1h"},
        "last_7d_4h": {"hours_from_end": 7*24, "res": "4h"},
        "last_30d_1d": {"hours_from_end": 30*24, "res": "1d"},
    }
    if preset not in presets:
        return {"success": False, "error": f"Unknown preset '{preset}'"}
    cfg = presets[preset]
    return backfill_ohlc(hours_from_end=cfg["hours_from_end"], res=cfg["res"]) 


__all__ = [
    "run_ohlc_now",
    "backfill_ohlc",
    "discord_send_file",
    "discord_send_message",
    "discord_send_file_tool",
    "discord_send_message_tool",
    "ohlc_run_now_tool",
    "ohlc_backfill_tool",
    "ohlc_backfill_preset_tool",
    "server_health",
    "server_health_checklist",
    "server_status",
    "server_health_tool",
    "server_health_checklist_tool",
    "server_status_tool",
]

# ----- Preset discovery -----

def list_ohlc_presets(base_url: Optional[str] = None, timeout: float = 15.0) -> Dict[str, Any]:
    """List available OHLC backfill presets (names, hours_from_end, res, description)."""
    r = requests.get(_url("/api/services/ohlc/backfill/presets", base_url), timeout=timeout)
    r.raise_for_status()
    return r.json()


@_lc_tool
def ohlc_list_presets_tool() -> Dict[str, Any]:
    """List supported OHLC backfill presets for easy selection by agents."""
    return list_ohlc_presets()

# ----- Server health/status -----

def server_health(base_url: Optional[str] = None, timeout: float = 15.0) -> Dict[str, Any]:
    r = requests.get(_url("/api/health", base_url), timeout=timeout)
    r.raise_for_status()
    return r.json()


def server_health_checklist(base_url: Optional[str] = None, timeout: float = 15.0) -> Dict[str, Any]:
    r = requests.get(_url("/api/health/checklist", base_url), timeout=timeout)
    r.raise_for_status()
    return r.json()


def server_status(base_url: Optional[str] = None, timeout: float = 15.0) -> Dict[str, Any]:
    r = requests.get(_url("/api/status", base_url), timeout=timeout)
    r.raise_for_status()
    return r.json()


@_lc_tool
def server_health_tool() -> Dict[str, Any]:
    """Fetch server health summary (/api/health)."""
    return server_health()


@_lc_tool
def server_health_checklist_tool() -> Dict[str, Any]:
    """Fetch detailed health checklist (/api/health/checklist)."""
    return server_health_checklist()


@_lc_tool
def server_status_tool() -> Dict[str, Any]:
    """Fetch server status aggregate (/api/status)."""
    return server_status()
