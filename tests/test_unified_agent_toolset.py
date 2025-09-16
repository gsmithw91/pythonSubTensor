"""
Tests for the unified agent toolset (agents/unified_bittensor_agent.py).

Goal: ensure the unified agent exposes a broad set of tools and that
core tools across categories are actually bindable.
"""

from __future__ import annotations

import importlib


def test_unified_toolset_includes_core_and_is_large():
    from agents.unified_bittensor_agent import get_unified_toolset_summary

    summary = get_unified_toolset_summary()
    included = set(summary["included_names"])  # type: ignore

    # Basic sanity: we include a large set of tools
    assert summary["included_count"] >= 35  # generous floor across categories

    # Core data collection
    assert "fetch_subnets_live" in included
    assert "fetch_subnet_ohlc_last_hours" in included
    assert "upsert_subnet_ohlc_last_hours_to_db" in included
    assert "handle_ohlc_request" in included

    # Portfolio & staking
    assert "get_portfolio_status" in included
    assert "btcli_stake_list" in included
    assert "batch_stake_add" in included

    # Strategy & analysis
    assert "generate_investment_strategy" in included
    assert "load_csv_data" in included
    assert "correlation_analysis" in included

    # Decision & risk
    assert "validate_decision_criteria" in included
    assert "assess_portfolio_risk" in included

    # Database & registry
    assert "execute_sql_query" in included
    assert "get_subnet_registry" in included

    # Utilities
    assert "discover_available_files" in included
    assert "parse_time_window" in included


def test_unified_toolset_includes_service_routes_when_available():
    # Only assert service tools if module is importable in this environment
    try:
        importlib.import_module("tools.tools_services_client")
    except Exception:
        return

    from agents.unified_bittensor_agent import get_unified_toolset_summary

    summary = get_unified_toolset_summary()
    included = set(summary["included_names"])  # type: ignore

    # Service route tools
    for name in [
        "ohlc_run_now_tool",
        "ohlc_backfill_tool",
        "ohlc_backfill_preset_tool",
        "ohlc_list_presets_tool",
        "server_health_tool",
        "server_health_checklist_tool",
        "server_status_tool",
    ]:
        assert name in included

