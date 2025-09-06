"""
Quick returns summary over recent OHLC CSVs.

Scans data/subnetOHLC for the latest or combined CSVs per subnet, merges rows,
and computes simple period return for a timeframe (e.g., last 1h). Designed for
fast, non-LLM summaries suitable for Discord or dashboard display.
"""

from __future__ import annotations

import os
import re
import time
from pathlib import Path
from typing import Dict, List, Any, Optional, Tuple

import pandas as pd

try:
    from langchain_core.tools import tool as _lc_tool
except Exception:  # optional dependency
    def _lc_tool(func):
        return func

from logs.logger import setup_logger
from tools.response_formatter import ResponseFormatter

logger = setup_logger("returns_quick", "logs/returns_quick.log")

DATA_DIR = Path("data/subnetOHLC")


def _sanitize_token(val: Any) -> str:
    try:
        s = str(val)
    except Exception:
        return ""
    # Remove trailing comments and collapse whitespace
    s = s.split('#', 1)[0].strip()
    # Take first whitespace-delimited token
    return (s.split()[0] if s else "").lower()


def _timeframe_to_seconds(tf: str) -> int:
    m = _sanitize_token(tf)
    if m.endswith("h"):
        return int(float(m[:-1]) * 3600)
    if m.endswith("m"):
        return int(float(m[:-1]) * 60)
    if m.endswith("d"):
        return int(float(m[:-1]) * 86400)
    # default assume hours
    try:
        return int(float(m) * 3600)
    except Exception:
        return 3600


def _discover_files_for_netuid(netuid: int) -> List[Path]:
    patterns = [
        f"subnet_{netuid}_ohlc_*.csv",
        f"manual_subnet_{netuid}_ohlc_*.csv",
        f"minute_subnet_{netuid}_ohlc_*.csv",
    ]
    files: List[Path] = []
    if not DATA_DIR.exists():
        return files
    for pat in patterns:
        files.extend(DATA_DIR.glob(pat))
    # Sort newest first
    files.sort(key=lambda p: p.stat().st_mtime if p.exists() else 0, reverse=True)
    return files


def _parse_available_netuid_from_filename(name: str) -> Optional[int]:
    # Matches both manual_subnet_83_... and subnet_83_...
    for rx in (
        r"manual_subnet_(\d+)_ohlc_",
        r"minute_subnet_(\d+)_ohlc_",
        r"subnet_(\d+)_ohlc_",
    ):
        m = re.search(rx, name)
        if m:
            try:
                return int(m.group(1))
            except Exception:
                return None
    return None


def _load_and_merge_csvs(paths: List[Path]) -> pd.DataFrame:
    frames: List[pd.DataFrame] = []
    for p in paths:
        try:
            if p.exists() and p.stat().st_size > 0:
                df = pd.read_csv(p)
                # Ensure required columns exist
                req = {"timestamp_unix", "open", "close"}
                if not req.issubset(df.columns):
                    continue
                frames.append(df[["timestamp_unix", "open", "close"]])
        except Exception:
            continue
    if not frames:
        return pd.DataFrame(columns=["timestamp_unix", "open", "close"]).astype({
            "timestamp_unix": "int64",
            "open": "float64",
            "close": "float64",
        })
    merged = pd.concat(frames, ignore_index=True)
    merged.drop_duplicates(subset=["timestamp_unix"], inplace=True)
    merged.sort_values("timestamp_unix", inplace=True)
    merged.reset_index(drop=True, inplace=True)
    return merged


def _compute_return_pct(df: pd.DataFrame, window_seconds: int) -> Optional[Tuple[float, int, pd.DataFrame]]:
    if df.empty:
        return None
    cutoff = int(time.time()) - int(window_seconds)
    recent = df[df["timestamp_unix"] >= cutoff]
    if recent.empty:
        recent = df
    # Need at least 2 rows for open/close reference
    if len(recent) < 2:
        return None
    try:
        first_open = float(recent.iloc[0]["open"])
        last_close = float(recent.iloc[-1]["close"])
        if first_open <= 0:
            return None
        ret = (last_close / first_open - 1.0) * 100.0
        return (ret, len(recent), recent)
    except Exception:
        return None


@_lc_tool
def quick_returns_summary(
    netuids: Optional[List[int]] = None,
    timeframe: str = "1h",
    res_hint: str = "1m",
    top_n: int = 10,
    combine_all_matching: bool = True,
    mode: str = "gainers",  # gainers|decliners|volatility|all
    include_series: bool = False,
    series_points: int = 20,
) -> Dict[str, Any]:
    """
    Compute quick returns for subnets by scanning latest/combined CSVs in data/subnetOHLC.

    Args:
      - netuids: optional list. If omitted, discovers from available CSVs.
      - timeframe: e.g., '1h', '4h', '1d'. Used to filter rows by timestamp.
      - res_hint: optional string filter to prefer matching files (best-effort).
      - top_n: number of top performers to return.
      - combine_all_matching: merge all CSVs per subnet (deduped by timestamp).

    Returns: dict with 'summary' and sorted 'rows'.
    """
    try:
        # Sanitize and parse inputs (tolerate inline comments)
        tf = _sanitize_token(timeframe)
        rh = _sanitize_token(res_hint)
        md = _sanitize_token(mode) or "gainers"
        window_sec = _timeframe_to_seconds(tf)
        try:
            tn = int(top_n)
        except Exception:
            tn = 10
        try:
            sp = int(series_points)
        except Exception:
            sp = 20

        # Discover netuids if not provided
        if not netuids:
            netuids = []
            if DATA_DIR.exists():
                for p in DATA_DIR.glob("*_subnet_*_ohlc_*.csv"):
                    n = _parse_available_netuid_from_filename(p.name)
                    if n is not None:
                        netuids.append(n)
            # fallback: scan generic patterns
            if not netuids and DATA_DIR.exists():
                for p in DATA_DIR.glob("*.csv"):
                    n = _parse_available_netuid_from_filename(p.name)
                    if n is not None:
                        netuids.append(n)
            netuids = sorted(list(set(netuids)))

        results: List[Dict[str, Any]] = []
        for n in netuids:
            files = _discover_files_for_netuid(n)
            if not files:
                continue
            # Prefer files containing res_hint in name
            if rh:
                hint = [f for f in files if rh in f.name]
                if hint:
                    files = hint
            # If not combining, just use newest
            if not combine_all_matching:
                files = files[:1]

            df = _load_and_merge_csvs(files)
            comp = _compute_return_pct(df, window_sec)
            if comp is None:
                continue
            ret_pct, rows_used, recent_df = comp
            # Volatility metrics within window
            vol_range = None
            vol_stdev = None
            try:
                cutoff = int(time.time()) - int(window_sec)
                recent = df[df["timestamp_unix"] >= cutoff]
                if recent.empty:
                    recent = df
                closes = recent["close"].astype(float).values
                if len(closes) > 1:
                    import numpy as np
                    # percent range over first open
                    first_open = float(recent.iloc[0]["open"])
                    if first_open > 0:
                        vol_range = (float(closes.max()) - float(closes.min())) / first_open * 100.0
                    # stdev of pct change
                    pct = np.diff(closes) / closes[:-1] * 100.0
                    if len(pct) > 0:
                        vol_stdev = float(np.std(pct))
            except Exception:
                pass
            entry = {
                "netuid": int(n),
                "return_pct": float(ret_pct),
                "rows_used": int(rows_used),
                "file_count": len(files),
                **({"range_pct": float(vol_range)} if vol_range is not None else {}),
                **({"stdev_pct": float(vol_stdev)} if vol_stdev is not None else {}),
            }
            # Optional sparkline series (normalized to 0..100 for display)
            if include_series:
                try:
                    closes = recent_df["close"].astype(float).tail(max(5, int(series_points))).values
                    if len(closes) >= 2:
                        import numpy as np
                        cmin, cmax = float(np.min(closes)), float(np.max(closes))
                        if cmax > cmin:
                            series = [ (float(c)-cmin) / (cmax-cmin) * 100.0 for c in closes ]
                        else:
                            series = [50.0 for _ in closes]
                        entry["series"] = series
                except Exception:
                    pass
            results.append(entry)

        # Build sections
        tn = max(1, int(tn))
        out: Dict[str, Any] = {
            "evaluated": len(results),
            "timeframe": tf,
            "res_hint": rh,
        }
        lines: List[str] = []

        def sec(name: str, key: str, reverse: bool = True) -> List[Dict[str, Any]]:
            subset = sorted(results, key=lambda r: r.get(key, float("nan")), reverse=reverse)
            # filter out rows missing the key
            subset = [r for r in subset if key in r and pd.notna(r.get(key))]
            topk = subset[:tn]
            if topk:
                lines.append(f"{name} (top {len(topk)}):")
                for r in topk:
                    if key == "return_pct":
                        lines.append(f"• {r['netuid']:>3} : {r['return_pct']:+.2f}% (rows={r['rows_used']})")
                    else:
                        lines.append(f"• {r['netuid']:>3} : {r[key]:.2f}% (rows={r['rows_used']})")
            return topk

        if md in ("gainers", "all"):
            out["top_gainers"] = sec("Top Gainers", "return_pct", True)
        if md in ("decliners", "all"):
            out["top_decliners"] = sec("Top Decliners", "return_pct", False)
        if md in ("volatility", "all"):
            # Prefer stdev_pct; fallback to range_pct
            key = "stdev_pct" if any("stdev_pct" in r for r in results) else "range_pct"
            out["most_volatile"] = sec("Most Volatile", key, True)

        message = "\n".join(lines) if lines else "No data available for requested timeframe."

        payload = {
            "rows": results,
            "sections": out,
        }
        # Frontend payload for React/JSON consumers
        try:
            payload["frontend"] = ResponseFormatter.frontend_payload(
                output_type="returns_summary",
                data={"rows": results[:200], **out},
                message="Quick returns summary",
                success=True,
            )
        except Exception:
            pass

        return {
            "success": True,
            "summary": payload,
            "message": message,
        }
    except Exception as e:
        logger.error(f"quick_returns_summary failed: {e}")
        return {"success": False, "error": str(e)}
