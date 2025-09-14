from __future__ import annotations

import builtins
import types
import time as _time
import sqlite3
import os
import tempfile
import pytest


def _run_cli_with_inputs(monkeypatch, inputs):
    # Cycle through provided inputs then raise KeyboardInterrupt to exit
    iterator = iter(inputs)

    def fake_input(prompt: str = ""):
        try:
            return next(iterator)
        except StopIteration:
            raise KeyboardInterrupt()

    monkeypatch.setattr(builtins, "input", fake_input)

    # Avoid building real LLM/graph
    import agents.data_agent as da
    monkeypatch.setattr(da, "build_data_agent", lambda: None)
    return da


def test_cli_save_tao_ohlc_to_db(monkeypatch, capsys, tmp_path):
    # Prepare temp DB path via config loader
    db_path = tmp_path / "market_data.db"

    import agents.data_agent as da
    def fake_load_config():
        return {"database": {"ohlc_db_path": str(db_path)}}
    monkeypatch.setattr(da, "load_config", fake_load_config)

    # Record calls
    calls = {}

    # Patch TAO save and DB import
    def fake_save_tao_ohlc_csv(**kwargs):
        calls["save_tao_ohlc_csv"] = kwargs
        # return path like tool does
        return {"success": True, "file_path": "data/taoOHLC/tao_1m_24h_test.csv", "rows_written": 10}

    def fake_ohlc_import_csvs(**kwargs):
        calls["ohlc_import_csvs"] = kwargs
        return {"success": True, "inserted": 10, "table": "ohlc_1m"}

    monkeypatch.setattr("tools.tools_tao.save_tao_ohlc_csv", fake_save_tao_ohlc_csv, raising=False)
    monkeypatch.setattr("tools.tools_ohlc_db.ohlc_import_csvs", fake_ohlc_import_csvs, raising=False)

    da = _run_cli_with_inputs(monkeypatch, [
        "save tao ohlc last 24h 1m to db",
    ])

    # Run once; run_cli will exit after input raises and is handled internally
    da.run_cli()

    # Assertions
    assert calls["save_tao_ohlc_csv"]["period"] == "1m"
    assert calls["save_tao_ohlc_csv"]["hours_from_end"] == 24
    assert calls["ohlc_import_csvs"]["interval"] == "1m"
    assert calls["ohlc_import_csvs"]["db_path"] == str(db_path)


def test_cli_backfill_import_all_subnets(monkeypatch, capsys, tmp_path):
    # Temp DB path
    db_path = tmp_path / "market_data.db"

    import agents.data_agent as da
    def fake_load_config():
        return {"database": {"ohlc_db_path": str(db_path)}}
    monkeypatch.setattr(da, "load_config", fake_load_config)

    calls = {}
    def fake_all_import(**kwargs):
        calls["payload"] = kwargs
        return {"success": True, "task_id": "TASK999", "status": "started"}

    monkeypatch.setattr("tools.tools_subnet.save_all_subnets_ohlc_data_and_import", fake_all_import, raising=False)

    da = _run_cli_with_inputs(monkeypatch, [
        "backfill import all subnets last 6 hours 5m",
    ])

    da.run_cli()

    p = calls["payload"]
    assert p["hours_from_end"] == 6
    assert p["res"] == "5m"
    assert p["db_path"] == str(db_path)


def test_cli_fetch_subnet_ohlc_last_minutes(monkeypatch, capsys, tmp_path):
    # Fix time for deterministic start/end
    fixed_now = 1_700_000_000
    monkeypatch.setattr(_time, "time", lambda: fixed_now)

    # Config DB (not used here but CLI prints it)
    db_path = tmp_path / "market_data.db"
    import agents.data_agent as da
    def fake_load_config():
        return {"database": {"ohlc_db_path": str(db_path)}}
    monkeypatch.setattr(da, "load_config", fake_load_config)

    calls = {}
    def fake_fetch_subnet_ohlc(**kwargs):
        calls["payload"] = kwargs
        return {"success": True, "count": 15}

    monkeypatch.setattr("tools.tools_subnet.fetch_subnet_ohlc", fake_fetch_subnet_ohlc, raising=False)

    da = _run_cli_with_inputs(monkeypatch, [
        "fetch ohlc last 15 minutes for subnet 52",
    ])

    da.run_cli()

    p = calls["payload"]
    assert p["netuid"] == 52
    assert p["res"] == "60"  # per-minute
    assert p["end_unix"] == fixed_now
    assert p["start_unix"] == fixed_now - 15 * 60
