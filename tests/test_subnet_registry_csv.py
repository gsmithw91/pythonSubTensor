import os
import sys
from pathlib import Path

# Ensure project root on path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


def test_subnet_registry_upsert_csv_toggle(tmp_path):
    from tools.tools_subnet_registry_db import upsert_subnet_rows, get_subnet_registry

    rows = [
        {"netuid": 10, "name": "Alpha", "price_tau_per_alpha": 1.23, "emission_tau": 2.34, "market_cap_tau": 345.6},
        {"Netuid": 11, "Name": "Beta", "price_tau_per_alpha": 0.5, "emission_tau": 1.0, "market_cap_tau": 100.0},
    ]

    # Default: CSV off
    res1 = upsert_subnet_rows(rows, export_csv=False)
    assert res1["success"] is True
    assert res1.get("csv_path") is None

    # Explicit CSV on with custom path
    csv_dest = tmp_path / "subs.csv"
    res2 = upsert_subnet_rows(rows, export_csv=True, csv_path=str(csv_dest))
    assert res2["success"] is True
    assert res2.get("csv_path") == str(csv_dest)
    assert csv_dest.exists()

    # And DB has both rows
    q = get_subnet_registry()
    assert q.get("success") is True
    names = {r["name"] for r in q.get("rows", [])}
    assert {"Alpha", "Beta"}.issubset(names)

