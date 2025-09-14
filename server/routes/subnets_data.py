from __future__ import annotations

from typing import Any, Dict, List

from flask import Blueprint, jsonify, request

from config.logging_config import get_logger


bp_subnets_data = Blueprint("subnets_data", __name__, url_prefix="/api")
logger = get_logger("routes.subnets_data", extra={"service": "routes.subnets_data"})


# ----- Subnet registry endpoints -----

@bp_subnets_data.get("/subnets/registry")
def subnet_registry():
    try:
        from tools.tools_subnet_registry_db import get_subnet_registry as _subnet_registry_all
        res = _subnet_registry_all()
        return jsonify({"success": bool(res.get("success", True)), "rows": res.get("rows", [])})
    except Exception as e:  # noqa: BLE001
        logger.error(f"subnet registry failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 503


@bp_subnets_data.get("/subnets/name-map")
def subnet_name_map():
    try:
        from tools.tools_subnet_registry_db import get_subnet_name_map as _subnet_name_map
        res = _subnet_name_map()
        return jsonify({"success": True, "mapping": res.get("mapping", {}), "count": res.get("count", 0)})
    except Exception as e:  # noqa: BLE001
        logger.error(f"subnet name map failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 503


@bp_subnets_data.get("/subnets/registry/<int:netuid>")
def subnet_registry_one(netuid: int):
    try:
        from tools.tools_subnet_registry_db import get_subnet_by_netuid as _subnet_registry_one
        res = _subnet_registry_one(netuid)
        return jsonify({"success": bool(res.get("success", True)), "rows": res.get("rows", [])})
    except Exception as e:  # noqa: BLE001
        logger.error(f"subnet registry one failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 503


@bp_subnets_data.post("/subnets/refresh")
def subnet_registry_refresh():
    try:
        from tools.tools_btcli import btcli_subnet_list as _btcli_subnet_list
        res = _btcli_subnet_list.invoke({}) if hasattr(_btcli_subnet_list, 'invoke') else _btcli_subnet_list()  # type: ignore[attr-defined]
        ok = isinstance(res, dict) and bool(res.get('rows'))
        return jsonify({"success": ok, "rows": (res or {}).get("rows", []), "count": len((res or {}).get("rows", []))})
    except Exception as e:  # noqa: BLE001
        logger.error(f"subnet registry refresh failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 503


# ----- Subnet/TAO preview + batch endpoints -----

@bp_subnets_data.get("/subnets/ohlc/preview")
def subnet_ohlc_preview():
    try:
        from tools.tools_subnet import fetch_subnet_ohlc_last_hours
        netuid = request.args.get('netuid', type=int)
        hours = request.args.get('hours_from_end', default=24, type=int)
        res = request.args.get('res', default='1h', type=str)
        if netuid is None:
            return jsonify({"success": False, "error": "'netuid' is required"}), 400
        tool = fetch_subnet_ohlc_last_hours
        result = tool.invoke({"netuid": int(netuid), "hours_from_end": int(hours), "res": res}) if hasattr(tool, 'invoke') else tool(int(netuid), int(hours), res)
        return jsonify(result)
    except Exception as e:  # noqa: BLE001
        logger.error(f"subnet OHLC preview failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 503


@bp_subnets_data.get("/subnets/history/preview")
def subnet_history_preview():
    try:
        from tools.tools_subnet import fetch_subnet_pool_history
        netuid = request.args.get('netuid', type=int)
        limit = request.args.get('limit', default=200, type=int)
        before_block = request.args.get('before_block', default=None, type=int)
        if netuid is None:
            return jsonify({"success": False, "error": "'netuid' is required"}), 400
        tool = fetch_subnet_pool_history
        rows = tool.invoke({"netuid": int(netuid), "limit": int(limit), "before_block": before_block}) if hasattr(tool, 'invoke') else tool(int(netuid), int(limit), before_block)
        return jsonify({"success": True, "netuid": int(netuid), "count": len(rows) if isinstance(rows, list) else 0, "rows": rows})
    except Exception as e:  # noqa: BLE001
        logger.error(f"subnet history preview failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 503


@bp_subnets_data.get("/subnets/live/preview")
def subnets_live_preview():
    try:
        from tools.tools_subnet import fetch_subnets_live
        limit = request.args.get('limit', default=None, type=int)
        rows = fetch_subnets_live.invoke({}) if hasattr(fetch_subnets_live, 'invoke') else fetch_subnets_live()
        if isinstance(limit, int) and limit > 0:
            rows = rows[:limit]
        return jsonify({"success": True, "count": len(rows), "rows": rows})
    except Exception as e:  # noqa: BLE001
        logger.error(f"subnets live preview failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 503


@bp_subnets_data.get("/tao/ohlc/preview")
def tao_ohlc_preview():
    try:
        from tools.tools_tao import fetch_tao_ohlc_last_hours
        hours = request.args.get('hours_from_end', default=168, type=int)
        period = request.args.get('period', default='1h', type=str)
        limit = request.args.get('limit', default=200, type=int)
        rows = fetch_tao_ohlc_last_hours.invoke({"hours_from_end": int(hours), "period": period, "limit": int(limit)}) if hasattr(fetch_tao_ohlc_last_hours, 'invoke') else fetch_tao_ohlc_last_hours(int(hours), period, int(limit))
        return jsonify({"success": True, "count": len(rows) if isinstance(rows, list) else 0, "rows": rows})
    except Exception as e:  # noqa: BLE001
        logger.error(f"TAO OHLC preview failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 503


@bp_subnets_data.get("/tao/live/preview")
def tao_live_preview():
    try:
        from tools.tools_tao import fetch_tao_live
        data = fetch_tao_live.invoke({}) if hasattr(fetch_tao_live, 'invoke') else fetch_tao_live()
        return jsonify({"success": True, "data": data})
    except Exception as e:  # noqa: BLE001
        logger.error(f"TAO live preview failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 503


@bp_subnets_data.post("/subnets/ohlc/batch_last_hours")
def subnets_ohlc_batch_last_hours():
    try:
        from tools.tools_subnet import save_multi_subnet_ohlc_last_hours_csv
        data = request.get_json(force=True) or {}
        netuids = data.get('netuids') or []
        hours = int(data.get('hours_from_end') or 24)
        res = data.get('res', '1h')
        filename_template = data.get('filename_template')
        parallelism = int(data.get('parallelism') or 4)
        window_seconds = int(data.get('window_seconds') or 7*24*3600)
        if not isinstance(netuids, list) or not netuids:
            return jsonify({"success": False, "error": "'netuids' must be a non-empty list"}), 400
        tool = save_multi_subnet_ohlc_last_hours_csv
        result = tool.invoke({
            "netuids": netuids,
            "hours_from_end": hours,
            "res": res,
            "filename_template": filename_template,
            "parallelism": parallelism,
            "window_seconds": window_seconds,
        }) if hasattr(tool, 'invoke') else tool(
            netuids=netuids,
            hours_from_end=hours,
            res=res,
            filename_template=filename_template,
            parallelism=parallelism,
            window_seconds=window_seconds,
        )
        return jsonify(result)
    except Exception as e:  # noqa: BLE001
        logger.error(f"OHLC batch failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 503


@bp_subnets_data.post("/subnets/history/batch")
def subnets_history_batch():
    try:
        from tools.tools_subnet import save_multi_subnet_pool_history_csv
        data = request.get_json(force=True) or {}
        netuids = data.get('netuids') or []
        per_page = int(data.get('per_page') or 200)
        max_pages = int(data.get('max_pages') or 50)
        start_before_block = data.get('start_before_block')
        resolve_latest = bool(data.get('resolve_latest') or False)
        filename_template = data.get('filename_template')
        parallelism = int(data.get('parallelism') or 4)
        per_call_delay = float(data.get('per_call_delay') or 0.0)
        if not isinstance(netuids, list) or not netuids:
            return jsonify({"success": False, "error": "'netuids' must be a non-empty list"}), 400
        tool = save_multi_subnet_pool_history_csv
        result = tool.invoke({
            "netuids": netuids,
            "per_page": per_page,
            "max_pages": max_pages,
            "start_before_block": start_before_block,
            "resolve_latest": resolve_latest,
            "filename_template": filename_template,
            "parallelism": parallelism,
            "per_call_delay": per_call_delay,
        }) if hasattr(tool, 'invoke') else tool(
            netuids=netuids,
            per_page=per_page,
            max_pages=max_pages,
            start_before_block=start_before_block,
            resolve_latest=resolve_latest,
            filename_template=filename_template,
            parallelism=parallelism,
            per_call_delay=per_call_delay,
        )
        return jsonify(result)
    except Exception as e:  # noqa: BLE001
        logger.error(f"history batch failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 503

