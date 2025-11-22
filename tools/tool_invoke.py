"""
Lightweight helpers to call functions that may be decorated as LangChain tools.

Many modules expose functions decorated with `@_lc_tool` which, when
LangChain is available, wrap the function and add a `.invoke(payload)` API.

These helpers normalize calls so code can work whether or not the decorated
object exposes `.invoke`. They also include a fallback for legacy call-sites
that expect a single positional dict argument.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, Optional


def call_tool(func: Callable[..., Any], payload: Optional[Dict[str, Any]] = None, /, **kwargs: Any) -> Any:
    """Call a possibly-decorated tool function with a dict payload.

    Behavior:
    - If `func` has a callable `.invoke`, call `func.invoke(payload)`.
    - Else try `func(**payload)` (standard kwargs call).
    - If that raises TypeError (legacy style), try `func(payload)` as a single positional arg.

    Args:
      func: target function/tool
      payload: optional dict payload; if None, kwargs are used
      **kwargs: convenience to pass fields without building a dict

    Returns: underlying function result
    """
    data: Dict[str, Any] = payload if payload is not None else dict(kwargs)
    inv = getattr(func, "invoke", None)
    if callable(inv):
        return inv(data)
    try:
        return func(**data)
    except TypeError:
        # Some legacy tools expect a single dict positional argument
        return func(data)


def call_tool_noargs(func: Callable[..., Any]) -> Any:
    """Call a possibly-decorated tool with no arguments.

    - If `func.invoke` exists, call with empty dict.
    - Else call without arguments.
    """
    inv = getattr(func, "invoke", None)
    if callable(inv):
        return inv({})
    return func()

