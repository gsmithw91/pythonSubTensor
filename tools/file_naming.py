"""
File naming utilities for standardized data exports.

Patterns
- Subnet OHLC: data/subnetOHLC/subnet_{netuid}_{res}_{hours}h_{ts}.csv
- Subnet Pool History: data/subnetPoolHistPaged/subnet_{netuid}_pool_history_{ts}.csv
- TAO OHLC: data/taoOHLC/tao_{period}_{hours}h_{ts}.csv (hours optional)
- TAO History: data/taoHistory/tao_history_{hours}h_{ts}.csv (hours optional)
- Combined Datasets: data/analysis_ready/{scope}_{res}_{timeframe}_{ts}.csv
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Optional


def _ts(fmt: str = "%Y%m%d_%H%M%S") -> str:
    return datetime.now(tz=timezone.utc).strftime(fmt)


def subnet_ohlc_filename(netuid: int, res: str, hours_from_end: int, ts: Optional[str] = None) -> str:
    ts = ts or _ts()
    return f"subnet_{int(netuid)}_ohlc_{res}_{int(hours_from_end)}h_{ts}.csv"


def subnet_pool_history_filename(netuid: int, ts: Optional[str] = None) -> str:
    ts = ts or _ts()
    return f"subnet_{int(netuid)}_pool_history_{ts}.csv"


def tao_ohlc_filename(period: str, hours_from_end: Optional[int] = None, ts: Optional[str] = None) -> str:
    ts = ts or _ts()
    suffix = f"_{int(hours_from_end)}h" if hours_from_end is not None else ""
    return f"tao_{period}{suffix}_{ts}.csv"


def tao_history_filename(hours_from_end: Optional[int] = None, ts: Optional[str] = None) -> str:
    ts = ts or _ts()
    suffix = f"_{int(hours_from_end)}h" if hours_from_end is not None else ""
    return f"tao_history{suffix}_{ts}.csv"


def combined_dataset_filename(scope: str, res: str, timeframe: str, ts: Optional[str] = None) -> str:
    ts = ts or _ts()
    scope_norm = (scope or "all").strip().replace(" ", "_")
    res_norm = (res or "1m").strip()
    tf_norm = (timeframe or "1h").strip()
    return f"{scope_norm}_{res_norm}_{tf_norm}_{ts}.csv"


def combined_subnets_filename(subnet_ids: list[int], res: Optional[str] = None, timeframe: Optional[str] = None, ts: Optional[str] = None) -> str:
    ts = ts or _ts()
    ids_part = "_".join(str(int(n)) for n in sorted(set(subnet_ids)))[:80]
    res_norm = (res or "var").strip()
    tf_norm = (timeframe or "mix").strip()
    return f"subnets_{ids_part}_{res_norm}_{tf_norm}_{ts}.csv"


def under_data(*parts: str) -> str:
    return str(Path("data").joinpath(*parts))


def subnet_ohlc_path(filename: str) -> str:
    return under_data("subnetOHLC", filename)


def subnet_pool_history_path(filename: str) -> str:
    return under_data("subnetPoolHistPaged", filename)


def tao_ohlc_path(filename: str) -> str:
    return under_data("taoOHLC", filename)


def tao_history_path(filename: str) -> str:
    return under_data("taoHistory", filename)


def combined_dataset_path(filename: str) -> str:
    return under_data("analysis_ready", filename)
