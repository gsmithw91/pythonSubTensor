from __future__ import annotations

import os
import time
import csv
from typing import List, Dict, Any, Optional, Tuple

from config.config import HEADER, TAO_LIVE_URL, TAO_HISTORY_URL, TAO_OHLC_URL
from utils import (
    to_iso,
    _to_float,
    _ensure_parent_dir,
    _extract_list,
    _extract_obj,
    _paged_history_fetch,
    _API_PAGE_CAP,
    _get_with_backoff,
)
from logs.logger import log_data_export, log_api_call
from config.logging_config import get_logger
data_export_logger = get_logger("data_export", extra={"service":"data_export"})

# ---------------------------
# Low-level fetchers (keep)
# ---------------------------

def fetch_TAO_live(asset: str = "tao") -> Dict[str, Any]:
    """Current TAO price/stats (single record)."""
    start_time = time.time()
    data_export_logger.info(f"Starting fetch_TAO_live() API call for asset: {asset}")
    
    try:
        r = _get_with_backoff(TAO_LIVE_URL, headers=HEADER, params={"asset": asset}, timeout=20)
        r.raise_for_status()
        row = _extract_obj(r.json())
        
        duration = time.time() - start_time
        log_api_call(
            endpoint="tao_live",
            params={"asset": asset},
            response_size=len(str(r.content)),
            duration=duration,
            success=True
        )
        
        if not row:
            raise ValueError("TAO price endpoint returned an empty object.")
        
        data_export_logger.info(f"Successfully fetched TAO live data for {asset}")
        return row
    except Exception as e:
        duration = time.time() - start_time
        log_api_call(
            endpoint="tao_live",
            params={"asset": asset},
            response_size=0,
            duration=duration,
            success=False,
            error=str(e)
        )
        raise

def fetch_TAO_history(
    timestamp_start: Optional[int] = None,
    timestamp_end: Optional[int] = None,
    page: int = 1,
    limit: int = 200,
    order: Optional[str] = None,
    asset: str = "tao",
) -> List[Dict[str, Any]]:
    """
    Historical TAO price + stats (page/limit). For long ranges, prefer the
    CSV writer (below) which auto-paginates when needed.
    """
    params: Dict[str, Any] = {"asset": asset, "page": int(page), "limit": int(limit)}
    if timestamp_start is not None:
        params["timestamp_start"] = int(timestamp_start)
    if timestamp_end is not None:
        params["timestamp_end"] = int(timestamp_end)
    if order:
        params["order"] = order
    r = _get_with_backoff(TAO_HISTORY_URL, headers=HEADER, params=params, timeout=30)
    r.raise_for_status()
    return _extract_list(r.json())

def fetch_TAO_ohlc(
    period: str = "1d",  # one of {"1h","1d","1m"}
    timestamp_start: Optional[int] = None,
    timestamp_end: Optional[int] = None,
    page: int = 1,
    limit: int = 200,
    asset: str = "tao",
) -> List[Dict[str, Any]]:
    """
    TAO OHLC candles (page/limit). For long ranges, prefer the CSV writer
    which auto-paginates when limit > API cap.
    """
    if period not in ("1h", "1d", "1m"):
        raise ValueError("period must be one of: '1h', '1d', '1m'")

    params: Dict[str, Any] = {
        "asset": asset,
        "period": period,
        "page": int(page),
        "limit": int(limit),
    }
    if timestamp_start is not None:
        params["timestamp_start"] = int(timestamp_start)
    if timestamp_end is not None:
        params["timestamp_end"] = int(timestamp_end)

    r = _get_with_backoff(TAO_OHLC_URL, headers=HEADER, params=params, timeout=30)
    r.raise_for_status()
    return _extract_list(r.json())

# ---------------------------
# Normalizers (keep)
# ---------------------------

def normalize_tao_history_row(row: Dict[str, Any]) -> Dict[str, Any]:
    """Cast numeric strings to float and standardize time fields."""
    return {
        "timestamp_iso": row.get("last_updated"),
        "name": row.get("name"),
        "symbol": row.get("symbol"),
        "slug": row.get("slug"),
        "price_usd": _to_float(row.get("price")),
        "volume_24h_usd": _to_float(row.get("volume_24h")),
        "market_cap_usd": _to_float(row.get("market_cap")),
        "circulating_supply": _to_float(row.get("circulating_supply")),
        "max_supply": _to_float(row.get("max_supply")),
        "total_supply": _to_float(row.get("total_supply")),
        "pct_change_1h": _to_float(row.get("percent_change_1h")),
        "pct_change_24h": _to_float(row.get("percent_change_24h")),
        "pct_change_7d": _to_float(row.get("percent_change_7d")),
        "pct_change_30d": _to_float(row.get("percent_change_30d")),
        "pct_change_60d": _to_float(row.get("percent_change_60d")),
        "pct_change_90d": _to_float(row.get("percent_change_90d")),
        "market_cap_dominance": _to_float(row.get("market_cap_dominance")),
        "fully_diluted_market_cap": _to_float(row.get("fully_diluted_market_cap")),
        "_created_at": row.get("created_at"),
        "_updated_at": row.get("updated_at"),
        "_fetched_at": to_iso(int(time.time())),
    }

def normalize_tao_ohlc_row(row: Dict[str, Any]) -> Dict[str, Any]:
    """Normalize one TAO OHLC candle row."""
    return {
        "period": row.get("period"),
        "timestamp_iso": row.get("timestamp"),
        "asset": row.get("asset"),
        "open": _to_float(row.get("open")),
        "high": _to_float(row.get("high")),
        "low": _to_float(row.get("low")),
        "close": _to_float(row.get("close")),
        "volume_24h_usd": _to_float(row.get("volume_24h")),
        "_fetched_at": to_iso(int(time.time())),
    }

# ---------------------------
# CSV helpers (one place)
# ---------------------------

def _write_csv(rows: List[Dict[str, Any]], path: str) -> int:
    _ensure_parent_dir(path)
    if not rows:
        open(path, "w").close()
        print(f"Wrote 0 rows to {path}")
        return 0
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"Wrote {len(rows)} rows to {path}")
    return len(rows)

# ---------------------------
# High-level writers (keep)
# ---------------------------

def fetch_TAO_history_to_csv(
    path: str,
    hours_from_end: Optional[int] = None,
    end_unix: Optional[int] = None,
    page: int = 1,   # kept for back-compat when limit <= API cap
    limit: int = 200,
    order: Optional[str] = None,
) -> int:
    """
    Pull TAO history (price + stats). If you set limit > _API_PAGE_CAP or provide
    a time window, this will auto-paginate via _paged_history_fetch.
    """
    data_export_logger.info(f"Starting fetch_TAO_history_to_csv() - saving to {path}")
    
    try:
        if limit <= _API_PAGE_CAP and hours_from_end is None:
            raw = fetch_TAO_history(page=page, limit=limit, order=order)
        else:
            end = int(end_unix or time.time())
            start = end - int(hours_from_end or 0) * 3600 if hours_from_end is not None else None
            raw = _paged_history_fetch(
                hours_from_end=hours_from_end,
                end_unix=end_unix,
                order=order,
                limit=limit,
                fetch_fn=fetch_TAO_history,
                extra_kwargs={"timestamp_start": start, "timestamp_end": end} if start is not None else {},
            )

        rows = [normalize_tao_history_row(r) for r in raw]
        rows.sort(key=lambda r: (r.get("timestamp_iso") or ""))
        full = os.path.join("data", "taoHistory", path)
        rows_written = _write_csv(rows, full)
        
        log_data_export(
            operation="fetch_TAO_history_to_csv",
            data_type="tao_history",
            file_path=full,
            rows_written=rows_written,
            params={
                "hours_from_end": hours_from_end,
                "end_unix": end_unix,
                "page": page,
                "limit": limit,
                "order": order
            },
            success=True
        )
        
        return rows_written
    except Exception as e:
        log_data_export(
            operation="fetch_TAO_history_to_csv",
            data_type="tao_history",
            file_path=path,
            rows_written=0,
            params={"hours_from_end": hours_from_end, "limit": limit},
            success=False,
            error=str(e)
        )
        raise

def fetch_TAO_ohlc_to_csv(
    path: str,
    period: str = "1d",   # "1h" | "1d" | "1m"
    hours_from_end: Optional[int] = None,
    end_unix: Optional[int] = None,
    page: int = 1,        # kept for back-compat when limit <= API cap
    limit: int = 200,
) -> int:
    """
    Pull TAO OHLC candles and write to CSV. Auto-paginates when you either
    set limit > _API_PAGE_CAP or pass a time window.
    """
    data_export_logger.info(f"Starting fetch_TAO_ohlc_to_csv() - period {period} to {path}")
    
    try:
        if limit <= _API_PAGE_CAP and hours_from_end is None:
            raw = fetch_TAO_ohlc(period=period, page=page, limit=limit)
        else:
            end = int(end_unix or time.time())
            start = end - int(hours_from_end or 0) * 3600 if hours_from_end is not None else None
            raw = _paged_history_fetch(
                hours_from_end=hours_from_end,
                end_unix=end_unix,
                order=None,
                limit=limit,
                fetch_fn=fetch_TAO_ohlc,
                extra_kwargs={"period": period, "timestamp_start": start, "timestamp_end": end} if start is not None else {"period": period},
            )

        rows = [normalize_tao_ohlc_row(r) for r in raw]
        rows.sort(key=lambda r: (r.get("timestamp_iso") or ""))
        full = os.path.join("data", "taoOHLC", path)
        rows_written = _write_csv(rows, full)
        
        log_data_export(
            operation="fetch_TAO_ohlc_to_csv",
            data_type="tao_ohlc",
            file_path=full,
            rows_written=rows_written,
            params={
                "period": period,
                "hours_from_end": hours_from_end,
                "end_unix": end_unix,
                "page": page,
                "limit": limit
            },
            success=True
        )
        
        return rows_written
    except Exception as e:
        log_data_export(
            operation="fetch_TAO_ohlc_to_csv",
            data_type="tao_ohlc",
            file_path=path,
            rows_written=0,
            params={"period": period, "hours_from_end": hours_from_end},
            success=False,
            error=str(e)
        )
        raise
