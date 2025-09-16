"""
TaoStats Scraping Tools

Scrapes sidebar metrics for Bittensor subnets from https://taostats.io using Playwright.
Exposes LangChain-style tools for discovery, scraping, and CSV writing to integrate
with the existing orchestrator and agents.

Requirements (runtime):
  pip install playwright
  python -m playwright install chromium
"""

from __future__ import annotations

import asyncio
import csv
import json
import os
import re
from dataclasses import dataclass, asdict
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
taostats_logger = get_logger("taostats_tools", extra={"service":"taostats"})

# Use the config-based logger instead of setup_logger
logger = taostats_logger

BASE = "https://taostats.io"
LISTING = f"{BASE}/subnets"

SIDEBAR_FIELDS = [
    "Emissions",
    "Root Proportion",
    "Emissions / Day",
    "Owner / Day",
    "Miner / Day",
    "Validator / Day",
    "Reg Cost",
    "Recycled / Day",
    "UIDs",
]

VALUE_PATTERN = re.compile(r"""
    (?:
        ^|\n|\r                               # start or newline
    )
    (?P<label>{label})(?:\s*?:?)?            # the label
    [^\S\r\n]*                                # optional whitespace
    (?P<value>
        [-+]?                                 # sign
        (?:\d{1,3}(?:,\d{3})*|\d+)?           # integer part
        (?:\.\d+)?                            # decimal
        (?:%|[kKmMbB]|/|[\u03C4\u03C4]?)?     # % or suffix or TAO symbol
        (?:\s*/\s*\d+)?                       # UIDs like 256/256
        |
        [\u03C4]\s*\S+                        # TAO symbol + number
        |
        [A-Za-z]+                             # fallback token like 'NA'
    )
""", re.VERBOSE)


def _playwright_available() -> bool:
    try:
        import playwright  # noqa: F401
        from playwright.async_api import async_playwright  # noqa: F401
        return True
    except Exception:
        return False


async def _get_text(page) -> str:
    body_text = await page.locator("body").inner_text()
    return body_text


async def _discover_subnet_ids(page) -> List[str]:
    await page.goto(LISTING, wait_until="domcontentloaded")
    await page.wait_for_timeout(1500)
    links = await page.eval_on_selector_all("a[href*='/subnets/']", "els => els.map(e => e.getAttribute('href'))")
    ids = set()
    for href in links:
        if not href:
            continue
        m = re.search(r"/subnets/(\d+)", href)
        if m:
            ids.add(m.group(1))
    return sorted(ids, key=lambda x: int(x))


async def _scrape_sidebar_for_subnet(page, subnet_id: str) -> Dict[str, Any]:
    url = f"{BASE}/subnets/{subnet_id}/chart"
    await page.goto(url, wait_until="domcontentloaded")
    await page.wait_for_timeout(1500)
    text = await _get_text(page)

    extracted: Dict[str, str] = {}
    for label in SIDEBAR_FIELDS:
        pattern = re.compile(VALUE_PATTERN.pattern.format(label=re.escape(label)), re.VERBOSE)
        m = pattern.search(text)
        if m:
            value = m.group("value").strip()
            value = re.sub(r"\s+", " ", value)
            extracted[label] = value
        else:
            m2 = re.search(re.escape(label) + r"\s+([^\n\r]+)", text)
            extracted[label] = m2.group(1).strip() if m2 else ""

    row = {"subnet_id": str(subnet_id), "url": url}
    for k in SIDEBAR_FIELDS:
        row[k] = extracted.get(k, "")
    return row


async def _scrape_many(subnet_ids: Optional[List[str]] = None, crawl_all: bool = False, headless: bool = True) -> List[Dict[str, Any]]:
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless)
        page = await browser.new_page()
        try:
            if crawl_all or not subnet_ids:
                ids = await _discover_subnet_ids(page)
            else:
                ids = [str(i) for i in subnet_ids]
            results: List[Dict[str, Any]] = []
            for sid in ids:
                try:
                    row = await _scrape_sidebar_for_subnet(page, sid)
                    results.append(row)
                except Exception as e:
                    results.append({"subnet_id": str(sid), "url": f"{BASE}/subnets/{sid}/chart", "error": str(e)})
            return results
        finally:
            await browser.close()


def _write_csv(rows: List[Dict[str, Any]], out_path: str) -> str:
    fieldnames = ["subnet_id", "url"] + SIDEBAR_FIELDS
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in rows:
            row = {"subnet_id": r.get("subnet_id", ""), "url": r.get("url", "")}
            for k in SIDEBAR_FIELDS:
                row[k] = r.get(k, "")
            writer.writerow(row)
    return os.path.abspath(out_path)


@_lc_tool
def taostats_discover_subnets() -> Dict[str, Any]:
    """
    Discover subnet IDs from the taostats /subnets listing page.
    Returns: {success, ids: [str], count}
    """
    if not _playwright_available():
        return {"success": False, "error": "Playwright not installed. Run: pip install playwright && python -m playwright install chromium"}
    try:
        async def _run():
            from playwright.async_api import async_playwright
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                page = await browser.new_page()
                try:
                    ids = await _discover_subnet_ids(page)
                    return ids
                finally:
                    await browser.close()
        ids = asyncio.run(_run())
        return {"success": True, "ids": ids, "count": len(ids)}
    except Exception as e:
        logger.error(f"discover_subnets failed: {e}")
        return {"success": False, "error": str(e)}


@_lc_tool
def discover_taostats_subnets() -> Dict[str, Any]:
    """
    Discover subnet IDs from taostats (alias for taostats_discover_subnets).
    Returns: {success, ids: [str], count}
    """
    return taostats_discover_subnets()


@_lc_tool
def taostats_scrape_subnets(
    subnet_ids: Optional[List[int]] = None,
    crawl_all: bool = False,
    headless: bool = True,
    out_csv_path: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Scrape taostats sidebar metrics for given subnets or crawl all.
    Returns {success, rows, count, csv_path?}.
    """
    if not _playwright_available():
        return {"success": False, "error": "Playwright not installed. Run: pip install playwright && python -m playwright install chromium"}
    try:
        ids = [int(i) for i in (subnet_ids or [])]
        rows = asyncio.run(_scrape_many(subnet_ids=[str(i) for i in ids] if ids else None, crawl_all=bool(crawl_all), headless=bool(headless)))
        payload: Dict[str, Any] = {"success": True, "rows": rows, "count": len(rows)}
        if out_csv_path:
            try:
                path = _write_csv(rows, out_csv_path)
                payload["csv_path"] = path
            except Exception as e:
                payload.setdefault("warnings", []).append(f"CSV write failed: {e}")
        return payload
    except Exception as e:
        logger.error(f"scrape_subnets failed: {e}")
        return {"success": False, "error": str(e)}


@_lc_tool
def taostats_write_csv(file_path: str, rows_json: Any) -> Dict[str, Any]:
    """
    Write scraped rows (list of dicts) to CSV at file_path.
    """
    try:
        if isinstance(rows_json, str):
            rows = json.loads(rows_json)
        else:
            rows = rows_json
        if not isinstance(rows, list):
            return {"success": False, "error": "rows_json must be a list of row dicts"}
        path = _write_csv(rows, file_path)
        return {"success": True, "csv_path": path, "count": len(rows)}
    except Exception as e:
        return {"success": False, "error": str(e)}
