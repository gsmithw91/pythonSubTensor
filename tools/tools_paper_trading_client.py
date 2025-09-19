#!/usr/bin/env python3
from __future__ import annotations

"""
Paper Trading Client Tools

LangChain-compatible tools for interacting with backend paper trading endpoints.
All functions require a `user_id` to isolate state per Discord user.
"""

import os
from typing import Any, Dict, List, Optional
import requests

try:
    from langchain_core.tools import tool as _lc_tool
except Exception:  # pragma: no cover
    def _lc_tool(fn=None, **kwargs):
        if fn is None:
            def wrapper(f):
                return f
            return wrapper
        return fn

def _base() -> str:
    return (os.getenv("BACKEND_BASE_URL") or "http://127.0.0.1:5001").rstrip('/')

def _get(path: str, timeout: float = 20.0) -> Dict[str, Any]:
    r = requests.get(f"{_base()}{path}", timeout=timeout)
    r.raise_for_status()
    return r.json()

def _post(path: str, payload: Dict[str, Any], timeout: float = 30.0) -> Dict[str, Any]:
    r = requests.post(f"{_base()}{path}", json=payload, timeout=timeout)
    r.raise_for_status()
    return r.json()


@_lc_tool
def paper_get_or_create_wallet(user_id: str, name: str = "") -> Dict[str, Any]:
    """Ensure a paper wallet exists for this user. Returns {success,wallet:{...}}."""
    try:
        res = _get(f"/api/paper/wallets/by-user/{user_id}")
        if res.get("success"):
            return res
    except Exception:
        pass
    # Create new wallet
    out = _post("/api/paper/wallets", {"user_id": str(user_id), "name": name or None, "initial_usd": 0.0, "initial_tao": 0.0})
    if out.get("success"):
        wid = out.get("wallet_id")
        return _get(f"/api/paper/wallets/{wid}")
    return out


@_lc_tool
def paper_portfolio(user_id: str) -> Dict[str, Any]:
    """Get the portfolio for the user's latest paper wallet."""
    look = _get(f"/api/paper/wallets/by-user/{user_id}")
    if not look.get("success"):
        return {"success": False, "error": "no_wallet"}
    wid = int((look.get("wallet") or {}).get("id") or 0)
    return _get(f"/api/paper/wallets/{wid}")


@_lc_tool
def paper_trade(user_id: str, asset_type: str, side: str, asset_id: Optional[int] = None, qty: Optional[float] = None, usd_amount: Optional[float] = None, tao_amount: Optional[float] = None) -> Dict[str, Any]:
    """Execute a paper trade for the user's latest wallet. asset_type: TAO|SUBNET; side: buy|sell."""
    look = _get(f"/api/paper/wallets/by-user/{user_id}")
    if not look.get("success"):
        return {"success": False, "error": "no_wallet"}
    wid = int((look.get("wallet") or {}).get("id") or 0)
    payload: Dict[str, Any] = {
        "wallet_id": wid,
        "asset_type": asset_type,
        "side": side,
    }
    if asset_id is not None:
        payload["asset_id"] = int(asset_id)
    if qty is not None:
        payload["qty"] = float(qty)
    if usd_amount is not None:
        payload["usd_amount"] = float(usd_amount)
    if tao_amount is not None:
        payload["tao_amount"] = float(tao_amount)
    return _post("/api/paper/trade", payload)


@_lc_tool
def paper_simulate(user_id: str, netuids: List[int], start_unix: int, end_unix: int, weights: Optional[List[float]] = None) -> Dict[str, Any]:
    """Run a buy-hold simulation over a time window for the user's latest wallet."""
    look = _get(f"/api/paper/wallets/by-user/{user_id}")
    if not look.get("success"):
        return {"success": False, "error": "no_wallet"}
    wid = int((look.get("wallet") or {}).get("id") or 0)
    payload: Dict[str, Any] = {
        "wallet_id": wid,
        "netuids": [int(n) for n in netuids or []],
        "start_unix": int(start_unix),
        "end_unix": int(end_unix),
    }
    if weights:
        payload["weights"] = [float(w) for w in weights]
    return _post("/api/paper/simulate", payload)


__all__ = [
    "paper_get_or_create_wallet",
    "paper_portfolio",
    "paper_trade",
    "paper_simulate",
]

