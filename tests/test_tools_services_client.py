import json
from unittest.mock import patch, MagicMock

from tools.tools_services_client import (
    ohlc_run_now_tool,
    ohlc_backfill_tool,
    ohlc_backfill_preset_tool,
    ohlc_list_presets_tool,
    discord_send_file_tool,
    discord_send_message_tool,
    server_health_tool,
    server_health_checklist_tool,
    server_status_tool,
)


@patch('tools.tools_services_client.requests.post')
def test_ohlc_run_now_tool_ok(mock_post):
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"success": True, "status": "started"}
    mock_resp.raise_for_status.return_value = None
    mock_post.return_value = mock_resp

    res = ohlc_run_now_tool.invoke({}) if hasattr(ohlc_run_now_tool,'invoke') else ohlc_run_now_tool()
    assert res["success"] is True
    mock_post.assert_called()


@patch('tools.tools_services_client.requests.post')
def test_ohlc_backfill_tool_with_args(mock_post):
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"success": True, "task_id": "abc123"}
    mock_resp.raise_for_status.return_value = None
    mock_post.return_value = mock_resp

    res = ohlc_backfill_tool.invoke({
        "hours_from_end": 1,
        "res": "1m",
        "netuids": [83, 93],
        "parallelism": 2,
        "merge_to_db": True,
        "snapshot": False,
    })
    assert res["success"] is True
    assert "task_id" in res
    mock_post.assert_called()


@patch('tools.tools_services_client.requests.get')
def test_ohlc_list_presets_tool_ok(mock_get):
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"success": True, "presets": ["last_24h_1h"]}
    mock_resp.raise_for_status.return_value = None
    mock_get.return_value = mock_resp

    res = ohlc_list_presets_tool.invoke({}) if hasattr(ohlc_list_presets_tool,'invoke') else ohlc_list_presets_tool()
    assert res["success"] is True
    assert "presets" in res


@patch('tools.tools_services_client.requests.post')
def test_discord_send_file_tool_ok(mock_post):
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"success": True}
    mock_resp.raise_for_status.return_value = None
    mock_post.return_value = mock_resp

    res = discord_send_file_tool.invoke({"path": "analysis_ready/report.csv"})
    assert res["success"] is True
    mock_post.assert_called()


@patch('tools.tools_services_client.requests.post')
def test_discord_send_message_tool_ok(mock_post):
    mock_resp = MagicMock()
    mock_resp.json.return_value = {"success": True}
    mock_resp.raise_for_status.return_value = None
    mock_post.return_value = mock_resp

    res = discord_send_message_tool.invoke({"message": "hello world"})
    assert res["success"] is True
    mock_post.assert_called()


@patch('tools.tools_services_client.requests.get')
def test_server_health_tools_ok(mock_get):
    mock_resp = MagicMock(); mock_resp.raise_for_status.return_value=None
    mock_resp.json.return_value = {"success": True, "service": "ok"}
    mock_get.return_value = mock_resp
    assert server_health_tool.invoke({})["success"] is True

    mock_resp.json.return_value = {"success": True, "items": []}
    assert server_health_checklist_tool.invoke({})["success"] is True

    mock_resp.json.return_value = {"success": True, "status": {}}
    assert server_status_tool.invoke({})["success"] is True
