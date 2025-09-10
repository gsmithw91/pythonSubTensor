from __future__ import annotations

"""
SubnetDocsService

Best-effort fetcher/normalizer for subnet documentation. For MVP, it accepts a
netuid and optional source_url. If a URL is provided, it attempts to fetch and
extract a title + snippet (plain text). If not, it writes a placeholder entry
so the UI can surface a doc shell that can be enriched later.
"""

import os
import re
import sys
import time
import threading
from pathlib import Path
from typing import Dict, Any, List, Optional, Set, Tuple
from datetime import datetime, timedelta

# Import the new configuration loader
try:
    from config.services_config_loader import (
        get_services_config,
        get_services_config_bool,
        get_services_config_int
    )
except ImportError:
    # Fallback to environment-only if config loader not available
    def get_services_config(key_path, env_var=None, default=None, value_type=str):
        return os.getenv(env_var, default) if env_var else default
    def get_services_config_bool(key_path, env_var=None, default=False):
        val = os.getenv(env_var, str(default))
        return val.lower() in ("1", "true", "yes", "on")
    def get_services_config_int(key_path, env_var=None, default=0):
        return int(os.getenv(env_var, str(default)))

from config.logging_config import get_logger
subnet_docs_logger = get_logger("subnet_docs_service", extra={"service":"subnet_docs"})
from tools.tools_subnet_docs_db import upsert_subnet_doc
try:
    from tools.tools_mcp_direct import mcp_list_tools, mcp_call_tool
except Exception:
    mcp_list_tools = mcp_call_tool = None  # type: ignore

from config.logging_config import get_logger as _get_logger
logger = _get_logger("subnet_docs", extra={"service":"docs"})


def _strip_html(html: str) -> str:
    try:
        # crude HTML tag stripper
        text = re.sub(r"<script[\s\S]*?</script>", " ", html, flags=re.IGNORECASE)
        text = re.sub(r"<style[\s\S]*?</style>", " ", text, flags=re.IGNORECASE)
        text = re.sub(r"<[^>]+>", " ", text)
        text = re.sub(r"\s+", " ", text)
        return text.strip()
    except Exception:
        return html


class SubnetDocsService:
    # Standardized metadata
    name: str = "subnet_docs_service"
    version: str = "0.1.0"

    def __init__(self) -> None:
        self._running = False

    def status(self) -> Dict[str, Any]:
        return {"running": self._running, "last_updated": datetime.utcnow().isoformat()}

    def health_check(self) -> Dict[str, Any]:
        try:
            st = self.status()
            return {"status": "ok" if st.get("running") is not False else "degraded", "details": st}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_metrics(self) -> Dict[str, Any]:
        try:
            # For MVP, expose a simple heartbeat and rely on DB for counts
            return {"heartbeat": 1}
        except Exception:
            return {}

    def refresh(self, *, netuid: int, source_url: Optional[str] = None) -> Dict[str, Any]:
        """Refresh a single subnet doc. Network fetch is optional; falls back to placeholder."""
        title: Optional[str] = None
        snippet: Optional[str] = None
        content: Optional[str] = None
        etag: Optional[str] = None
        status = "pending"
        try:
            if source_url:
                # Prefer MCP direct tool if available (deterministic)
                used_mcp = False
                if mcp_list_tools is not None and mcp_call_tool is not None:
                    try:
                        tl = mcp_list_tools()
                        names = [t.get("name") for t in (tl.get("tools") or [])]
                        # Heuristic candidates commonly provided by gateways
                        candidates = [
                            "web.get",
                            "web_read",
                            "http_get",
                            "fetch_url",
                            "fetch-page",
                        ]
                        tool_name = None
                        for c in candidates:
                            if c in names:
                                tool_name = c
                                break
                        if tool_name:
                            res = mcp_call_tool(tool_name, {"url": source_url})
                            if not res.get("success"):
                                # try other arg names
                                for k in ("uri", "href", "input"):
                                    res = mcp_call_tool(tool_name, {k: source_url})
                                    if res.get("success"):
                                        break
                            if res.get("success"):
                                txt = str(res.get("content") or "")
                                if txt:
                                    used_mcp = True
                                    m = re.search(r"<title>(.*?)</title>", txt, flags=re.IGNORECASE | re.DOTALL)
                                    if m:
                                        title = re.sub(r"\s+", " ", m.group(1)).strip()[:200]
                                    plain = _strip_html(txt)
                                    # Summarize to produce a robust AI summary
                                    summary = self._summarize_text(plain, netuid=netuid, source_url=source_url)
                                    snippet = summary[:800] if summary else plain[:800]
                                    content = plain[:20000]
                                    status = "fetched"
                    except Exception as e:
                        logger.warning(f"MCP fetch failed for netuid {netuid}: {e}")
                if not used_mcp:
                    try:
                        import requests
                        resp = requests.get(source_url, timeout=6)
                        text = str(resp.text or "")
                        m = re.search(r"<title>(.*?)</title>", text, flags=re.IGNORECASE | re.DOTALL)
                        if m:
                            title = re.sub(r"\s+", " ", m.group(1)).strip()[:200]
                        plain = _strip_html(text)
                        summary = self._summarize_text(plain, netuid=netuid, source_url=source_url)
                        snippet = summary[:800] if summary else plain[:800]
                        content = plain[:20000]
                        etag = resp.headers.get("ETag")
                        status = "fetched"
                    except Exception as e:
                        logger.warning(f"HTTP fetch failed for netuid {netuid}: {e}")
                        status = "error"
            else:
                title = f"Subnet {netuid}"
                snippet = "Documentation not yet fetched. Use refresh with a source_url to populate."
                status = "pending"
        except Exception as e:
            logger.error(f"Subnet docs refresh error: {e}")
            status = "error"
        finally:
            upsert = upsert_subnet_doc(
                netuid=int(netuid),
                source_url=source_url,
                title=title,
                snippet=snippet,
                content=content,
                etag=etag,
                status=status,
            )
            return upsert | {"netuid": int(netuid)}

    # ------------------------
    # Discovery helpers (MVP)
    # ------------------------
    def discover_and_refresh(self, *, netuid: int, name: Optional[str] = None) -> Dict[str, Any]:
        """Attempt to discover a documentation URL for the subnet, then refresh.

        Order:
        1) Try taostats subnet page and extract outbound links
        2) Use MCP web search tool (if available) to search for docs by name/netuid
        3) Fallback to saving placeholder
        """
        try:
            url = self._discover_source_url(netuid=netuid, name=name)
        except Exception as e:
            logger.warning(f"discover_source_url failed: {e}")
            url = None
        # Default to TaoStats chart page if nothing discovered
        if not url:
            url = self._default_taostats_chart_url(netuid)
        return self.refresh(netuid=netuid, source_url=url)

    def _discover_source_url(self, *, netuid: int, name: Optional[str] = None) -> Optional[str]:
        # 1) Try taostats page for this netuid and parse for outbound links (docs/website)
        taostats_url = f"https://taostats.io/subnets/{int(netuid)}"
        html = None
        # Try MCP fetch first
        if mcp_call_tool is not None and mcp_list_tools is not None:
            try:
                tl = mcp_list_tools() or {}
                names = [t.get("name") for t in (tl.get("tools") or [])]
                for cand in ("web.get", "web_read", "http_get", "fetch_url", "fetch-page"):
                    if cand in names:
                        res = mcp_call_tool(cand, {"url": taostats_url})
                        if res.get("success") and res.get("content"):
                            html = str(res.get("content"))
                            break
            except Exception:
                pass
        if html is None:
            try:
                import requests
                r = requests.get(taostats_url, timeout=6)
                if r.status_code == 200:
                    html = r.text
            except Exception:
                html = None
        candidates: list[str] = []
        if html:
            # Extract hrefs
            for m in re.finditer(r"href=\"(https?://[^\"#]+)\"", html, flags=re.IGNORECASE):
                link = m.group(1)
                if any(tok in link.lower() for tok in ("github", "docs", "readme", "notion", "substack", "medium", "mirror.xyz", "org", "io")):
                    candidates.append(link)
        best = self._pick_best_candidate(candidates, netuid=netuid, name=name)
        if best:
            return best
        # 2) MCP search
        if mcp_call_tool is not None and mcp_list_tools is not None:
            try:
                tl = mcp_list_tools() or {}
                names = [t.get("name") for t in (tl.get("tools") or [])]
                searchers = [
                    "web.search",
                    "search",
                    "duckduckgo.search",
                    "ddg.search",
                    "google.search",
                    "serpapi.search",
                ]
                tool = None
                for s in searchers:
                    if s in names:
                        tool = s
                        break
                query = f"Bittensor subnet {int(netuid)} documentation"
                if name:
                    query = f"Bittensor {name} subnet documentation"
                if tool:
                    res = mcp_call_tool(tool, {"query": query, "max_results": 5})
                    text = str(res.get("content") or "")
                    # Extract URLs in result text
                    for m in re.finditer(r"https?://[\w\-\./#%\?=&]+", text, flags=re.IGNORECASE):
                        link = m.group(0)
                        candidates.append(link)
                    best = self._pick_best_candidate(candidates, netuid=netuid, name=name)
                    if best:
                        return best
            except Exception as e:
                logger.warning(f"MCP search failed: {e}")
        # 3) Give up
        return None

    def _pick_best_candidate(self, urls: list[str], *, netuid: int, name: Optional[str]) -> Optional[str]:
        if not urls:
            return None
        scores: list[tuple[float, str]] = []
        for u in urls:
            lu = u.lower()
            s = 0.0
            if any(d in lu for d in ("github.com", "docs.", "readme", "notion", "substack", "mirror.xyz", "medium.com")):
                s += 1.0
            if "bittensor" in lu:
                s += 0.6
            if name and name.lower() in lu:
                s += 0.5
            if str(netuid) in lu:
                s += 0.3
            scores.append((s, u))
        scores.sort(reverse=True)
        return scores[0][1] if scores else None

    # ------------------------
    # Helpers
    # ------------------------
    def _default_taostats_chart_url(self, netuid: int) -> str:
        tmpl = get_services_config("urls.taostats_subnet_chart_url_template", "TAOSTATS_SUBNET_CHART_URL_TEMPLATE", "https://taostats.io/subnets/{SUBNET_ID}/chart")
        return tmpl.replace("${SUBNET_ID}", str(int(netuid))).replace("{SUBNET_ID}", str(int(netuid)))

    def _summarize_text(self, text: str, *, netuid: int, source_url: Optional[str]) -> Optional[str]:
        """Summarize scraped plain text using an LLM if available; fallback to heuristic."""
        try:
            # Prefer local LLM via Ollama if configured
            model = get_services_config("models.ollama_model_simple", "OLLAMA_MODEL_SIMPLE") or get_services_config("models.ollama_model", "OLLAMA_MODEL")
            if model:
                try:
                    from langchain_ollama import OllamaLLM as Ollama
                except Exception:
                    try:
                        from langchain_community.llms import Ollama  # type: ignore
                    except Exception:
                        Ollama = None  # type: ignore
                if Ollama is not None:
                    llm = Ollama(model=model)
                    prompt = (
                        "Summarize the following subnet webpage for a portfolio dashboard. "
                        "Highlight purpose, key metrics, and any notable risks in 3-5 bullets.\n\n"
                        f"URL: {source_url}\nSubnet: {netuid}\n\nText:\n" + text[:6000]
                    )
                    out = llm.invoke(prompt)
                    s = str(out).strip()
                    if s:
                        return s
        except Exception:
            pass
        # Heuristic fallback: first few sentences
        try:
            import re as _re
            sentences = _re.split(r"(?<=[.!?])\s+", text.strip())
            return " ".join(sentences[:5])
        except Exception:
            return text[:600]
