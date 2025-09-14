from __future__ import annotations

import csv
import io
import time
from typing import Any, Dict, List

from flask import Blueprint, Response, jsonify, request

from config.logging_config import get_logger
from services.core.generic_db_service import get_generic_db_service, GenericDBService


bp_db_admin = Blueprint("db_admin", __name__, url_prefix="/api")
logger = get_logger("routes.db_admin", extra={"service": "routes.db_admin"})


def _svc_for_request() -> GenericDBService:
    """Return a GenericDBService bound to a specific db_path when provided.

    For GET routes, read from query param: ?db_path=...
    For POST routes, read from JSON body: {"db_path": "..."}
    Falls back to the default singleton if not provided.
    """
    try:
        # Prefer JSON body when available (POST), else query string
        if request.method in ("POST", "PUT", "PATCH"):
            data = request.get_json(silent=True) or {}
            db_path = (data.get("db_path") or "").strip()
        else:
            db_path = (request.args.get("db_path") or "").strip()
    except Exception:
        db_path = ""

    if db_path:
        return GenericDBService(db_path=db_path)
    return get_generic_db_service()


@bp_db_admin.get('/db/tables')
def db_tables():
    try:
        svc = _svc_for_request()
        res = svc.list_tables()
        return jsonify(res)
    except Exception as e:  # noqa: BLE001
        logger.error(f"db tables failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_db_admin.get('/db/describe')
def db_describe():
    try:
        table = (request.args.get('table') or '').strip()
        if not table:
            return jsonify({"success": False, "error": "table is required"}), 400
        svc = _svc_for_request()
        res = svc.describe(table)
        return jsonify(res)
    except Exception as e:  # noqa: BLE001
        logger.error(f"db describe failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_db_admin.post('/db/query')
def db_query():
    try:
        data = request.get_json(force=True) or {}
        sql = data.get('sql') or ''
        params = data.get('params') or []
        limit = data.get('limit')
        svc = _svc_for_request()
        res = svc.query(sql, params=params, limit=limit)
        code = 200 if res.get('success', True) else 400
        return jsonify(res), code
    except Exception as e:  # noqa: BLE001
        logger.error(f"db query failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_db_admin.post('/db/create-table')
def db_create_table():
    try:
        data = request.get_json(force=True) or {}
        table = (data.get('table') or '').strip()
        schema = data.get('schema') or {}
        primary_key = data.get('primary_key')
        if_not_exists = bool(data.get('if_not_exists', True))
        if not table or not isinstance(schema, dict) or not schema:
            return jsonify({"success": False, "error": "table and non-empty schema are required"}), 400
        svc = _svc_for_request()
        res = svc.create_table(table, schema=schema, primary_key=primary_key, if_not_exists=if_not_exists)
        code = 200 if res.get('success') else 400
        return jsonify(res), code
    except Exception as e:  # noqa: BLE001
        logger.error(f"db create-table failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_db_admin.post('/db/upsert')
def db_upsert():
    try:
        data = request.get_json(force=True) or {}
        table = (data.get('table') or '').strip()
        rows = data.get('rows') or []
        key_columns = data.get('key_columns') or []
        if not table or not isinstance(rows, list) or not rows or not key_columns:
            return jsonify({"success": False, "error": "table, rows, key_columns are required"}), 400
        svc = _svc_for_request()
        res = svc.upsert_rows(table, rows=rows, key_columns=key_columns)
        code = 200 if res.get('success') else 400
        return jsonify(res), code
    except Exception as e:  # noqa: BLE001
        logger.error(f"db upsert failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_db_admin.post('/db/insert')
def db_insert():
    try:
        data = request.get_json(force=True) or {}
        table = (data.get('table') or '').strip()
        rows = data.get('rows') or []
        if not table or not isinstance(rows, list) or not rows:
            return jsonify({"success": False, "error": "table and non-empty rows are required"}), 400
        svc = _svc_for_request()
        res = svc.insert_rows(table, rows=rows)
        code = 200 if res.get('success') else 400
        return jsonify(res), code
    except Exception as e:  # noqa: BLE001
        logger.error(f"db insert failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_db_admin.post('/db/create-index')
def db_create_index():
    try:
        data = request.get_json(force=True) or {}
        table = (data.get('table') or '').strip()
        columns = data.get('columns') or []
        unique = bool(data.get('unique', False))
        index_name = data.get('index_name')
        if not table or not columns or not isinstance(columns, list):
            return jsonify({"success": False, "error": "table and columns[] required"}), 400
        svc = _svc_for_request()
        res = svc.create_index(table, columns=columns, unique=unique, index_name=index_name, if_not_exists=True)
        code = 200 if res.get('success') else 400
        return jsonify(res), code
    except Exception as e:  # noqa: BLE001
        logger.error(f"db create-index failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_db_admin.get('/alerts/log')
def alerts_log():
    """Query alerts_log with simple filters and pagination."""
    try:
        svc = _svc_for_request()
        service = (request.args.get('service') or '').strip()
        netuid = request.args.get('netuid')
        start = request.args.get('start')
        end = request.args.get('end')
        since_seconds = request.args.get('since_seconds')
        category = (request.args.get('category') or '').strip()
        q = (request.args.get('q') or '').strip()
        limit = int(request.args.get('limit', 200))
        offset = int(request.args.get('offset', 0))
        order = (request.args.get('order') or 'desc').lower()
        order = 'DESC' if order not in ('asc', 'ascending') else 'ASC'

        where: List[str] = []
        params: List[Any] = []
        if service:
            where.append('service = ?')
            params.append(service)
        if netuid not in (None, ''):
            try:
                where.append('netuid = ?')
                params.append(int(netuid))
            except Exception:
                return jsonify({"success": False, "error": "invalid netuid"}), 400
        if category:
            where.append('category = ?')
            params.append(category)
        if start not in (None, ''):
            try:
                where.append('event_time >= ?')
                params.append(int(start))
            except Exception:
                return jsonify({"success": False, "error": "invalid start"}), 400
        if end not in (None, ''):
            try:
                where.append('event_time <= ?')
                params.append(int(end))
            except Exception:
                return jsonify({"success": False, "error": "invalid end"}), 400
        if since_seconds not in (None, '') and not any('event_time >=' in w for w in where):
            try:
                cutoff = int(time.time()) - int(since_seconds)
                where.append('event_time >= ?')
                params.append(cutoff)
            except Exception:
                pass
        if q:
            where.append('(message LIKE ? OR extra LIKE ?)')
            like = f"%{q}%"
            params.extend([like, like])
        wh = (' WHERE ' + ' AND '.join(where)) if where else ''
        sql = f"SELECT id, service, event_time, run_id, netuid, category, price, change_pct, message, extra FROM alerts_log{wh} ORDER BY event_time {order}, id {order} LIMIT {int(limit)} OFFSET {int(offset)}"
        res = svc.query(sql, params=params)
        code = 200 if res.get('success') else 400
        return jsonify(res), code
    except Exception as e:  # noqa: BLE001
        logger.error(f"alerts_log query failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_db_admin.post('/alerts/log/indexes')
def alerts_log_indexes():
    try:
        svc = _svc_for_request()
        created = []
        for spec in (
            {"columns": ["event_time"], "index_name": "ix_alerts_log_time"},
            {"columns": ["service", "event_time"], "index_name": "ix_alerts_log_service_time"},
            {"columns": ["netuid", "event_time"], "index_name": "ix_alerts_log_netuid_time"},
        ):
            res = svc.create_index("alerts_log", columns=spec["columns"], unique=False, index_name=spec["index_name"], if_not_exists=True)
            if res.get('success'):
                created.append(res.get('index'))
        return jsonify({"success": True, "created": created})
    except Exception as e:  # noqa: BLE001
        logger.error(f"alerts_log indexes failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_db_admin.get('/alerts/log/export')
def alerts_log_export():
    try:
        svc = _svc_for_request()
        service = (request.args.get('service') or '').strip()
        netuid = request.args.get('netuid')
        start = request.args.get('start')
        end = request.args.get('end')
        since_seconds = request.args.get('since_seconds')
        category = (request.args.get('category') or '').strip()
        q = (request.args.get('q') or '').strip()
        order = (request.args.get('order') or 'desc').lower()
        order = 'DESC' if order not in ('asc', 'ascending') else 'ASC'

        where: List[str] = []
        params: List[Any] = []
        if service:
            where.append('service = ?')
            params.append(service)
        if netuid not in (None, ''):
            try:
                where.append('netuid = ?')
                params.append(int(netuid))
            except Exception:
                return jsonify({"success": False, "error": "invalid netuid"}), 400
        if category:
            where.append('category = ?')
            params.append(category)
        if start not in (None, ''):
            try:
                where.append('event_time >= ?')
                params.append(int(start))
            except Exception:
                return jsonify({"success": False, "error": "invalid start"}), 400
        if end not in (None, ''):
            try:
                where.append('event_time <= ?')
                params.append(int(end))
            except Exception:
                return jsonify({"success": False, "error": "invalid end"}), 400
        if since_seconds not in (None, '') and not any('event_time >=' in w for w in where):
            try:
                cutoff = int(time.time()) - int(since_seconds)
                where.append('event_time >= ?')
                params.append(cutoff)
            except Exception:
                pass
        if q:
            where.append('(message LIKE ? OR extra LIKE ?)')
            like = f"%{q}%"
            params.extend([like, like])
        wh = (' WHERE ' + ' AND '.join(where)) if where else ''
        sql = f"SELECT id, service, event_time, run_id, netuid, category, price, change_pct, message, extra FROM alerts_log{wh} ORDER BY event_time {order}, id {order}"
        res = svc.query(sql, params=params)
        if not res.get('success'):
            return jsonify(res), 400
        rows = res.get('rows') or []
        output = io.StringIO()
        writer = csv.writer(output)
        header = ['id','service','event_time','run_id','netuid','category','price','change_pct','message','extra']
        writer.writerow(header)
        for r in rows:
            writer.writerow([r.get(k) for k in header])
        csv_data = output.getvalue()
        return Response(csv_data, mimetype='text/csv', headers={'Content-Disposition': 'attachment; filename=alerts_log.csv'})
    except Exception as e:  # noqa: BLE001
        logger.error(f"alerts_log export failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

