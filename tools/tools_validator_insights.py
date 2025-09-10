"""
Validator Insights Tool

Fetches validators for a subnet via btcli and persists snapshot rows to DB.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

try:
    from langchain_core.tools import tool as _lc_tool
except Exception:
    def _lc_tool(fn=None, *, return_direct: bool = False):  # type: ignore
        if fn is None:
            def wrapper(f):
                return f
            return wrapper
        return fn

from config.logging_config import get_logger
validator_logger = get_logger("validator_insights_tools", extra={"service":"validator"})

from logs.logger import setup_logger
logger = setup_logger("validator_insights", "logs/validator_insights.log")


def _invoke(func, params: Dict[str, Any]):
    inv = getattr(func, 'invoke', None)
    if callable(inv):
        return inv(params)
    return func(**params)


@_lc_tool
def run_validator_snapshot(netuid: int) -> Dict[str, Any]:
    """
    Capture a validator snapshot for the given subnet (netuid) and persist rows.
    """
    try:
        from tools.tools_btcli import btcli_subnet_show
        from tools.tools_validator_insights_db import insert_validator_rows
        res = _invoke(btcli_subnet_show, {"netuid": int(netuid)})
        rows = (res or {}).get("rows") if isinstance(res, dict) else None
        if not rows:
            return {"success": False, "error": "no validator rows"}
        dbres = insert_validator_rows(netuid=int(netuid), rows=rows)
        return {"success": True, "inserted": dbres.get("inserted", 0)}
    except Exception as e:
        logger.error(f"run_validator_snapshot failed: {e}")
        return {"success": False, "error": str(e)}
