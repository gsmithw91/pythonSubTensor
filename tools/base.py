from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional

from config.logging_config import get_logger


logger = get_logger("tools.base", extra={"service": "tools"})


@dataclass
class ToolResult:
    status: str  # ok|error
    data: Optional[Dict[str, Any]] = None
    errors: Optional[list[str]] = None
    meta: Optional[Dict[str, Any]] = None


class BaseTool:
    name: str = "unnamed"
    schema: Dict[str, Any] = {}

    def run(self, input: Dict[str, Any], ctx: Optional[Dict[str, Any]] = None) -> ToolResult:  # noqa: A003 - keep 'input' for tool parity
        raise NotImplementedError


_REGISTRY: Dict[str, Callable[[Dict[str, Any]], Any]] = {}


def register_tool(name: str, fn: Callable[[Dict[str, Any]], Any]) -> None:
    _REGISTRY[name] = fn
    logger.info(f"registered tool {name}")


def get_tool(name: str) -> Optional[Callable[[Dict[str, Any]], Any]]:
    return _REGISTRY.get(name)


def list_tools() -> list[str]:
    return sorted(_REGISTRY.keys())

