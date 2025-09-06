from datetime import datetime, timezone
from typing import Optional, Any, cast, List, Dict, Callable
import os, requests, time, math, threading, random
from requests import Response
try:
    from config.config import config_manager
except Exception:
    class _Dummy:
        def get_var(self, *args, **kwargs):
            return None
    config_manager = _Dummy()


def rao_to_tao(x: str) -> float:
    return float(x) / 1e9


def _to_int(x: Optional[Any]) -> Optional[int]:
    if x is None:
        return None
    try:
        return int(x)
    except Exception:
        return None


def _safe_rao_to_tao(x: Optional[Any]) -> Optional[float]:
    """Wrap rao_to_tao to handle None values safely."""
    if x is None:
        return None
    try:
        return rao_to_tao(str(x))
    except Exception:
        return None


def _ensure_parent_dir(filepath: str) -> None:
    os.makedirs(os.path.dirname(filepath), exist_ok=True)


def _extract_list(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    """
    Extracts a list[dict] from an API envelope.
    Accepts shapes like: {"data": [...]}, {"data": {...}}, or bare list/dict payloads.
    Always returns a list[dict].
    """
    if isinstance(payload, dict):
        data = payload.get("data", payload)
        if isinstance(data, list):
            return cast(List[Dict[str, Any]], data)
        if isinstance(data, dict):
            return [cast(Dict[str, Any], data)]
        return []
    if isinstance(payload, list):
        return cast(List[Dict[str, Any]], payload)
    return []


_API_PAGE_CAP = 200  # TaoStats cap (adjust if their docs change)
# Inter-page sleep is handled by the shared token bucket rate limiter.
# Keep this at 0 to maximize throughput up to configured QPS.
_PAGE_SLEEP = 0.0  # seconds between page calls

# -----------------
# Rate limiting
# -----------------

class _TokenBucketLimiter:
    def __init__(self, qps: float = 2.0, burst: int = 5):
        self.capacity = max(1, int(burst))
        self.tokens = float(self.capacity)
        self.refill_rate = max(0.1, float(qps))  # tokens per second
        self.last = time.monotonic()
        self.lock = threading.Lock()

    def configure(self, qps: float, burst: int):
        with self.lock:
            self.capacity = max(1, int(burst))
            self.refill_rate = max(0.1, float(qps))
            self.tokens = min(self.tokens, self.capacity)
            self.last = time.monotonic()

    def acquire(self, cost: float = 1.0):
        with self.lock:
            now = time.monotonic()
            elapsed = now - self.last
            self.last = now
            self.tokens = min(self.capacity, self.tokens + elapsed * self.refill_rate)
            if self.tokens >= cost:
                self.tokens -= cost
                return 0.0
            # need to wait
            needed = cost - self.tokens
            wait = needed / self.refill_rate
        time.sleep(wait)
        with self.lock:
            # deduct after sleep
            self.tokens = max(0.0, self.tokens - 0.0)  # keep bounded
        return wait


_DEFAULT_QPS = float(config_manager.get_var('API_MAX_QPS', 2.0) or 2.0)
_DEFAULT_BURST = int(config_manager.get_var('API_BURST', 5) or 5)
_rate_limiter = _TokenBucketLimiter(qps=_DEFAULT_QPS, burst=_DEFAULT_BURST)

def set_api_rate_limits(qps: float, burst: int) -> None:
    _rate_limiter.configure(qps, burst)

# -----------------
# API metrics
# -----------------
_metrics_lock = threading.Lock()
_api_metrics: Dict[str, Any] = {
    "total_requests": 0,
    "total_retries": 0,
    "total_429": 0,
    "status_counts": {},
}

def _metrics_inc(key: str, inc: int = 1):
    with _metrics_lock:
        _api_metrics[key] = int(_api_metrics.get(key, 0)) + inc

def _metrics_status(status: int):
    with _metrics_lock:
        sc = _api_metrics.get("status_counts", {})
        sc[str(status)] = int(sc.get(str(status), 0)) + 1
        _api_metrics["status_counts"] = sc

def get_api_metrics(reset: bool = False) -> Dict[str, Any]:
    with _metrics_lock:
        snap = {
            "total_requests": _api_metrics.get("total_requests", 0),
            "total_retries": _api_metrics.get("total_retries", 0),
            "total_429": _api_metrics.get("total_429", 0),
            "status_counts": dict(_api_metrics.get("status_counts", {})),
            "qps": getattr(_rate_limiter, "refill_rate", _DEFAULT_QPS),
            "burst": getattr(_rate_limiter, "capacity", _DEFAULT_BURST),
        }
        if reset:
            _api_metrics["total_requests"] = 0
            _api_metrics["total_retries"] = 0
            _api_metrics["total_429"] = 0
            _api_metrics["status_counts"] = {}
        return snap


def _paged_history_fetch(
    hours_from_end: Optional[int],
    end_unix: Optional[int],
    order: Optional[str],
    limit: int,
    fetch_fn: Callable[
        ..., List[Dict[str, Any]]
    ],  # function to call (fetch_TAO_history or fetch_TAO_ohlc)
    extra_kwargs: dict,  # extra fixed kwargs to the fetch_fn (e.g., {"period": "1d"})
) -> List[Dict[str, Any]]:
    """
    Generic pager: repeatedly calls fetch_fn(page=?, limit=?)
    respecting hours_from_end/end_unix/order and _API_PAGE_CAP.
    """
    end = int(end_unix or time.time())
    start = end - int(hours_from_end) * 3600 if hours_from_end is not None else None

    # How many pages do we need to satisfy requested limit?
    target = max(1, limit)
    per_page = min(_API_PAGE_CAP, target)
    pages_needed = math.ceil(target / per_page)

    all_rows: List[Dict[str, Any]] = []
    for page in range(1, pages_needed + 1):
        kwargs = dict(extra_kwargs)
        kwargs.update(
            {
                "page": page,
                "limit": per_page,
            }
        )
        if start is not None:
            kwargs["timestamp_start"] = start
            kwargs["timestamp_end"] = end
        if order:
            kwargs["order"] = order

        chunk = fetch_fn(**kwargs)
        if not chunk:
            break
        all_rows.extend(chunk)
        # If the API returns fewer than per_page, we're at the end.
        if len(chunk) < per_page:
            break
        time.sleep(_PAGE_SLEEP)

    # Trim to the exact requested amount if caller passed a limit
    return all_rows[:target]


def _paged_before_block_fetch(
    fetch_fn: Callable[..., List[Dict[str, Any]]],
    subnet_id: int,
    per_page: int = 200,
    max_pages: int = 50,
    start_before_block: int | None = None,
    per_call_delay: float = 0.25,
) -> List[Dict[str, Any]]:
    """
    Generic pager for APIs that paginate via `before_block` (e.g. subnet pool history).

    - fetch_fn: callable with signature (netuid, limit, before_block)
    - subnet_id: the netuid/subnet to fetch
    - per_page: number of rows per request (API cap is often 200)
    - max_pages: max requests before we stop
    - start_before_block: optional starting cursor; if None, starts at chain head
    - per_call_delay: sleep between requests

    Returns all raw rows from the API (not normalized).
    """
    all_rows: List[Dict[str, Any]] = []
    cursor = start_before_block

    for _ in range(max_pages):
        chunk = fetch_fn(subnet_id, limit=per_page, before_block=cursor)
        if not chunk:
            break

        all_rows.extend(chunk)

        # find the smallest block number to advance cursor backwards
        try:
            min_block = min(
                r["block_number"] for r in chunk if r.get("block_number") is not None
            )
        except ValueError:
            break

        cursor = int(min_block) - 1

        # stop if server returns fewer than per_page (means last page)
        if len(chunk) < per_page:
            break

        time.sleep(per_call_delay)

    return all_rows


def _extract_obj(payload: Dict[str, Any]) -> Dict[str, Any]:
    """
    Extracts a single dict from an API envelope.
    If the API returns a list, returns the first item or {} if empty.
    """
    if isinstance(payload, dict):
        data = payload.get("data", payload)
        if isinstance(data, dict):
            return cast(Dict[str, Any], data)
        if isinstance(data, list):
            return cast(Dict[str, Any], data[0]) if data else {}
        return {}
    if isinstance(payload, list):
        return cast(Dict[str, Any], payload[0]) if payload else {}
    return {}


def _extract_data(payload):

    if isinstance(payload, dict) and "data" in payload:
        return payload["data"]
    return payload


def to_iso(ts_unix: int) -> str:
    return (
        datetime.fromtimestamp(int(ts_unix), tz=timezone.utc)
        .isoformat()
        .replace("+00:00", "Z")
    )


def _to_float(x: Optional[str]) -> Optional[float]:
    if x is None:
        return None
    try:
        return float(x)
    except Exception:
        return None


def _get_with_backoff(
    url: str,
    headers: dict,
    params: dict | None = None,
    timeout: int = 30,
    max_retries: int = 6,
    base_delay: float = 0.75,
) -> Response:  # <--- tell Pyright it returns a Response
    """GET with exponential backoff + jitter. Retries 429/502/503/504."""
    for attempt in range(max_retries):
        _rate_limiter.acquire(1.0)
        _metrics_inc("total_requests", 1)
        r = requests.get(url, headers=headers, params=params, timeout=timeout)
        _metrics_status(r.status_code)
        if r.status_code == 200:
            return r
        if r.status_code in (429, 502, 503, 504):
            _metrics_inc("total_retries", 1)
            ra = r.headers.get("Retry-After")
            if ra:
                try:
                    wait = float(ra)
                except Exception:
                    wait = base_delay * (2**attempt)
            else:
                wait = base_delay * (2**attempt)
            wait += random.uniform(0, 0.4)
            if r.status_code == 429:
                _metrics_inc("total_429", 1)
            time.sleep(wait)
            continue
        r.raise_for_status()
    r.raise_for_status()
    return r  # unreachable, but keeps type checker happy
