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

try:
    from services.core.generic_db_service import get_generic_db_service
except Exception:
    # Ensure repo root is on sys.path and retry import
    try:
        import sys
        from pathlib import Path
        root = str(Path(__file__).resolve().parents[1])
        if root not in sys.path:
            sys.path.insert(0, root)
        # Evict any shadowed module loaded from elsewhere
        modname = 'services.core.generic_db_service'
        if modname in sys.modules:
            del sys.modules[modname]
        from services.core.generic_db_service import get_generic_db_service  # type: ignore
    except Exception as _e:  # pragma: no cover
        raise
from tools.tools_subnet import fetch_subnets_live as _fetch_subnets_live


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


def upsert_subnet_rows(rows: List[Dict[str, Any]], *, export_csv: bool = False, csv_path: Optional[str] = None) -> Dict[str, Any]:
    """Upsert subnet metadata rows into the `subnet_registry` table.

    Args:
        rows: List of dicts with at least `netuid`/`Netuid` and optional `name`,
              `price_tau_per_alpha`, `emission_tau`, `market_cap_tau`.
        export_csv: If True, also write a compact CSV snapshot to `data/subnet_registry.csv`.
        csv_path: Optional explicit CSV path to write instead of default.

    Returns:
        Dict with `success`, `upserted`, and optional `csv_path` on success.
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
    out = {"success": bool(res.get("success", True)), "upserted": res.get("upserted", len(to_upsert))}
    # Optional CSV export
    try:
        if export_csv or csv_path:
            import os
            import csv
            dest = csv_path or os.path.join("data", "subnet_registry.csv")
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            with open(dest, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=["netuid","name","price_tau_per_alpha","emission_tau","market_cap_tau","updated_at"])
                w.writeheader()
                for r in to_upsert:
                    w.writerow({k: r.get(k) for k in w.fieldnames})
            out["csv_path"] = dest
    except Exception:
        pass
    return out


def get_subnet_registry() -> Dict[str, Any]:
    """Fetch all rows from `subnet_registry` ordered by `netuid`.

    Returns:
        Dict with `success` (bool) and `rows` (list of records).
    """
    _ensure_tables()
    db = get_generic_db_service()
    sql = "SELECT netuid, name, price_tau_per_alpha, emission_tau, market_cap_tau, updated_at FROM subnet_registry ORDER BY netuid"
    return db.query(sql) or {"success": False, "rows": []}


def get_subnet_by_netuid(netuid: int) -> Dict[str, Any]:
    """Fetch a single subnet record by `netuid` from `subnet_registry`.

    Args:
        netuid: Subnet id to look up.

    Returns:
        Dict with `success` (bool) and `rows` (list with 0 or 1 record).
    """
    _ensure_tables()
    db = get_generic_db_service()
    sql = "SELECT netuid, name, price_tau_per_alpha, emission_tau, market_cap_tau, updated_at FROM subnet_registry WHERE netuid=?"
    return db.query(sql, params=[int(netuid)]) or {"success": False, "rows": []}


def get_subnet_name_map() -> Dict[str, Any]:
    """Return a { netuid: name } mapping derived from `subnet_registry`.

    Returns:
        Dict with `success` (bool), `mapping` (dict[str,str]) and `count`.
    """
    res = get_subnet_registry()
    mapping: Dict[str, str] = {}
    for row in res.get("rows", []) or []:
        mapping[str(row.get("netuid"))] = row.get("name") or f"Subnet {row.get('netuid')}"
    return {"success": True, "mapping": mapping, "count": len(mapping)}


def refresh_subnet_registry_from_live(export_csv: bool = False) -> Dict[str, Any]:
    """Fetch live subnet data and upsert into the registry table.

    Uses tools_subnet.fetch_subnets_live() normalized rows and writes them into
    `subnet_registry`. Optionally exports a compact CSV snapshot.

    Args:
        export_csv: Whether to also write `data/subnet_registry.csv`.

    Returns:
        Dict with `success` and `upserted` row count.
    """
    try:
        rows = _fetch_subnets_live.invoke({}) if hasattr(_fetch_subnets_live, 'invoke') else _fetch_subnets_live()
    except Exception as e:
        return {"success": False, "error": str(e)}
    return upsert_subnet_rows(rows, export_csv=export_csv)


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
