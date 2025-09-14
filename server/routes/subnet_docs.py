from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Dict, List
from threading import Event, Thread

from flask import Blueprint, jsonify, request

from config.logging_config import get_logger
from server.service_hub import get_service


bp_subnet_docs = Blueprint("subnet_docs", __name__, url_prefix="/api/subnets/docs")
logger = get_logger("routes.subnet_docs", extra={"service": "routes.subnet_docs"})


_crawler_stop = Event()
_crawler_thread: Thread | None = None


def _subnet_docs_service():
    return get_service("subnet_docs_service")


@bp_subnet_docs.get("/recent")
def recent():
    try:
        from tools.tools_subnet_docs_db import list_recent_subnet_docs as _list_docs
        limit = int((request.args.get("limit") or "50").split()[0])
        res = _list_docs(limit=limit)
        return jsonify({"success": bool(res.get("success", True)), "rows": res.get("rows", [])})
    except Exception as e:  # noqa: BLE001
        logger.error(f"subnet docs recent failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_subnet_docs.get("/<int:netuid>")
def get_doc(netuid: int):
    try:
        from tools.tools_subnet_docs_db import get_subnet_doc as _get_doc
        res = _get_doc(netuid)
        ok = bool(res.get("success", True)) and bool(res.get("rows"))
        return jsonify({"success": ok, "rows": res.get("rows", [])}), (200 if ok else 404)
    except Exception as e:  # noqa: BLE001
        logger.error(f"subnet docs get failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_subnet_docs.post("/refresh")
def refresh():
    try:
        svc = _subnet_docs_service()
        if svc is None:
            return jsonify({"success": False, "error": "subnet docs service unavailable"}), 503
        data = request.get_json(force=True) or {}
        netuid = int(data.get("netuid"))
        source_url = data.get("source_url")
        res = svc.refresh(netuid=netuid, source_url=source_url)
        return jsonify(res)
    except Exception as e:  # noqa: BLE001
        logger.error(f"subnet docs refresh failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_subnet_docs.get("/content/<int:netuid>")
def content(netuid: int):
    try:
        from tools.tools_subnet_docs_db import get_subnet_doc_content as _content
        res = _content(netuid)
        ok = bool(res.get("success", True)) and bool(res.get("rows"))
        return jsonify({"success": ok, "rows": res.get("rows", [])}), (200 if ok else 404)
    except Exception as e:  # noqa: BLE001
        logger.error(f"subnet doc content failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_subnet_docs.get("/missing")
def missing():
    try:
        from tools.tools_subnet_docs_db import list_missing_subnet_docs as _missing
        limit = int((request.args.get("limit") or "100").split()[0])
        res = _missing(limit=limit)
        return jsonify({"success": bool(res.get("success", True)), "rows": res.get("rows", [])})
    except Exception as e:  # noqa: BLE001
        logger.error(f"subnet docs missing failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_subnet_docs.post("/discover-batch")
def discover_batch():
    try:
        svc = _subnet_docs_service()
        if svc is None:
            return jsonify({"success": False, "error": "subnet docs service unavailable"}), 503
        data = request.get_json(force=True) or {}
        netuids = data.get("netuids")
        only_missing = bool(data.get("only_missing", True))
        limit = int((data.get("limit") or 20))
        throttle = float((data.get("throttle") or 0.5))
        rows: List[Dict[str, Any]] = []
        if not netuids and only_missing:
            try:
                from tools.tools_subnet_docs_db import list_missing_subnet_docs as _missing
                miss = _missing(limit=limit)
                netuids = [int(r.get("netuid")) for r in miss.get("rows", [])]
            except Exception:
                netuids = []
        if not netuids:
            return jsonify({"success": False, "error": "no netuids to process"}), 400
        for i, n in enumerate(netuids):
            try:
                res = svc.discover_and_refresh(netuid=int(n))
                rows.append(res)
            except Exception as e:  # noqa: BLE001
                rows.append({"netuid": int(n), "success": False, "error": str(e)})
            if i < len(netuids) - 1:
                time.sleep(throttle)
        return jsonify({"success": True, "processed": len(rows), "rows": rows})
    except Exception as e:  # noqa: BLE001
        logger.error(f"subnet docs discover-batch failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_subnet_docs.post("/discover")
def discover():
    try:
        svc = _subnet_docs_service()
        if svc is None:
            return jsonify({"success": False, "error": "subnet docs service unavailable"}), 503
        data = request.get_json(force=True) or {}
        netuid = int(data.get("netuid"))
        # Optional: enrich with known name if registry available
        name = None
        try:
            from tools.tools_subnet_registry_db import get_subnet_by_netuid as _subnet_registry_one
            res = _subnet_registry_one(netuid)
            if res and res.get("rows"):
                name = res["rows"][0].get("name")
        except Exception:
            pass
        result = svc.discover_and_refresh(netuid=netuid, name=name)
        return jsonify(result)
    except Exception as e:  # noqa: BLE001
        logger.error(f"subnet docs discover failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_subnet_docs.get("/service/status")
def service_status():
    try:
        svc = _subnet_docs_service()
        if svc is None:
            return jsonify({"running": False, "error": "Service not initialized"}), 503
        data = svc.status()
        data.update({
            "crawler_running": bool(_crawler_thread and _crawler_thread.is_alive()),
        })
        return jsonify({"success": True, "service": data})
    except Exception as e:  # noqa: BLE001
        logger.error(f"Error getting SubnetDocsService status: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


def _start_crawler() -> bool:
    global _crawler_thread
    svc = _subnet_docs_service()
    if svc is None:
        return False
    if _crawler_thread and _crawler_thread.is_alive():
        return False
    interval = int((request.args.get("interval") or request.json.get("interval") or 3600)) if request else 3600
    batch_size = int((request.args.get("batch") or request.json.get("batch") or 5)) if request else 5
    throttle = float((request.args.get("throttle") or request.json.get("throttle") or 2.0)) if request else 2.0
    _crawler_stop.clear()

    def _loop():
        from tools.tools_subnet_registry_db import get_subnet_registry as _get_all
        while not _crawler_stop.is_set():
            try:
                res = _get_all()
                rows = res.get("rows", []) if isinstance(res, dict) else []
                ids = [int(r.get("netuid")) for r in rows if r.get("netuid") is not None] or list(range(1, 33))
                logger.info(f"SubnetDocs crawler: iterating {len(ids)} netuids")
                for i in range(0, len(ids), batch_size):
                    if _crawler_stop.is_set():
                        break
                    chunk = ids[i : i + batch_size]
                    for n in chunk:
                        try:
                            svc.discover_and_refresh(netuid=int(n))
                        except Exception:
                            pass
                        if _crawler_stop.is_set():
                            break
                        time.sleep(throttle)
            except Exception as e:  # noqa: BLE001
                logger.error(f"SubnetDocs crawler error: {e}")
            _crawler_stop.wait(interval)

    _crawler_thread = Thread(target=_loop, name="SubnetDocsCrawler", daemon=True)
    _crawler_thread.start()
    logger.info("SubnetDocs discovery crawler started")
    return True


def _stop_crawler() -> bool:
    global _crawler_thread
    _crawler_stop.set()
    _crawler_thread = None
    logger.info("SubnetDocs discovery crawler stopped")
    return True


@bp_subnet_docs.post("/service/crawler")
def crawler_toggle():
    try:
        svc = _subnet_docs_service()
        if svc is None:
            return jsonify({"success": False, "error": "Service not initialized"}), 503
        data = request.get_json(force=True) or {}
        action = str(data.get("action") or "").strip().lower()
        if action == "start":
            ok = _start_crawler()
            return jsonify({"success": ok, "running": True})
        elif action == "stop":
            ok = _stop_crawler()
            return jsonify({"success": ok, "running": False})
        return jsonify({"success": False, "error": "action must be start|stop"}), 400
    except Exception as e:  # noqa: BLE001
        logger.error(f"subnet docs crawler toggle failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

