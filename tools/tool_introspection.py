from __future__ import annotations

import importlib
import inspect
import pkgutil
from typing import Any, Dict, List, Optional

from config.logging_config import get_logger


logger = get_logger("tools.introspect", extra={"service": "tools"})


def _iter_tool_modules() -> List[str]:
    import tools as _tools_pkg
    mods: List[str] = []
    for m in pkgutil.iter_modules(_tools_pkg.__path__, _tools_pkg.__name__ + "."):
        name = m.name
        # Focus on tool modules; skip large orchestrator and heavy ones selectively
        if name.rsplit(".", 1)[-1].startswith("tools_"):
            mods.append(name)
    return mods


def _summarize_callable(obj: Any) -> Optional[Dict[str, Any]]:
    if not callable(obj):
        return None
    try:
        sig = inspect.signature(obj)
    except Exception:
        return None
    # Accept plain functions; skip classes/methods
    if isinstance(obj, type):
        return None
    doc = (inspect.getdoc(obj) or "").splitlines()[:1]
    return {
        "name": getattr(obj, "name", getattr(obj, "__name__", "unknown")),
        "params": [str(p) for p in sig.parameters.values()],
        "doc": doc[0] if doc else "",
    }


def list_tool_summaries(query: Optional[str] = None, limit: int = 25) -> List[Dict[str, Any]]:
    out: List[Dict[str, Any]] = []
    for modname in _iter_tool_modules():
        try:
            mod = importlib.import_module(modname)
        except Exception:
            continue
        for _, obj in inspect.getmembers(mod):
            row = _summarize_callable(obj)
            if not row:
                continue
            if query and query.lower() not in row["name"].lower():
                continue
            out.append(row)
            if len(out) >= limit:
                return out
    return out


def make_example_call(name: str, params: List[str]) -> str:
    # Build a simple example with placeholder values
    args = []
    for p in params:
        if "user_id" in p:
            args.append("user_id='123456789'")
        elif ": int" in p or "=0" in p or ":float" in p:
            args.append(p.split(":")[0] + "=1")
        elif ": str" in p:
            args.append(p.split(":")[0] + "='value'")
        else:
            name_only = p.split("=")[0].strip()
            if name_only.startswith("*"):
                continue
            args.append(f"{name_only}=...")
    return f"{name}({', '.join(args)})"

