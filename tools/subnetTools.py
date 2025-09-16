# subnet_tools.py (lean)
from __future__ import annotations

import os
import time
import csv
from typing import List, Dict, Any, Optional, Tuple, Union

from config.config import SUBNET_LIVE_URL, SUBNET_UDF_URL, SUBNET_HIST_URL, HEADER
from utils import (
    to_iso,
    _ensure_parent_dir,
    _to_int,
    _to_float,
    _safe_rao_to_tao,
    _get_with_backoff,
    _extract_list,
    _extract_obj,
    _paged_before_block_fetch,
)
from logs.logger import log_data_export, log_api_call
from config.logging_config import get_logger
data_export_logger = get_logger("data_export", extra={"service":"data_export"})

# ---------------------------
# Low-level fetchers (keep)
# ---------------------------

def fetch_subnets_live() -> List[Dict[str, Any]]:
    start_time = time.time()
    data_export_logger.info("Starting fetch_subnets_live() API call")
    
    try:
        r = _get_with_backoff(SUBNET_LIVE_URL, headers=HEADER, timeout=20)
        r.raise_for_status()
        result = _extract_list(r.json())
        
        duration = time.time() - start_time
        log_api_call(
            endpoint="subnets_live",
            params={},
            response_size=len(str(r.content)),
            duration=duration,
            success=True
        )
        data_export_logger.info(f"Successfully fetched {len(result)} live subnets")
        return result
    except Exception as e:
        duration = time.time() - start_time
        log_api_call(
            endpoint="subnets_live",
            params={},
            response_size=0,
            duration=duration,
            success=False,
            error=str(e)
        )
        raise

def fetch_subnet_pool_history(
    netuid: int, limit: int = 200, before_block: Optional[int] = None
) -> List[Dict[str, Any]]:
    q: Dict[str, Any] = {"netuid": int(netuid), "limit": int(limit)}
    if before_block is not None:
        q["before_block"] = int(before_block)
    r = _get_with_backoff(SUBNET_HIST_URL, headers=HEADER, params=q, timeout=30)
    r.raise_for_status()
    return _extract_list(r.json())

def fetch_subnet_ohlc(
    netuid: int, start_unix: int, end_unix: int, res: Union[str, int] = "60"
) -> Tuple[Dict[str, Any], str]:
    if int(start_unix) >= int(end_unix):
        raise ValueError(f"'from' ({start_unix}) must be < 'to' ({end_unix})")
    symbol = f"SUB-{int(netuid)}"
    resolution = _normalize_resolution(res)
    r = _get_with_backoff(
        SUBNET_UDF_URL,
        headers=HEADER,
        params={"symbol": symbol, "from": int(start_unix), "to": int(end_unix), "resolution": resolution},
        timeout=30,
    )
    if r.status_code != 200:
        print("OHLC Error:", r.status_code, r.text)
        r.raise_for_status()
    payload = r.json()
    return (_extract_obj(payload) if isinstance(payload, dict) else payload), symbol


def _normalize_resolution(res: Union[str, int]) -> str:
    """
    Normalize human-friendly resolution tokens to TradingView UDF-compatible values.
    Accepts: '1m','5m','15m','30m','1h','4h','1d' or numeric strings/ints ('1','5','60','240').
    Returns: '1','5','15','30','60','240','D' accordingly.
    """
    if isinstance(res, int):
        return str(res)
    if isinstance(res, str):
        token = res.strip().lower()
        mapping = {
            "1m": "1",
            "5m": "5",
            "15m": "15",
            "30m": "30",
            "1h": "60",
            "4h": "240",
            "1d": "D",
        }
        if token in mapping:
            return mapping[token]
        # Pass through common numeric strings like '60','240'
        if token.isdigit():
            return token
        # Fallback: return original; server may accept
        return res
    return str(res)

# ---------------------------
# AMM math (keep)
# ---------------------------

def quote_from_reserves_stake(
    tao_in: float, T: float, A: float, fee: float = 0.0
) -> Tuple[float, float]:
    """Stake TAO → get α, constant-product reserves."""
    k = T * A
    tao_eff = tao_in * (1 - fee)
    alpha_out = A - (k / (T + tao_eff))
    alpha_expected = tao_in * (A / T) if T > 0 else 0.0
    slip_pct = ((alpha_expected - alpha_out) / alpha_expected) if alpha_expected > 0 else 0.0
    return alpha_out, slip_pct

def quote_from_reserves_unstake(
    alpha_in: float, T: float, A: float, fee: float = 0.0
) -> Tuple[float, float]:
    """Unstake α → get TAO, constant-product reserves."""
    k = T * A
    a_eff = alpha_in * (1 - fee)
    tao_out = T - (k / (A + a_eff))
    tao_expected = alpha_in * (T / A) if A > 0 else 0.0
    slip_pct = ((tao_expected - tao_out) / tao_expected) if tao_expected > 0 else 0.0
    return tao_out, slip_pct

# ---------------------------
# Normalizers (keep)
# ---------------------------

def normalize_subnet_live_row(row: Dict[str, Any]) -> Dict[str, Any]:
    ts = _to_int(row.get("timestamp"))
    return {
        "netuid": _to_int(row.get("netuid")),
        "block_number": _to_int(row.get("block_number")),
        "timestamp_unix": ts,
        "timestamp_iso": to_iso(ts) if ts is not None else None,
        "price_tao_per_alpha": _to_float(row.get("price")),
        "tao_reserve": _safe_rao_to_tao(row.get("total_tao")),
        "alpha_reserve": _safe_rao_to_tao(row.get("alpha_in_pool")),
        "_fetched_at": to_iso(int(time.time())),
    }

def normalize_subnet_hist_row(row: Dict[str, Any]) -> Dict[str, Any]:
    # API returns timestamp as ISO string, need to convert to unix timestamp
    timestamp_iso = row.get("timestamp")  # e.g., "2025-09-04T16:29:36.001Z"
    ts = None
    if timestamp_iso:
        try:
            from datetime import datetime
            dt = datetime.fromisoformat(timestamp_iso.replace('Z', '+00:00'))
            ts = int(dt.timestamp())
        except Exception:
            ts = None
    
    return {
        "netuid": _to_int(row.get("netuid")),
        "block_number": _to_int(row.get("block_number")),
        "timestamp_unix": ts,
        "timestamp_iso": timestamp_iso,
        "price_tao_per_alpha": _to_float(row.get("price")),
        "tao_reserve": _safe_rao_to_tao(row.get("total_tao")),
        "alpha_reserve": _safe_rao_to_tao(row.get("alpha_in_pool")),
        "_fetched_at": to_iso(int(time.time())),
    }

def normalize_subnet_ohlc_row(
    netuid: int, symbol: str, t: int, o: Any, h: Any, l: Any, c: Any, v: Any
) -> Dict[str, Any]:
    return {
        "netuid": int(netuid),
        "symbol": symbol,
        "timestamp_unix": int(t),
        "timestamp_iso": to_iso(int(t)),
        "open": _to_float(o),
        "high": _to_float(h),
        "low": _to_float(l),
        "close": _to_float(c),
        "volume": _to_float(v),
        "_fetched_at": to_iso(int(time.time())),
    }

# ---------------------------
# High-level utilities (keep)
# ---------------------------

def fetch_subnet_ohlc_windowed(
    netuid: int,
    start_unix: int,
    end_unix: int,
    res: Union[str, int] = "60",
    window_seconds: int = 7 * 24 * 3600,
) -> Dict[str, Any]:
    """Walks the time range in windows and merges UDF payloads."""
    merged: Dict[str, Any] = {"s": "ok", "t": [], "o": [], "h": [], "l": [], "c": [], "v": []}
    cursor = int(start_unix)
    while cursor < end_unix:
        window_end = min(end_unix, cursor + window_seconds)
        part, _ = fetch_subnet_ohlc(netuid, cursor, window_end, res=res)
        status = part.get("s")
        if status == "ok":
            for k in ("t", "o", "h", "l", "c", "v"):
                merged[k].extend(part.get(k, []))
        # 'no_data' or other statuses: just advance
        cursor = window_end
        # No fixed sleep here; the global token bucket limiter governs QPS.
    return merged

def fetch_subnet_ohlc_windowed_to_csv(
    netuid: int,
    start_unix: int,
    end_unix: int,
    res: Union[str, int] = "60",
    window_seconds: int = 7 * 24 * 3600,
    out_name: Optional[str] = None,
) -> int:
    merged = fetch_subnet_ohlc_windowed(netuid, start_unix, end_unix, res=res, window_seconds=window_seconds)
    T = merged.get("t", [])
    if not T:
        out_path = os.path.join("data", "subnetOHLC", out_name or f"subnet{int(netuid)}_ohlc_windowed.csv")
        _ensure_parent_dir(out_path)
        open(out_path, "w").close()
        print(f"[INFO] no candles for subnet {netuid} -> {out_path}")
        return 0

    O, H, L, C = merged.get("o", []), merged.get("h", []), merged.get("l", []), merged.get("c", [])
    V = merged.get("v", []) or [None] * len(T)
    rows = [normalize_subnet_ohlc_row(int(netuid), f"SUB-{int(netuid)}", T[i], O[i], H[i], L[i], C[i], V[i]) for i in range(len(T))]
    rows.sort(key=lambda r: r["timestamp_unix"])
    out = out_name or f"subnet{int(netuid)}_ohlc_windowed.csv"
    out_path = os.path.join("data", "subnetOHLC", out)
    return _write_csv(rows, out_path)

def page_pool_history_normalized(
    netuid: int,
    per_page: int = 200,
    max_pages: int = 50,
    start_before_block: Optional[int] = None,
    per_call_delay: float = 0.0,
) -> List[Dict[str, Any]]:
    """
    Pager that returns **normalized** pool history rows in-memory (no CSV).
    Use this in backtests to get reserves (T, A) around rebalance timestamps.
    """
    raw_rows = _paged_before_block_fetch(
        fetch_fn=fetch_subnet_pool_history,
        subnet_id=int(netuid),
        per_page=per_page,
        max_pages=max_pages,
        start_before_block=start_before_block,
        per_call_delay=per_call_delay,
    )
    norm = [normalize_subnet_hist_row(r) for r in raw_rows]
    norm.sort(key=lambda r: (r.get("block_number") or 0))
    return norm

def fetch_subnet_pool_history_paged_to_csv(
    subnet_id: int,
    path: str,
    per_page: int = 200,
    max_pages: int = 50,
    start_before_block: Optional[int] = None,
    per_call_delay: float = 0.0,
) -> int:
    data_export_logger.info(f"Starting fetch_subnet_pool_history_paged_to_csv() - subnet {subnet_id} to {path}")
    
    try:
        norm = page_pool_history_normalized(
            netuid=int(subnet_id),
            per_page=per_page,
            max_pages=max_pages,
            start_before_block=start_before_block,
            per_call_delay=per_call_delay,
        )
        out_path = os.path.join("data", "subnetPoolHistPaged", path)
        rows_written = _write_csv(norm, out_path)
        
        log_data_export(
            operation="fetch_subnet_pool_history_paged_to_csv",
            data_type="subnet_pool_history",
            file_path=out_path,
            rows_written=rows_written,
            params={
                "subnet_id": subnet_id,
                "per_page": per_page,
                "max_pages": max_pages,
                "start_before_block": start_before_block
            },
            success=True
        )
        
        return rows_written
    except Exception as e:
        log_data_export(
            operation="fetch_subnet_pool_history_paged_to_csv",
            data_type="subnet_pool_history",
            file_path=path,
            rows_written=0,
            params={"subnet_id": subnet_id},
            success=False,
            error=str(e)
        )
        raise

def write_subnets_live_snapshot(csv_path: str) -> int:
    """Optional: persist a live snapshot for liquidity screening."""
    data_export_logger.info(f"Starting write_subnets_live_snapshot() - saving to {csv_path}")
    
    try:
        raw_data = fetch_subnets_live()
        rows = [normalize_subnet_live_row(p) for p in raw_data]
        rows.sort(key=lambda x: (x.get("netuid") or 0))
        out = os.path.join("data", "subnetsCurrent", csv_path)
        
        rows_written = _write_csv(rows, out)
        
        log_data_export(
            operation="write_subnets_live_snapshot",
            data_type="subnets_live",
            file_path=out,
            rows_written=rows_written,
            params={"csv_path": csv_path},
            success=True
        )
        
        return rows_written
    except Exception as e:
        log_data_export(
            operation="write_subnets_live_snapshot",
            data_type="subnets_live", 
            file_path=csv_path,
            rows_written=0,
            params={"csv_path": csv_path},
            success=False,
            error=str(e)
        )
        raise

# ---------------------------
# Internal CSV helper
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
# Enhanced Multi-Subnet Backfill Functions
# ---------------------------

def fetch_multi_subnet_ohlc_backfill(
    subnet_ids: List[int],
    hours_back: int = 12,
    resolution: Union[str, int] = "15m",
    end_unix: Optional[int] = None,
    window_seconds: int = 7 * 24 * 3600,
    output_dir: str = "subnetOHLC",
    individual_files: bool = False,
    combined_file: Optional[str] = None,
    create_csv: bool = False,
) -> Dict[str, Any]:
    """
    Enhanced multi-subnet OHLC backfill function supporting:
    - Multiple subnets in a single call
    - Custom time ranges (hours_back from end_unix or current time)
    - Flexible resolutions (1m, 5m, 15m, 30m, 1h, 4h, 1d)
    - Optional CSV file creation (individual and/or combined)
    - Returns data in memory for direct use
    
    Args:
        subnet_ids: List of subnet IDs to fetch data for
        hours_back: Number of hours to go back from end_unix (default: 12)
        resolution: Time resolution - supports '1m','5m','15m','30m','1h','4h','1d' (default: '15m')
        end_unix: End timestamp (default: current time)
        window_seconds: Window size for API calls (default: 7 days)
        output_dir: Output directory under data/ (default: 'subnetOHLC')
        individual_files: Create individual CSV files per subnet (default: False)
        combined_file: Optional filename for combined data across all subnets
        create_csv: Whether to create CSV files at all (default: False)
        
    Returns:
        Dict with results summary including data, files created (if any), rows, errors
        
    Example:
        # Get 15m data for last 12 hours for subnets 15, 18, 25 (no CSV)
        result = fetch_multi_subnet_ohlc_backfill([15, 18, 25], hours_back=12, resolution="15m")
        
        # Same but with CSV files
        result = fetch_multi_subnet_ohlc_backfill([15, 18, 25], hours_back=12, resolution="15m", 
                                                 create_csv=True, individual_files=True)
    """
    data_export_logger.info(f"Starting multi-subnet OHLC backfill for subnets {subnet_ids}")
    
    end_time = int(end_unix or time.time())
    start_time = end_time - (hours_back * 3600)
    
    results = {
        "success": True,
        "subnet_results": {},
        "subnet_data": {},  # Store actual data for each subnet
        "files_created": [],
        "total_rows": 0,
        "errors": [],
        "parameters": {
            "subnet_ids": subnet_ids,
            "hours_back": hours_back,
            "resolution": resolution,
            "start_time": start_time,
            "end_time": end_time,
            "start_iso": to_iso(start_time),
            "end_iso": to_iso(end_time),
            "create_csv": create_csv
        }
    }
    
    all_rows = []  # For combined file if requested
    
    for subnet_id in subnet_ids:
        try:
            data_export_logger.info(f"Fetching OHLC data for subnet {subnet_id}")
            
            # Fetch windowed OHLC data
            merged = fetch_subnet_ohlc_windowed(
                netuid=subnet_id,
                start_unix=start_time,
                end_unix=end_time,
                res=resolution,
                window_seconds=window_seconds
            )
            
            # Process the data
            T = merged.get("t", [])
            if not T:
                results["subnet_results"][subnet_id] = {
                    "success": False,
                    "rows": 0,
                    "error": "No data available for time range"
                }
                results["errors"].append(f"Subnet {subnet_id}: No data available")
                continue
            
            # Convert to normalized rows
            O, H, L, C = merged.get("o", []), merged.get("h", []), merged.get("l", []), merged.get("c", [])
            V = merged.get("v", []) or [None] * len(T)
            
            subnet_rows = [
                normalize_subnet_ohlc_row(int(subnet_id), f"SUB-{int(subnet_id)}", T[i], O[i], H[i], L[i], C[i], V[i]) 
                for i in range(len(T))
            ]
            subnet_rows.sort(key=lambda r: r["timestamp_unix"])
            
            # Store data in results for direct access
            results["subnet_data"][subnet_id] = subnet_rows
            results["total_rows"] += len(subnet_rows)
            
            # Save individual file if CSV creation is enabled and requested
            if create_csv and individual_files:
                filename = f"subnet{subnet_id}_ohlc_{resolution}_{hours_back}h_backfill.csv"
                file_path = os.path.join("data", output_dir, filename)
                rows_written = _write_csv(subnet_rows, file_path)
                
                results["files_created"].append(file_path)
                
                log_data_export(
                    data_type="subnet_ohlc",
                    file_path=file_path,
                    rows=rows_written,
                    success=True
                )
            
            # Add to combined data if requested
            if combined_file:
                all_rows.extend(subnet_rows)
            
            results["subnet_results"][subnet_id] = {
                "success": True,
                "rows": len(subnet_rows),
                "first_timestamp": to_iso(T[0]) if T else None,
                "last_timestamp": to_iso(T[-1]) if T else None
            }
            
            data_export_logger.info(f"Successfully processed {len(subnet_rows)} rows for subnet {subnet_id}")
            
        except Exception as e:
            error_msg = f"Subnet {subnet_id}: {str(e)}"
            results["errors"].append(error_msg)
            results["subnet_results"][subnet_id] = {
                "success": False,
                "rows": 0,
                "error": str(e)
            }
            data_export_logger.error(f"Error processing subnet {subnet_id}: {e}")
    
    # Create combined file if CSV creation is enabled and requested
    if create_csv and combined_file and all_rows:
        all_rows.sort(key=lambda r: (r["timestamp_unix"], r["netuid"]))
        combined_path = os.path.join("data", output_dir, combined_file)
        combined_rows = _write_csv(all_rows, combined_path)
        
        results["files_created"].append(combined_path)
        results["combined_file"] = {
            "path": combined_path,
            "rows": combined_rows,
            "subnets": len(subnet_ids)
        }
        
        log_data_export(
            data_type="subnet_ohlc_combined",
            file_path=combined_path,
            rows=combined_rows,
            success=True
        )
    
    # Store combined data in results for direct access
    if combined_file and all_rows:
        all_rows.sort(key=lambda r: (r["timestamp_unix"], r["netuid"]))
        results["combined_data"] = all_rows
    
    # Update overall success status
    results["success"] = len(results["errors"]) == 0
    
    data_export_logger.info(f"Multi-subnet OHLC backfill completed. Success: {results['success']}, Total rows: {results['total_rows']}")
    
    return results

def fetch_subnet_ohlc_time_range(
    netuid: int,
    start_unix: int,
    end_unix: int,
    resolution: Union[str, int] = "15m",
    output_file: Optional[str] = None,
    create_csv: bool = False,
) -> Dict[str, Any]:
    """
    Fetch OHLC data for a specific subnet within an exact time range.
    
    Args:
        netuid: Subnet ID
        start_unix: Start timestamp (Unix)
        end_unix: End timestamp (Unix)
        resolution: Time resolution (default: '15m')
        output_file: Optional CSV filename
        create_csv: Whether to create CSV file (default: False)
        
    Returns:
        Dict with data and metadata
    """
    data_export_logger.info(f"Fetching OHLC data for subnet {netuid} from {to_iso(start_unix)} to {to_iso(end_unix)}")
    
    try:
        # Validate time range
        if start_unix >= end_unix:
            raise ValueError(f"Start time ({start_unix}) must be before end time ({end_unix})")
        
        # Fetch data
        merged = fetch_subnet_ohlc_windowed(
            netuid=netuid,
            start_unix=start_unix,
            end_unix=end_unix,
            res=resolution
        )
        
        T = merged.get("t", [])
        if not T:
            return {
                "success": False,
                "netuid": netuid,
                "rows": 0,
                "error": "No data available for time range",
                "time_range": {
                    "start_unix": start_unix,
                    "end_unix": end_unix,
                    "start_iso": to_iso(start_unix),
                    "end_iso": to_iso(end_unix)
                }
            }
        
        # Convert to rows
        O, H, L, C = merged.get("o", []), merged.get("h", []), merged.get("l", []), merged.get("c", [])
        V = merged.get("v", []) or [None] * len(T)
        
        rows = [
            normalize_subnet_ohlc_row(int(netuid), f"SUB-{int(netuid)}", T[i], O[i], H[i], L[i], C[i], V[i]) 
            for i in range(len(T))
        ]
        rows.sort(key=lambda r: r["timestamp_unix"])
        
        result = {
            "success": True,
            "netuid": netuid,
            "rows": len(rows),
            "data": rows,
            "time_range": {
                "start_unix": start_unix,
                "end_unix": end_unix,
                "start_iso": to_iso(start_unix),
                "end_iso": to_iso(end_unix),
                "actual_start": to_iso(T[0]) if T else None,
                "actual_end": to_iso(T[-1]) if T else None
            },
            "resolution": resolution
        }
        
        # Save to file if CSV creation is enabled and requested
        if create_csv and output_file:
            file_path = os.path.join("data", "subnetOHLC", output_file)
            _write_csv(rows, file_path)
            result["file_path"] = file_path
            
            log_data_export(
                data_type="subnet_ohlc_time_range",
                file_path=file_path,
                rows=len(rows),
                success=True
            )
        
        return result
        
    except Exception as e:
        return {
            "success": False,
            "netuid": netuid,
            "rows": 0,
            "error": str(e),
            "time_range": {
                "start_unix": start_unix,
                "end_unix": end_unix,
                "start_iso": to_iso(start_unix),
                "end_iso": to_iso(end_unix)
            }
        }

# ---------------------------
# Name/ID resolution helpers
# ---------------------------

def _normalize_name(name: str) -> str:
    """Normalize a subnet/display name for case/space/punctuation-insensitive matching."""
    try:
        import re
        s = (name or "").strip().lower()
        s = re.sub(r"[^a-z0-9\s]", "", s)
        s = re.sub(r"\s+", " ", s).strip()
        return s
    except Exception:
        return (name or "").strip().lower()


def build_subnet_name_map() -> Dict[str, Dict[str, Any]]:
    """Build a normalized mapping of subnet names/aliases to {netuid, name}."""
    try:
        rows = fetch_subnets_live()
    except Exception:
        rows = []
    name_map: Dict[str, Dict[str, Any]] = {}
    for r in rows or []:
        try:
            n = int(r.get("netuid"))
        except Exception:
            continue
        raw_name = r.get("name") or r.get("subnet_name") or r.get("display_name") or f"subnet_{n}"
        norm = _normalize_name(raw_name)
        if norm:
            name_map[norm] = {"netuid": n, "name": raw_name}
        compact = norm.replace(" ", "")
        if compact and compact not in name_map:
            name_map[compact] = {"netuid": n, "name": raw_name}
    return name_map


def resolve_subnet_identifier(identifier: Union[str, int]) -> Dict[str, Any]:
    """
    Resolve a user-provided subnet identifier (name or id) to a netuid.

    Returns {success, netuid?, name?, matches?}. If ambiguous, success=False with candidates.
    """
    # Fast path: numeric id
    try:
        n = int(identifier)  # type: ignore[arg-type]
        return {"success": True, "netuid": n, "name": None}
    except Exception:
        pass

    q = _normalize_name(str(identifier))
    q_compact = q.replace(" ", "")
    if not q:
        return {"success": False, "netuid": None, "name": None, "matches": []}

    name_map = build_subnet_name_map()
    if q in name_map:
        e = name_map[q]
        return {"success": True, "netuid": e["netuid"], "name": e["name"]}
    if q_compact in name_map:
        e = name_map[q_compact]
        return {"success": True, "netuid": e["netuid"], "name": e["name"]}

    # Fuzzy match: startswith > contains
    cands = []
    for k, e in name_map.items():
        score = 0
        if k.startswith(q) or k.startswith(q_compact):
            score = 90
        elif (q in k) or (q_compact in k):
            score = 70
        if score:
            cands.append((score, e))
    cands.sort(key=lambda x: x[0], reverse=True)
    matches = [{"netuid": e["netuid"], "name": e["name"]} for _, e in cands[:5]]
    if matches:
        return {"success": False, "netuid": None, "name": None, "matches": matches}
    return {"success": False, "netuid": None, "name": None, "matches": []}
