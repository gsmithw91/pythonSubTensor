"""
Log analysis tools

Deterministic helpers to summarize recent errors/warnings, discover startup issues,
and search across log files under the repo's logs/ directory. Designed for use by
an agent or REST endpoints without requiring LLMs.
"""

from __future__ import annotations

import os
import re
import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

try:
    from langchain_core.tools import tool
except Exception:
    def tool(func):
        return func


LOG_DIR = Path("logs")


def _list_log_files(base_dir: str | Path = LOG_DIR, allow_json: bool = True, max_files: int = 50) -> List[Path]:
    p = Path(base_dir)
    if not p.exists():
        return []
    files: List[Path] = []
    for child in p.iterdir():
        if child.is_file() and (child.suffix in (".log",) or (allow_json and child.suffix == ".json")):
            files.append(child)
    # sort by mtime desc
    files.sort(key=lambda fp: fp.stat().st_mtime, reverse=True)
    return files[:max_files]


def _tail_lines(path: Path, max_lines: int = 500) -> List[str]:
    try:
        with open(path, 'r', errors='ignore') as f:
            lines = f.readlines()
        if max_lines <= 0:
            return lines
        return lines[-max_lines:]
    except Exception:
        return []


def _parse_level(line: str) -> Optional[str]:
    # Common formats: "YYYY-MM-DD HH:MM:SS,ms LEVEL name - message", JSON lines
    try:
        if ' INFO ' in line:
            return 'INFO'
        if ' WARNING ' in line or ' WARN ' in line:
            return 'WARNING'
        if ' ERROR ' in line:
            return 'ERROR'
        if ' EXCEPTION ' in line or 'Traceback (most recent call last):' in line:
            return 'ERROR'
        # JSON case
        if line.lstrip().startswith('{'):
            try:
                obj = json.loads(line)
                lvl = obj.get('level') or obj.get('lvl')
                if isinstance(lvl, str):
                    return lvl.upper()
            except Exception:
                pass
    except Exception:
        pass
    return None


def _normalize_message(line: str) -> str:
    # Strip timestamps and request_id-like tokens to group similar messages
    s = re.sub(r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}:\d{2}[,\.]?\d*", "", line)
    s = re.sub(r"request_id=[a-f0-9\-]{8,}", "request_id=<id>", s, flags=re.I)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _suggestion_for(message: str) -> Optional[str]:
    m = message.lower()
    if 'failed to start discordbotservice' in m or 'discord.py is not installed' in m:
        return "Verify ENABLE_DISCORD_BOT=1 and DISCORD_TOKEN set; install discord.py if missing"
    if 'failed to start pricealertservice' in m:
        return "Set ENABLE_PRICE_ALERT_SERVICE=1 and DISCORD_ALERT_CHANNEL_ID; check network and taostats availability"
    if 'failed to start allsubnetsalertservice' in m:
        return "Set ENABLE_ALL_SUBNET_ALERT_SERVICE=1 and DISCORD_ALL_SUBNET_ALERT_CHANNEL_ID"
    if 'connection refused' in m and '11434' in m:
        return "Ollama not reachable. Start ollama or set PRICE_ALERT_USE_ALERT_AGENT=0 to avoid LLM formatting"
    if 'permission' in m and 'discord' in m:
        return "Check bot permissions for the target channel (send messages, embeds)"
    if 'file not found' in m or 'no such file or directory' in m:
        return "Verify file paths and ensure required directories exist under data/ or logs/"
    return None


@tool
def logs_recent_summary(
    base_dir: str = "logs",
    levels: Optional[List[str]] = None,
    lookback_minutes: int = 180,
    max_files: int = 20,
    max_lines_per_file: int = 800
) -> Dict[str, Any]:
    """
    Summarize recent log issues across log files.

    Args:
        base_dir: Logs directory (default 'logs')
        levels: Filter levels (e.g., ['ERROR','WARNING'])
        lookback_minutes: Only include lines modified within this window
        max_files: Max number of files to scan (newest first)
        max_lines_per_file: Tail lines per file for scanning

    Returns: dict with issues grouped by normalized message and suggested actions
    """
    try:
        lvls = [s.upper() for s in (levels or ['ERROR', 'WARNING'])]
        files = _list_log_files(base_dir, allow_json=True, max_files=max_files)
        cutoff = datetime.now().timestamp() - (lookback_minutes * 60)
        issues: Dict[str, Dict[str, Any]] = {}
        files_scanned = 0
        for fp in files:
            try:
                if fp.stat().st_mtime < cutoff:
                    continue
            except Exception:
                pass
            lines = _tail_lines(fp, max_lines=max_lines_per_file)
            files_scanned += 1
            for line in lines:
                lvl = _parse_level(line)
                if lvls and (lvl or 'INFO') not in lvls:
                    continue
                norm = _normalize_message(line)
                if not norm:
                    continue
                item = issues.setdefault(norm, {"count": 0, "level": lvl or 'INFO', "samples": [], "files": set()})
                item["count"] += 1
                if len(item["samples"]) < 3:
                    item["samples"].append(line.strip()[:300])
                item["files"].add(str(fp))
        # Build output list
        results: List[Dict[str, Any]] = []
        for msg, data in sorted(issues.items(), key=lambda kv: kv[1]["count"], reverse=True):
            sugg = _suggestion_for(msg)
            results.append({
                "message": msg,
                "level": data.get("level"),
                "count": data.get("count", 0),
                "files": sorted(list(data.get("files", []))),
                "samples": data.get("samples", []),
                "suggestion": sugg,
            })
        return {
            "success": True,
            "files_scanned": files_scanned,
            "issues": results[:200],
            "lookback_minutes": lookback_minutes,
        }
    except Exception as e:
        return {"success": False, "error": str(e)}


@tool
def logs_startup_issues(
    base_dir: str = "logs",
    lookback_minutes: int = 180
) -> Dict[str, Any]:
    """
    Extract probable startup issues (e.g., 'Failed to start ...', tracebacks) from server and service logs.

    Returns: dict with issues and actionable suggestions.
    """
    try:
        files = _list_log_files(base_dir, allow_json=True, max_files=30)
        cutoff = datetime.now().timestamp() - (lookback_minutes * 60)
        patterns = [
            re.compile(r"Failed to start .*?: (.*)", re.I),
            re.compile(r"Traceback \(most recent call last\):"),
            re.compile(r"Exception|ERROR", re.I),
        ]
        findings: List[Dict[str, Any]] = []
        for fp in files:
            try:
                if fp.stat().st_mtime < cutoff:
                    continue
            except Exception:
                pass
            lines = _tail_lines(fp, max_lines=600)
            for i, line in enumerate(lines):
                hit = None
                for pat in patterns:
                    if pat.search(line):
                        hit = line.strip()
                        break
                if not hit:
                    continue
                msg = _normalize_message(hit)
                sugg = _suggestion_for(msg)
                ctx = [lines[j].strip() for j in range(max(0, i-2), min(len(lines), i+3))]
                findings.append({
                    "file": str(fp),
                    "message": msg,
                    "context": ctx,
                    "suggestion": sugg,
                })
        return {"success": True, "issues": findings[:200]}
    except Exception as e:
        return {"success": False, "error": str(e)}


@tool
def logs_search(
    pattern: str,
    base_dir: str = "logs",
    max_results: int = 200,
    case_insensitive: bool = True
) -> Dict[str, Any]:
    """
    Search logs for a regex pattern and return matching lines with file references.
    """
    try:
        flags = re.I if case_insensitive else 0
        rx = re.compile(pattern, flags)
        files = _list_log_files(base_dir, allow_json=True, max_files=50)
        matches: List[Dict[str, Any]] = []
        for fp in files:
            lines = _tail_lines(fp, max_lines=1000)
            for i, line in enumerate(lines):
                if rx.search(line):
                    matches.append({
                        "file": str(fp),
                        "line_number": i,
                        "line": line.strip()
                    })
                    if len(matches) >= max_results:
                        break
            if len(matches) >= max_results:
                break
        return {"success": True, "pattern": pattern, "matches": matches, "total": len(matches)}
    except re.error as e:
        return {"success": False, "error": f"Invalid regex: {e}"}
    except Exception as e:
        return {"success": False, "error": str(e)}

