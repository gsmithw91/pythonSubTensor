from __future__ import annotations

"""
Time Parsing Tools

Lightweight natural-language time window parsing for common phrases used in
requests (e.g., "last 24 hours", "past 15m", "yesterday", "from 2024-09-01 to 2024-09-02").

Returns start/end unix timestamps (UTC) for use by DB upsert/query tools.
"""

from typing import Optional, Dict, Any, Tuple
import re
from datetime import datetime, timedelta, timezone

try:
    from langchain_core.tools import tool as _lc_tool  # type: ignore
except Exception:  # pragma: no cover
    def _lc_tool(fn=None, **kwargs):  # type: ignore
        if fn is None:
            def wrapper(f):
                return f
            return wrapper
        return fn


def _now_utc() -> int:
    return int(datetime.now(tz=timezone.utc).timestamp())


def _parse_dt(s: str) -> Optional[int]:
    s = s.strip()
    s = s.replace('T', ' ').replace('Z', '')
    fmts = [
        "%Y-%m-%d %H:%M:%S",
        "%Y-%m-%d %H:%M",
        "%Y-%m-%d",
    ]
    for fmt in fmts:
        try:
            dt = datetime.strptime(s, fmt).replace(tzinfo=timezone.utc)
            return int(dt.timestamp())
        except Exception:
            continue
    return None


def _last_units(n: int, unit: str, now: Optional[int]) -> Tuple[int, int]:
    end = int(now or _now_utc())
    if unit in {"m","min","minute","minutes"}:
        start = end - n * 60
    elif unit in {"h","hr","hour","hours"}:
        start = end - n * 3600
    elif unit in {"d","day","days"}:
        start = end - n * 86400
    elif unit in {"w","week","weeks"}:
        start = end - n * 7 * 86400
    else:
        start = end - n * 3600
    return start, end


@_lc_tool
def parse_time_window(expr: str, now_unix: Optional[int] = None) -> Dict[str, Any]:
    """Parse a natural language time expression into start/end UTC unix seconds.

    Supports:
    - "last|past N (minutes|min|m|hours|h|days|d|weeks|w)"
    - "yesterday", "today", "last day", "last week"
    - "since <date>"  (date formats: YYYY-MM-DD[, HH:MM[:SS]])
    - "from <date> to <date>", "between <date> and <date>"

    Returns: { success, start_unix, end_unix, message }
    """
    try:
        txt = (expr or "").strip().lower()
        if not txt:
            return {"success": False, "error": "empty_expression"}
        now = int(now_unix or _now_utc())

        # Common colloquialisms without numeric amount
        if re.search(r"\b(last|past)\s+hour\b", txt) or "by the hour" in txt or "hourly" in txt:
            start, end = _last_units(1, "hour", now)
            return {"success": True, "start_unix": start, "end_unix": end}
        if re.search(r"\b(last|past)\s+minute\b", txt):
            start, end = _last_units(1, "minute", now)
            return {"success": True, "start_unix": start, "end_unix": end}

        # last/past N units
        m = re.search(r"\b(last|past)\s+(\d+)\s*(minutes?|mins?|m|hours?|hrs?|h|days?|d|weeks?|w)\b", txt)
        if m:
            n = int(m.group(2))
            unit = m.group(3)
            start, end = _last_units(n, unit, now)
            return {"success": True, "start_unix": start, "end_unix": end}

        # Compact tokens like 15m, 1h, 7d, 2w
        m = re.search(r"\b(\d+)\s*(m|min|h|hr|d|day|w|week)\b", txt)
        if not m:
            m = re.search(r"\b(\d+)(m|h|d|w)\b", txt)
        if m:
            n = int(m.group(1))
            unit = m.group(2)
            start, end = _last_units(n, unit, now)
            return {"success": True, "start_unix": start, "end_unix": end}

        # yesterday
        if "yesterday" in txt:
            dt = datetime.fromtimestamp(now, tz=timezone.utc)
            today = datetime(dt.year, dt.month, dt.day, tzinfo=timezone.utc)
            start = int((today - timedelta(days=1)).timestamp())
            end = int((today - timedelta(seconds=1)).timestamp())
            return {"success": True, "start_unix": start, "end_unix": end}

        # today
        if txt.strip() == "today":
            dt = datetime.fromtimestamp(now, tz=timezone.utc)
            start = int(datetime(dt.year, dt.month, dt.day, tzinfo=timezone.utc).timestamp())
            return {"success": True, "start_unix": start, "end_unix": now}

        # last day / last week (explicit phrases)
        if "last day" in txt or "past day" in txt:
            start, end = _last_units(24, "hours", now)
            return {"success": True, "start_unix": start, "end_unix": end}
        if "last week" in txt or "past week" in txt:
            start, end = _last_units(1, "week", now)
            return {"success": True, "start_unix": start, "end_unix": end}

        # since <date>
        m = re.search(r"\bsince\s+(.+)$", txt)
        if m:
            s = _parse_dt(m.group(1))
            if s is not None:
                return {"success": True, "start_unix": s, "end_unix": now}

        # from <date> to <date> / between <date> and <date>
        m = re.search(r"\bfrom\s+([^\s].*?)\s+to\s+([^\s].*)$", txt)
        if not m:
            m = re.search(r"\bbetween\s+([^\s].*?)\s+and\s+([^\s].*)$", txt)
        if m:
            s = _parse_dt(m.group(1))
            e = _parse_dt(m.group(2))
            if s is not None and e is not None and e >= s:
                return {"success": True, "start_unix": s, "end_unix": e}

        return {"success": False, "error": "unrecognized_expression"}
    except Exception as e:
        return {"success": False, "error": str(e)}
