"""
Discovery Tools for Subnet Documentation

Expose deterministic tools to discover and refresh subnet documentation using
MCP web tools (if available) and TaoStats link extraction.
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
from logs.logger import setup_logger
discovery_logger = get_logger("discovery_tools", extra={"service":"discovery"})

logger = setup_logger("discovery", "logs/discovery_tools.log")


@_lc_tool
def discover_subnet_docs(netuids: List[int]) -> Dict[str, Any]:
    """
    Discover and refresh documentation for the given subnets using SubnetDocsService.
    Returns: { success, results: [ {netuid, status, source_url?, title?, snippet?} ] }
    """
    try:
        from services.subnet_docs_service import SubnetDocsService
        # Optional: map names from registry
        name_map: Dict[int, str] = {}
        try:
            from tools.tools_subnet_registry_db import get_subnet_name_map
            res = get_subnet_name_map()
            if res and res.get("mapping"):
                for k, v in res["mapping"].items():
                    try:
                        name_map[int(k)] = str(v)
                    except Exception:
                        continue
        except Exception:
            pass
        svc = SubnetDocsService()
        out = []
        for n in netuids or []:
            try:
                nm = name_map.get(int(n))
                r = svc.discover_and_refresh(netuid=int(n), name=nm)
                row = {"netuid": int(n), "status": r.get("row", {}).get("status") or r.get("status")}
                row.update({
                    "source_url": r.get("row", {}).get("source_url"),
                    "title": r.get("row", {}).get("title"),
                    "snippet": r.get("row", {}).get("snippet"),
                })
                out.append(row)
            except Exception as e:
                out.append({"netuid": int(n), "status": "error", "error": str(e)})
        return {"success": True, "results": out, "count": len(out)}
    except Exception as e:
        logger.error(f"discover_subnet_docs failed: {e}")
        return {"success": False, "error": str(e)}
