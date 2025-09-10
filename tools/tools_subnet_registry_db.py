"""
Subnet Registry DB Helpers

Persists subnet metadata (names, pricing, emissions) in the shared Generic DB.

Table
- subnet_registry: netuid (PK), name, price_tau_per_alpha, emission_tau, market_cap_tau, raw_json, updated_at
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional
from datetime import datetime
import json

from services.core.generic_db_service import get_generic_db_service


def _ensure_tables() -> None:
    db = get_generic_db_service()
    db.create_table(
        table="subnet_registry",
        schema={
            "netuid": "INTEGER",
            "name": "TEXT",
            "price_tau_per_alpha": "REAL",
            "emission_tau": "REAL",
            "market_cap_tau": "REAL",
            "raw_json": "TEXT",
            "updated_at": "TEXT",
        },
        primary_key=["netuid"],
        if_not_exists=True,
    )
    db.create_index("subnet_registry", ["name"], if_not_exists=True)


def upsert_subnet_rows(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Upsert parsed btcli subnet list rows into subnet_registry.

    Accepts rows with keys like Netuid/Name and normalized numeric fields.
    """
    _ensure_tables()
    db = get_generic_db_service()
    ts = datetime.utcnow().isoformat()
    to_upsert: List[Dict[str, Any]] = []
    for r in rows or []:
        if not isinstance(r, dict):
            continue
        # Support both original and normalized keys
        netuid = r.get("Netuid") if "Netuid" in r else r.get("netuid")
        name = r.get("Name") if "Name" in r else r.get("name")
        try:
            n = int(netuid) if netuid is not None else None
        except Exception:
            n = None
        if n is None:
            continue
        to_upsert.append({
            "netuid": n,
            "name": (str(name) if name is not None else None),
            "price_tau_per_alpha": _to_float(r.get("price_tau_per_alpha")),
            "emission_tau": _to_float(r.get("emission_tau")),
            "market_cap_tau": _to_float(r.get("market_cap_tau")),
            "raw_json": json.dumps(r, ensure_ascii=False),
            "updated_at": ts,
        })
    if not to_upsert:
        return {"success": True, "upserted": 0}
    res = db.upsert_rows("subnet_registry", to_upsert, key_columns=["netuid"]) or {}
    return {"success": bool(res.get("success", True)), "upserted": res.get("upserted", len(to_upsert))}


def get_subnet_registry() -> Dict[str, Any]:
    """Return all rows from subnet_registry."""
    _ensure_tables()
    db = get_generic_db_service()
    sql = "SELECT netuid, name, price_tau_per_alpha, emission_tau, market_cap_tau, updated_at FROM subnet_registry ORDER BY netuid"
    return db.query(sql) or {"success": False, "rows": []}


def get_subnet_by_netuid(netuid: int) -> Dict[str, Any]:
    _ensure_tables()
    db = get_generic_db_service()
    sql = "SELECT netuid, name, price_tau_per_alpha, emission_tau, market_cap_tau, updated_at FROM subnet_registry WHERE netuid=?"
    return db.query(sql, params=[int(netuid)]) or {"success": False, "rows": []}


def get_subnet_name_map() -> Dict[str, Any]:
    """Return { netuid: name } mapping."""
    res = get_subnet_registry()
    mapping: Dict[str, str] = {}
    for row in res.get("rows", []) or []:
        mapping[str(row.get("netuid"))] = row.get("name") or f"Subnet {row.get('netuid')}"
    return {"success": True, "mapping": mapping, "count": len(mapping)}


def _to_float(x: Any) -> Optional[float]:
    try:
        if x is None:
            return None
        return float(x)
    except Exception:
        try:
            s = str(x).strip().replace(',', '')
            return float(s)
        except Exception:
            return None

