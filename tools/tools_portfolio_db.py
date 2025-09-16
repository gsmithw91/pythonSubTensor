"""
Portfolio DB Helpers

Lightweight helpers to persist active positions and trade history
using the shared GenericDBService (SQLite, default: data/system.db).

Tables
- portfolio_positions_active: current positions per wallet/netuid/hotkey
- trade_history: append-only log of staking operations
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from datetime import datetime

from services.core.generic_db_service import get_generic_db_service


def _ensure_tables() -> None:
    db = get_generic_db_service()
    # Active positions (upsertable)
    db.create_table(
        table="portfolio_positions_active",
        schema={
            "wallet_name": "TEXT",
            "netuid": "INTEGER",
            "hotkey": "TEXT",
            "tao_value": "REAL",
            "alpha_amount": "REAL",
            "percentage": "REAL",
            "updated_at": "TEXT",
        },
        primary_key=["wallet_name", "netuid", "hotkey"],
        if_not_exists=True,
    )
    db.create_index("portfolio_positions_active", ["wallet_name"], if_not_exists=True)

    # Trade history (append-only)
    db.create_table(
        table="trade_history",
        schema={
            "id": "INTEGER PRIMARY KEY AUTOINCREMENT",
            "ts": "TEXT",
            "wallet_name": "TEXT",
            "action": "TEXT",  # stake_add|stake_remove|stake_move|stake_transfer
            "netuid_from": "INTEGER",
            "netuid_to": "INTEGER",
            "hotkey_from": "TEXT",
            "hotkey_to": "TEXT",
            "amount": "TEXT",   # free text (may be TAO or alpha)
            "unit": "TEXT",     # TAO|ALPHA|UNKNOWN
            "status": "TEXT",   # success|failed
            "tx_id": "TEXT",
            "stdout": "TEXT",
            "stderr": "TEXT",
        },
        if_not_exists=True,
    )
    db.create_index("trade_history", ["wallet_name", "ts"], if_not_exists=True)


def save_active_positions(wallet_name: str, positions: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Upsert active positions for a wallet.

    positions items accept keys: netuid, hotkey, tao_value, alpha_amount, percentage
    Missing numeric values default to 0.
    """
    _ensure_tables()
    db = get_generic_db_service()
    ts = datetime.utcnow().isoformat()
    rows = []
    for p in positions or []:
        rows.append({
            "wallet_name": wallet_name or "default",
            "netuid": int(p.get("netuid") or p.get("subnet_id") or 0),
            "hotkey": (p.get("hotkey") or "").strip(),
            "tao_value": float(p.get("tao_value") or p.get("stake_amount") or 0.0),
            "alpha_amount": float(p.get("alpha_amount") or 0.0),
            "percentage": float(p.get("percentage") or 0.0),
            "updated_at": ts,
        })
    if not rows:
        return {"success": True, "upserted": 0}
    res = db.upsert_rows("portfolio_positions_active", rows, key_columns=["wallet_name", "netuid", "hotkey"]) or {}
    return {"success": bool(res.get("success", True)), "upserted": res.get("upserted", len(rows))}


def log_trade(
    *,
    wallet_name: Optional[str],
    action: str,
    status: str,
    netuid_from: Optional[int] = None,
    netuid_to: Optional[int] = None,
    hotkey_from: Optional[str] = None,
    hotkey_to: Optional[str] = None,
    amount: Optional[str] = None,
    unit: Optional[str] = None,
    tx_id: Optional[str] = None,
    stdout: Optional[str] = None,
    stderr: Optional[str] = None,
) -> None:
    """Append a trade entry to trade_history."""
    _ensure_tables()
    db = get_generic_db_service()
    row = {
        "ts": datetime.utcnow().isoformat(),
        "wallet_name": wallet_name or "default",
        "action": action,
        "netuid_from": int(netuid_from) if netuid_from is not None else None,
        "netuid_to": int(netuid_to) if netuid_to is not None else None,
        "hotkey_from": (hotkey_from or "").strip() or None,
        "hotkey_to": (hotkey_to or "").strip() or None,
        "amount": str(amount) if amount is not None else None,
        "unit": unit or "UNKNOWN",
        "status": status,
        "tx_id": tx_id or None,
        "stdout": stdout or None,
        "stderr": stderr or None,
    }
    try:
        db.insert_rows("trade_history", [row])
    except Exception:
        # Non-fatal; logging handled by GenericDBService
        pass


def get_active_positions(wallet_name: Optional[str] = None) -> Dict[str, Any]:
    """Query active positions, optionally filtered by wallet."""
    _ensure_tables()
    db = get_generic_db_service()
    if wallet_name:
        sql = (
            "SELECT wallet_name, netuid, hotkey, tao_value, alpha_amount, percentage, updated_at "
            "FROM portfolio_positions_active WHERE wallet_name=? ORDER BY tao_value DESC"
        )
        res = db.query(sql, params=[wallet_name])
    else:
        sql = (
            "SELECT wallet_name, netuid, hotkey, tao_value, alpha_amount, percentage, updated_at "
            "FROM portfolio_positions_active ORDER BY wallet_name, tao_value DESC"
        )
        res = db.query(sql)
    return res or {"success": False, "rows": []}


def get_recent_trades(wallet_name: Optional[str] = None, limit: int = 50) -> Dict[str, Any]:
    """Return recent trades from trade_history."""
    _ensure_tables()
    db = get_generic_db_service()
    if wallet_name:
        sql = "SELECT * FROM trade_history WHERE wallet_name=? ORDER BY id DESC LIMIT ?"
        res = db.query(sql, params=[wallet_name, limit])
    else:
        sql = "SELECT * FROM trade_history ORDER BY id DESC LIMIT ?"
        res = db.query(sql, params=[limit])
    return res or {"success": False, "rows": []}


def get_portfolio_summary(wallet_name: Optional[str] = None) -> Dict[str, Any]:
    """Get portfolio summary with totals and statistics."""
    _ensure_tables()
    db = get_generic_db_service()
    
    try:
        # Get active positions
        if wallet_name:
            positions_sql = "SELECT * FROM portfolio_positions_active WHERE wallet_name=?"
            positions = db.query(positions_sql, params=[wallet_name])
        else:
            positions_sql = "SELECT * FROM portfolio_positions_active"
            positions = db.query(positions_sql)
        
        if not positions.get("success", False):
            return {"success": False, "error": "Failed to fetch positions"}
        
        rows = positions.get("rows", [])
        
        # Calculate summary statistics
        total_tao = sum(float(row.get("tao_value", 0)) for row in rows)
        total_alpha = sum(float(row.get("alpha_amount", 0)) for row in rows)
        position_count = len(rows)
        
        # Get unique subnets
        unique_subnets = len(set(row.get("netuid") for row in rows))
        
        # Calculate average position size
        avg_position_size = total_tao / position_count if position_count > 0 else 0
        
        # Get largest position
        largest_position = max(rows, key=lambda x: float(x.get("tao_value", 0))) if rows else None
        
        summary = {
            "success": True,
            "wallet_name": wallet_name,
            "total_tao_staked": round(total_tao, 6),
            "total_alpha_amount": round(total_alpha, 6),
            "position_count": position_count,
            "unique_subnets": unique_subnets,
            "average_position_size": round(avg_position_size, 6),
            "largest_position": {
                "netuid": largest_position.get("netuid") if largest_position else None,
                "tao_value": largest_position.get("tao_value") if largest_position else 0,
                "percentage": largest_position.get("percentage") if largest_position else 0
            } if largest_position else None,
            "positions": rows
        }
        
        return summary
        
    except Exception as e:
        return {"success": False, "error": str(e)}

