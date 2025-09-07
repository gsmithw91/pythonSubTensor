from __future__ import annotations

from typing import Dict, Any, Optional
from urllib.parse import urlparse, urlunparse, urlencode, urljoin


def normalize_base(url: Optional[str], default: Optional[str] = None) -> str:
    """Normalize a base URL: ensure scheme, host, and no trailing slash.

    - Adds http:// if scheme is missing
    - Falls back to default when input is falsy
    - Strips whitespace and trailing slashes
    """
    raw = (url or "").strip()
    if not raw:
        raw = (default or "").strip()
    if not raw:
        return ""
    if not raw.startswith(("http://", "https://")):
        raw = "http://" + raw
    parsed = urlparse(raw)
    # If still malformed, return default or empty
    if not parsed.netloc:
        if default:
            return normalize_base(default, None)
        return ""
    # Remove trailing slash
    normalized = urlunparse((parsed.scheme, parsed.netloc, parsed.path.rstrip('/'), '', '', ''))
    return normalized


def build_url(base: str, path: str = "", query: Optional[Dict[str, Any]] = None) -> str:
    """Join a base URL with a path and optional query dict safely.

    Ensures single slash joining and proper query encoding.
    """
    base_norm = normalize_base(base)
    # Ensure we always have a trailing slash for urljoin behavior
    base_for_join = base_norm + "/" if not base_norm.endswith("/") else base_norm
    path_norm = "/" + (path or "").lstrip('/')
    joined = urljoin(base_for_join, path_norm)
    if query:
        qs = urlencode(query, doseq=True)
        return f"{joined}?{qs}"
    return joined

