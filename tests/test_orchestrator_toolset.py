"""
Tests for orchestrator tool inclusion.

Validates that the orchestrator exposes a minimal core toolset by default,
and can be configured (via env) to include an expanded set of helpful tools
such as file exploration and server health/OHLC route helpers.
"""

from __future__ import annotations

import os
import importlib

import pytest


def tool_names(tools):
    names = []
    for t in tools or []:
        n = getattr(t, "name", None) or getattr(t, "__name__", None) or str(t)
        names.append(n)
    return set(names)


def _service_tools_importable() -> bool:
    try:
        importlib.import_module("tools.tools_services_client")
        return True
    except Exception:
        return False


def test_orchestrator_minimal_toolset_has_core_tools(monkeypatch):
    # Ensure extras are disabled
    monkeypatch.delenv("ORCHESTRATOR_INCLUDE_EXTRA_TOOLS", raising=False)

    from agents.orchestrator_agent import get_orchestrator_tools

    tools = get_orchestrator_tools(include_extra_tools=False)
    names = tool_names(tools)

    # Core discovery and delegation
    assert "list_available_agents" in names
    assert "get_agent_capabilities" in names
    assert "list_workflow_templates" in names
    assert "execute_agent_command" in names

    # Enhanced workflow helpers
    assert "create_workflow_state_enhanced" in names
    assert "execute_workflow_step_enhanced" in names
    assert "get_workflow_status_enhanced" in names
    assert "get_workflow_progress_stream" in names
    assert "format_output_for_frontend" in names

    # Minimal set should NOT include file/service helpers by default
    assert "explore_directory" not in names
    assert "find_files_by_pattern" not in names
    assert "check_file_exists" not in names
    assert "list_active_workflows" not in names
    assert "server_health_tool" not in names


def test_orchestrator_maximal_toolset_includes_extras(monkeypatch):
    # Enable extras via env
    monkeypatch.setenv("ORCHESTRATOR_INCLUDE_EXTRA_TOOLS", "1")

    from agents.orchestrator_agent import get_orchestrator_tools

    tools = get_orchestrator_tools(include_extra_tools=None)  # pick up env
    names = tool_names(tools)

    # Core is still present
    for required in [
        "list_available_agents",
        "get_agent_capabilities",
        "list_workflow_templates",
        "execute_agent_command",
        "create_workflow_state_enhanced",
        "execute_workflow_step_enhanced",
        "get_workflow_status_enhanced",
        "get_workflow_progress_stream",
        "format_output_for_frontend",
    ]:
        assert required in names

    # File and workflow helpers included in expanded set
    assert "explore_directory" in names
    assert "find_files_by_pattern" in names
    assert "check_file_exists" in names
    assert "list_active_workflows" in names

    # Service route tools are optional depending on availability
    if _service_tools_importable():
        for tname in [
            "server_health_tool",
            "server_health_checklist_tool",
            "server_status_tool",
            "ohlc_run_now_tool",
            "ohlc_backfill_tool",
            "ohlc_backfill_preset_tool",
            "ohlc_list_presets_tool",
        ]:
            assert tname in names

