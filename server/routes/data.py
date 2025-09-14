from __future__ import annotations

from typing import Any, Dict, List, Optional

from flask import Blueprint, jsonify, request

from config.logging_config import get_logger

bp_data = Blueprint("data", __name__, url_prefix="/api/data")
logger = get_logger("routes.data", extra={"service": "routes.data"})

# -------- OHLC folder/file management --------

@bp_data.get("/ohlc/folder/status")
def ohlc_folder_status():
    try:
        from tools.tools_ohlc_manager import analyze_ohlc_folder_status as _status
        inv = getattr(_status, 'invoke', None)
        res = inv({}) if callable(inv) else _status()
        return jsonify(res)
    except Exception as e:  # noqa: BLE001
        logger.error(f"ohlc folder status failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_data.post("/tasks/cancel")
def task_cancel():
    try:
        from tools.background_task_manager import cancel_task as _cancel
        data = request.get_json(force=True) or {}
        task_id = data.get('task_id')
        if not task_id:
            return jsonify({"success": False, "error": "task_id is required"}), 400
        ok = _cancel(task_id)
        if not ok:
            return jsonify({"success": False, "error": "task not found or not cancelable", "task_id": task_id}), 404
        return jsonify({"success": True, "task_id": task_id})
    except Exception as e:  # noqa: BLE001
        logger.error(f"task cancel failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_data.post("/ohlc/cleanup/empty")
def ohlc_cleanup_empty():
    try:
        from tools.tools_ohlc_manager import cleanup_empty_ohlc_files as _cleanup
        data = request.get_json(force=True) or {}
        dry_run = bool(data.get('dry_run', True))
        inv = getattr(_cleanup, 'invoke', None)
        res = inv({"dry_run": dry_run}) if callable(inv) else _cleanup(dry_run=dry_run)
        return jsonify(res)
    except Exception as e:  # noqa: BLE001
        logger.error(f"ohlc cleanup empty failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_data.post("/ohlc/cleanup/old")
def ohlc_cleanup_old():
    try:
        from tools.tools_ohlc_manager import cleanup_old_ohlc_files as _cleanup_old
        data = request.get_json(force=True) or {}
        days_old = int(data.get('days_old', 7))
        dry_run = bool(data.get('dry_run', True))
        inv = getattr(_cleanup_old, 'invoke', None)
        res = inv({"days_old": days_old, "dry_run": dry_run}) if callable(inv) else _cleanup_old(days_old=days_old, dry_run=dry_run)
        return jsonify(res)
    except Exception as e:  # noqa: BLE001
        logger.error(f"ohlc cleanup old failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_data.post("/ohlc/combine")
def ohlc_combine_files():
    try:
        from tools.tools_ohlc_manager import combine_ohlc_files as _combine
        data = request.get_json(force=True) or {}
        subnet_ids = data.get('subnet_ids') or data.get('netuids') or []
        hours_back = data.get('hours_back')
        if not isinstance(subnet_ids, list) or not subnet_ids:
            return jsonify({"success": False, "error": "subnet_ids must be a non-empty list"}), 400
        payload = {"subnet_ids": [int(x) for x in subnet_ids], "hours_back": (int(hours_back) if hours_back is not None else None)}
        inv = getattr(_combine, 'invoke', None)
        res = inv(payload) if callable(inv) else _combine(**payload)
        return jsonify(res)
    except Exception as e:  # noqa: BLE001
        logger.error(f"ohlc combine failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_data.post("/ohlc/dataframe")
def ohlc_load_dataframe():
    try:
        from tools.tools_ohlc_manager import get_ohlc_dataframe_in_memory as _get_df
        data = request.get_json(force=True) or {}
        subnet_ids = data.get('subnet_ids') or data.get('netuids') or []
        hours_back = int(data.get('hours_back', 6))
        if not isinstance(subnet_ids, list) or not subnet_ids:
            return jsonify({"success": False, "error": "subnet_ids must be a non-empty list"}), 400
        payload = {"subnet_ids": [int(x) for x in subnet_ids], "hours_back": int(hours_back)}
        inv = getattr(_get_df, 'invoke', None)
        res = inv(payload) if callable(inv) else _get_df(**payload)
        return jsonify(res)
    except Exception as e:  # noqa: BLE001
        logger.error(f"ohlc dataframe failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


# -------- CSV Exports --------

@bp_data.post("/ohlc/export/last_hours")
def export_ohlc_last_hours():
    try:
        from tools.tools_subnet import save_multi_subnet_ohlc_last_hours_csv as _export
        data = request.get_json(force=True) or {}
        netuids = data.get('netuids') or data.get('subnet_ids') or []
        hours = int(data.get('hours_from_end', 24))
        res = data.get('res', '1m')
        filename_template = data.get('filename_template')
        parallelism = int(data.get('parallelism', 4))
        window_seconds = int(data.get('window_seconds', 7*24*3600))
        if not isinstance(netuids, list) or not netuids:
            return jsonify({"success": False, "error": "netuids must be a non-empty list"}), 400
        payload = {
            "netuids": [int(n) for n in netuids],
            "hours_from_end": hours,
            "res": res,
            "filename_template": filename_template,
            "parallelism": parallelism,
            "window_seconds": window_seconds,
        }
        inv = getattr(_export, 'invoke', None)
        res = inv(payload) if callable(inv) else _export(**payload)
        return jsonify(res)
    except Exception as e:  # noqa: BLE001
        logger.error(f"export ohlc last_hours failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


# -------- All-Subnets OHLC (background) --------

@bp_data.post("/ohlc/all-subnets/backfill")
def ohlc_all_subnets_backfill():
    """Start an all-subnets OHLC backfill as a background task.
    Body JSON: {hours_from_end:int, res:str, max_subnet_id:int}
    """
    try:
        from tools.tools_subnet import save_all_subnets_ohlc_data as _all_ohlc
        data = request.get_json(force=True) or {}
        hours_from_end = int(data.get('hours_from_end', 1))
        res = data.get('res', '1m')
        max_subnet_id = int(data.get('max_subnet_id', 128))
        payload = {
            "hours_from_end": hours_from_end,
            "res": res,
            "max_subnet_id": max_subnet_id,
        }
        logger.info(f"Starting all-subnets OHLC backfill: {payload}")
        res_json = _all_ohlc(**payload)
        return jsonify(res_json)
    except Exception as e:  # noqa: BLE001
        logger.error(f"all-subnets backfill failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@bp_data.post("/ohlc/all-subnets/backfill_import")
def ohlc_all_subnets_backfill_import():
    """Start an all-subnets OHLC backfill and import as a background task.
    Body JSON: {hours_from_end:int, res:str, max_subnet_id:int, db_path:str}
    """
    try:
        from tools.tools_subnet import save_all_subnets_ohlc_data_and_import as _all_imp
        data = request.get_json(force=True) or {}
        hours_from_end = int(data.get('hours_from_end', 1))
        res = data.get('res', '1m')
        max_subnet_id = int(data.get('max_subnet_id', 128))
        db_path = data.get('db_path')
        payload = {
            "hours_from_end": hours_from_end,
            "res": res,
            "max_subnet_id": max_subnet_id,
            "db_path": db_path,
        }
        logger.info(f"Starting all-subnets backfill+import: {payload}")
        res_json = _all_imp(**payload)
        return jsonify(res_json)
    except Exception as e:  # noqa: BLE001
        logger.error(f"all-subnets backfill_import failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_data.post("/history/export")
def export_history():
    try:
        from tools.tools_subnet import save_multi_subnet_pool_history_csv as _export_hist
        data = request.get_json(force=True) or {}
        netuids = data.get('netuids') or data.get('subnet_ids') or []
        per_page = int(data.get('per_page', 200))
        max_pages = int(data.get('max_pages', 50))
        start_before_block = data.get('start_before_block')
        resolve_latest = bool(data.get('resolve_latest', False))
        filename_template = data.get('filename_template')
        parallelism = int(data.get('parallelism', 4))
        per_call_delay = float(data.get('per_call_delay', 0.0))
        if not isinstance(netuids, list) or not netuids:
            return jsonify({"success": False, "error": "netuids must be a non-empty list"}), 400
        payload = {
            "netuids": [int(n) for n in netuids],
            "per_page": per_page,
            "max_pages": max_pages,
            "start_before_block": start_before_block,
            "resolve_latest": resolve_latest,
            "filename_template": filename_template,
            "parallelism": parallelism,
            "per_call_delay": per_call_delay,
        }
        inv = getattr(_export_hist, 'invoke', None)
        res = inv(payload) if callable(inv) else _export_hist(**payload)
        return jsonify(res)
    except Exception as e:  # noqa: BLE001
        logger.error(f"export history failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


# -------- OHLC DB --------

@bp_data.post("/db/schema")
def db_schema():
    try:
        from tools.tools_ohlc_db import ohlc_create_schema as _schema
        data = request.get_json(force=True) or {}
        db_path = data.get('db_path', 'data/market_data.db')
        drop_existing = bool(data.get('drop_existing', False))
        inv = getattr(_schema, 'invoke', None)
        res = inv({"db_path": db_path, "drop_existing": drop_existing}) if callable(inv) else _schema(db_path=db_path, drop_existing=drop_existing)
        return jsonify(res)
    except Exception as e:  # noqa: BLE001
        logger.error(f"db schema failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_data.post("/db/import")
def db_import_csvs():
    try:
        from tools.tools_ohlc_db import ohlc_import_csvs as _import
        data = request.get_json(force=True) or {}
        db_path = data.get('db_path', 'data/market_data.db')
        interval = data.get('interval', '1m')
        csv_files = data.get('csv_files') or []
        if not isinstance(csv_files, list) or not csv_files:
            return jsonify({"success": False, "error": "csv_files must be a non-empty list of paths"}), 400
        payload = {"db_path": db_path, "interval": interval, "csv_files": csv_files}
        inv = getattr(_import, 'invoke', None)
        res = inv(payload) if callable(inv) else _import(**payload)
        return jsonify(res)
    except Exception as e:  # noqa: BLE001
        logger.error(f"db import failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_data.post("/db/upsert")
def db_upsert():
    try:
        from tools.tools_ohlc_db import ohlc_upsert_rows as _upsert
        data = request.get_json(force=True) or {}
        db_path = data.get('db_path', 'data/market_data.db')
        table = data.get('table')
        rows = data.get('rows') or []
        if not table or not isinstance(rows, list) or not rows:
            return jsonify({"success": False, "error": "table and non-empty rows[] required"}), 400
        payload = {"db_path": db_path, "table": table, "rows": rows}
        inv = getattr(_upsert, 'invoke', None)
        res = inv(payload) if callable(inv) else _upsert(**payload)
        return jsonify(res)
    except Exception as e:  # noqa: BLE001
        logger.error(f"db upsert failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_data.get("/db/query")
def db_query():
    try:
        from tools.tools_ohlc_db import ohlc_query as _query
        db_path = request.args.get('db_path', default='data/market_data.db', type=str)
        interval = request.args.get('interval', default='1m', type=str)
        netuids = request.args.get('netuids')
        limit = request.args.get('limit', default=100, type=int)
        nuids = None
        if netuids:
            try:
                nuids = [int(n.strip()) for n in str(netuids).split(',') if n.strip()]
            except Exception:
                nuids = None
        inv = getattr(_query, 'invoke', None)
        res = inv({"db_path": db_path, "interval": interval, "netuids": nuids, "limit": limit}) if callable(inv) else _query(db_path=db_path, interval=interval, netuids=nuids, start_block=None, end_block=None, limit=limit)
        return jsonify(res)
    except Exception as e:  # noqa: BLE001
        logger.error(f"db query failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


# -------- TAO Exports --------

@bp_data.post("/tao/history/export")
def tao_history_export():
    try:
        from tools.tools_tao import save_tao_history_csv as _save_hist
        data = request.get_json(force=True) or {}
        filename = data.get('filename', '')
        hours_from_end = data.get('hours_from_end')
        end_unix = data.get('end_unix')
        page = int(data.get('page', 1))
        limit = int(data.get('limit', 200))
        order = data.get('order')
        payload = {
            "filename": filename,
            "hours_from_end": hours_from_end,
            "end_unix": end_unix,
            "page": page,
            "limit": limit,
            "order": order,
        }
        inv = getattr(_save_hist, 'invoke', None)
        res = inv(payload) if callable(inv) else _save_hist(**payload)
        return jsonify(res)
    except Exception as e:  # noqa: BLE001
        logger.error(f"tao history export failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_data.post("/tao/ohlc/export")
def tao_ohlc_export():
    try:
        from tools.tools_tao import save_tao_ohlc_csv as _save_ohlc
        data = request.get_json(force=True) or {}
        filename = data.get('filename', '')
        period = data.get('period', '1h')
        hours_from_end = data.get('hours_from_end')
        end_unix = data.get('end_unix')
        page = int(data.get('page', 1))
        limit = int(data.get('limit', 200))
        payload = {
            "filename": filename,
            "period": period,
            "hours_from_end": hours_from_end,
            "end_unix": end_unix,
            "page": page,
            "limit": limit,
        }
        inv = getattr(_save_ohlc, 'invoke', None)
        res = inv(payload) if callable(inv) else _save_ohlc(**payload)
        return jsonify(res)
    except Exception as e:  # noqa: BLE001
        logger.error(f"tao ohlc export failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


# -------- Background Task Status --------

@bp_data.get("/tasks/status")
def task_status():
    try:
        from tools.background_task_manager import get_task_status as _get_status
        task_id = request.args.get('task_id', type=str)
        if not task_id:
            return jsonify({"success": False, "error": "task_id is required"}), 400
        status = _get_status(task_id)
        if status is None:
            return jsonify({"success": False, "error": "task not found", "task_id": task_id}), 404
        return jsonify({"success": True, "task": status})
    except Exception as e:  # noqa: BLE001
        logger.error(f"task status failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_data.get("/tasks/active")
def tasks_active():
    try:
        from tools.background_task_manager import list_active_tasks as _list_active
        tasks = _list_active()
        return jsonify({"success": True, "active": tasks})
    except Exception as e:  # noqa: BLE001
        logger.error(f"tasks active failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_data.get("/tasks/recent")
def tasks_recent():
    try:
        from tools.background_task_manager import list_recent_tasks as _recent
        limit = request.args.get('limit', default=10, type=int)
        tasks = _recent(limit=limit)
        return jsonify({"success": True, "recent": tasks, "limit": limit})
    except Exception as e:  # noqa: BLE001
        logger.error(f"tasks recent failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500
