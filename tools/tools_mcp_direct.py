"""
Direct MCP tool caller

Provides a thin wrapper to call an MCP tool directly via the local gateway,
returning the tool's textual content. This avoids involving an LLM agent and
is preferable for deterministic fetches (e.g., web.get scraping).

Environment:
- MCP_GATEWAY_URL: default http://127.0.0.1:8010/sse
"""

from __future__ import annotations

from typing import Any, Dict, Optional
import os
from tools.config_utils import load_cfg, get_str

try:
    from mcp.client.sse import sse_client
    from mcp import ClientSession
except Exception:  # pragma: no cover
    sse_client = ClientSession = None  # type: ignore


def mcp_call_tool(tool_name: str, arguments: Optional[Dict[str, Any]] = None, gateway_url: Optional[str] = None) -> Dict[str, Any]:
    """Call an MCP tool directly and return concatenated text content.

    Returns: { success, content, error? }
    """
    if sse_client is None or ClientSession is None:
        return {"success": False, "error": "mcp client not available"}
    if gateway_url is None:
        cfg = load_cfg()
        gateway_url = get_str(cfg, "urls.mcp_gateway_url", env_name="MCP_GATEWAY_URL", default="http://127.0.0.1:8010/sse")
    gw = gateway_url
    args = dict(arguments or {})
    try:
        import asyncio

        async def _run():
            async with sse_client(gw) as (rs, ws):
                async with ClientSession(rs, ws) as session:
                    await session.initialize()
                    result = await session.call_tool(tool_name, arguments=args)
            # Unwrap content
            try:
                parts = getattr(result, "content", [])
                text = "".join(getattr(c, "text", str(c)) for c in parts)
            except Exception:
                text = str(result)
            return text

        content = asyncio.get_event_loop().run_until_complete(_run())
        return {"success": True, "content": content}
    except RuntimeError:
        # No running loop or nested loop; create a new one
        try:
            import asyncio
            content = asyncio.run(_run())  # type: ignore[name-defined]
            return {"success": True, "content": content}
        except Exception as e2:
            return {"success": False, "error": str(e2)}
    except Exception as e:
        return {"success": False, "error": str(e)}


def mcp_list_tools(gateway_url: Optional[str] = None) -> Dict[str, Any]:
    """List available MCP tools with minimal metadata.

    Returns: { success, tools: [ {name, description}? ], error? }
    """
    if sse_client is None or ClientSession is None:
        return {"success": False, "error": "mcp client not available"}
    if gateway_url is None:
        cfg = load_cfg()
        gateway_url = get_str(cfg, "urls.mcp_gateway_url", env_name="MCP_GATEWAY_URL", default="http://127.0.0.1:8010/sse")
    gw = gateway_url
    try:
        import asyncio

        async def _run():
            async with sse_client(gw) as (rs, ws):
                async with ClientSession(rs, ws) as session:
                    await session.initialize()
                    response = await session.list_tools()
            try:
                tools = [{"name": t.name, "description": t.description or ""} for t in response.tools]
            except Exception:
                tools = []
            return tools

        tools = asyncio.get_event_loop().run_until_complete(_run())
        return {"success": True, "tools": tools}
    except RuntimeError:
        try:
            import asyncio
            tools = asyncio.run(_run())  # type: ignore[name-defined]
            return {"success": True, "tools": tools}
        except Exception as e2:
            return {"success": False, "error": str(e2)}
    except Exception as e:
        return {"success": False, "error": str(e)}
