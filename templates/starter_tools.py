"""
Starter Tools

Drop-in example tools for a brand-new LangChain/LangGraph agent project.
These demonstrate simple math, health checks, and HTTP JSON fetches.

Usage:
- Import in your agent and include in the bound tool list
- Extend with your domain-specific tools following the same pattern
"""

from __future__ import annotations

import os
from typing import Any, Dict, Optional

try:
    from langchain_core.tools import tool
except Exception:  # pragma: no cover - allow import even if LC not installed yet
    def tool(fn=None, **kwargs):  # type: ignore[misc]
        if fn is None:
            def wrapper(f):
                return f
            return wrapper
        return fn


@tool
def ping_tool(message: str = "") -> Dict[str, Any]:
    """Quick connectivity test. Returns a tiny payload and echo message."""
    return {"success": True, "message": message or "pong", "service": "starter"}


@tool
def add_numbers(a: float, b: float) -> Dict[str, Any]:
    """Add two numbers and return the sum as {success, a, b, sum}."""
    try:
        x = float(a)
        y = float(b)
        return {"success": True, "a": x, "b": y, "sum": x + y}
    except Exception as e:
        return {"success": False, "error": str(e)}


@tool
def http_get_json(path: str, base_url: Optional[str] = None, timeout: float = 10.0) -> Dict[str, Any]:
    """Fetch JSON via HTTP GET from BASE_URL + path. Env: STARTER_BASE_URL."""
    import requests
    base = base_url or os.getenv("STARTER_BASE_URL", "http://127.0.0.1:5001")
    url = f"{base.rstrip('/')}/{path.lstrip('/')}"
    try:
        r = requests.get(url, timeout=timeout)
        return {
            "success": r.ok,
            "status": r.status_code,
            "url": url,
            "json": (r.json() if r.headers.get("content-type", "").startswith("application/json") else None),
            "text": (None if r.headers.get("content-type", "").startswith("application/json") else r.text),
        }
    except Exception as e:
        return {"success": False, "url": url, "error": str(e)}


__all__ = ["ping_tool", "add_numbers", "http_get_json"]

