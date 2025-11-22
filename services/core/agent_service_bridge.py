#!/usr/bin/env python3
from __future__ import annotations

"""
Agent-Service Bridge

Provides a helper to execute agent commands with enriched service context
(service health and available services) injected into the workflow context.

Intended to unify how routes and background jobs invoke agents.
"""

from typing import Any, Dict, Optional

from config.logging_config import get_logger

logger = get_logger("agent_service_bridge")


class AgentNotFoundError(Exception):
    pass


class AgentServiceBridge:
    def __init__(self):
        pass

    def _get_service_health(self) -> Dict[str, Any]:
        try:
            # Reuse existing health aggregation used by /api/health
            from server.routes.health import _collect_service_health  # type: ignore
            return _collect_service_health() or {}
        except Exception as e:
            logger.warning(f"Failed to collect service health for agent context: {e}")
            return {}

    def _get_available_services(self) -> list[str]:
        try:
            from services.service_registry import get_service_registry
            return list((get_service_registry().get_all_services() or {}).keys())
        except Exception:
            return []

    def execute_agent_with_services(
        self,
        *,
        agent_name: str,
        command: str,
        context: Optional[Dict[str, Any]] = None,
        parameters: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Execute an agent command with enriched service-aware context."""
        try:
            from tools.tools_orchestrator import execute_agent_command  # lazy import
        except Exception as e:
            raise RuntimeError(f"Orchestrator tools unavailable: {e}")

        enriched_ctx = {
            **(context or {}),
            'service_health': self._get_service_health(),
            'available_services': self._get_available_services(),
        }

        payload = {
            'agent_name': agent_name,
            'command': command,
            'parameters': parameters or {},
            'workflow_context': enriched_ctx,
        }

        try:
            from tools.tool_invoke import call_tool
            return call_tool(execute_agent_command, payload)
        except Exception as e:
            logger.error(f"Failed to execute agent '{agent_name}' with command '{command}': {e}")
            return {'success': False, 'error': str(e)}
