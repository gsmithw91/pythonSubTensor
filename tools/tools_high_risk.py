from __future__ import annotations

from typing import Any, Dict, Optional

try:
    from langchain_core.tools import tool as _lc_tool  # type: ignore
except Exception:  # pragma: no cover
    def _lc_tool(fn=None, **_):  # type: ignore
        if fn is None:
            def wrapper(f):
                return f
            return wrapper
        return fn

from config.logging_config import get_logger

logger = get_logger("tools_high_risk", extra={"service": "high_risk"})


def _get_service():
    try:
        from server.service_hub import get_high_risk_subnet_service  # type: ignore
        return get_high_risk_subnet_service()
    except Exception as exc:  # pragma: no cover
        logger.error("Unable to resolve high-risk subnet service: %s", exc)
        return None


@_lc_tool
def get_high_risk_subnet_watchlist(run_now: bool = False, max_age_hours: Optional[float] = None) -> Dict[str, Any]:
    """Return the latest high-risk subnet watchlist; optionally trigger a fresh evaluation.

    Args:
        run_now: When true, force a fresh evaluation before returning results.
        max_age_hours: Optional override for activation-age window when run_now is true.
    """
    svc = _get_service()
    if svc is None:
        return {"success": False, "error": "Service not available"}
    try:
        if run_now:
            payload: Dict[str, Any] = {}
            if max_age_hours is not None:
                payload["max_age_hours"] = float(max_age_hours)
            res = svc.run_now(**payload)
            if not res.get("success"):
                return {"success": False, "error": res.get("error"), "result": res}
        status = svc.status()
        return {"success": True, "watchlist": status.get("watchlist"), "stats": status.get("stats")}
    except Exception as exc:
        logger.error("Watchlist retrieval failed: %s", exc)
        return {"success": False, "error": str(exc)}
