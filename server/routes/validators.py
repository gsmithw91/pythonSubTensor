from __future__ import annotations

from flask import Blueprint, jsonify, request

from config.logging_config import get_logger


bp_validators = Blueprint("validators", __name__, url_prefix="/api/validators")
logger = get_logger("routes.validators", extra={"service": "routes.validators"})


@bp_validators.post("/snapshot")
def snapshot():
    try:
        data = request.get_json(force=True) or {}
        netuid = int(data.get("netuid"))
        from tools.tools_validator_insights import run_validator_snapshot as _run_validator_snapshot
        res = _run_validator_snapshot.invoke({"netuid": netuid}) if hasattr(_run_validator_snapshot, "invoke") else _run_validator_snapshot(netuid=netuid)
        return jsonify(res)
    except Exception as e:  # noqa: BLE001
        logger.error(f"validator snapshot failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_validators.get("/recent")
def recent():
    try:
        netuid = request.args.get("netuid")
        limit = int((request.args.get("limit") or "100").split()[0])
        from tools.tools_validator_insights_db import list_recent_validator_rows as _list_validators_db
        res = _list_validators_db(netuid=int(netuid)) if netuid else _list_validators_db(limit=limit)
        return jsonify({"success": bool(res.get("success", True)), "rows": res.get("rows", [])})
    except Exception as e:  # noqa: BLE001
        logger.error(f"validators recent failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

