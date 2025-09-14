from __future__ import annotations

from typing import Any, Dict, List, Optional

from flask import Blueprint, jsonify, request

from config.logging_config import get_logger

bp_staking = Blueprint("staking", __name__, url_prefix="/api/stake")
logger = get_logger("routes.staking", extra={"service": "routes.staking"})


@bp_staking.get("/portfolio-status")
def portfolio_status():
    try:
        wallet_name = request.args.get("wallet_name")
        from tools.tools_stake_enhanced import get_portfolio_status as _get_portfolio_status
        inv = getattr(_get_portfolio_status, "invoke", None)
        res = inv({"wallet_name": wallet_name}) if callable(inv) else _get_portfolio_status(wallet_name=wallet_name)
        ok = bool((res or {}).get("success", True))
        return jsonify(res), (200 if ok else 500)
    except Exception as e:  # noqa: BLE001
        logger.error(f"portfolio-status failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_staking.post("/add-by-identifier")
def add_by_identifier():
    try:
        data = request.get_json(force=True) or {}
        identifier = data.get("identifier")
        tao_amount = data.get("tao_amount")
        wallet_name = data.get("wallet_name")
        wallet_hotkey = data.get("wallet_hotkey")
        auto_confirm = bool(data.get("auto_confirm", True))
        if identifier is None or tao_amount is None:
            return jsonify({"success": False, "error": "identifier and tao_amount are required"}), 400
        from tools.tools_stake_enhanced import stake_add_by_identifier as _stake_add_by_identifier
        inv = getattr(_stake_add_by_identifier, "invoke", None)
        payload = {
            "identifier": identifier,
            "tao_amount": float(tao_amount),
            "wallet_name": wallet_name,
            "wallet_hotkey": wallet_hotkey,
            "auto_confirm": auto_confirm,
        }
        res = inv(payload) if callable(inv) else _stake_add_by_identifier(**payload)
        ok = bool((res or {}).get("success", True))
        return jsonify(res), (200 if ok else 500)
    except Exception as e:  # noqa: BLE001
        logger.error(f"add-by-identifier failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_staking.post("/remove-by-identifier")
def remove_by_identifier():
    try:
        data = request.get_json(force=True) or {}
        identifier = data.get("identifier")
        alpha_amount = data.get("alpha_amount")
        percent = data.get("percent")
        wallet_name = data.get("wallet_name")
        wallet_hotkey = data.get("wallet_hotkey")
        auto_confirm = bool(data.get("auto_confirm", True))
        dry_run = bool(data.get("dry_run", False))
        if identifier is None:
            return jsonify({"success": False, "error": "identifier is required"}), 400
        # Helper to normalize percent inputs like '10%', '10', 10, 0.1, '10pct'
        def _parse_percent(val):
            try:
                if val is None:
                    return None
                if isinstance(val, str):
                    v = val.strip().lower().replace("percent", "").replace("pct", "").replace(" ", "")
                    if v.endswith("%") or v.endswith("$"):
                        v = v[:-1]
                    f = float(v)
                else:
                    f = float(val)
                return (f / 100.0) if f > 1 else f
            except Exception:
                return None
        # If alpha_amount is string with percent markers, treat as percent
        if percent is None and isinstance(alpha_amount, str):
            _p = _parse_percent(alpha_amount)
            if _p is not None:
                percent = _p
                alpha_amount = None
        # Normalize percent if provided
        if percent is not None:
            percent = _parse_percent(percent)

        if alpha_amount is None and percent is None:
            return jsonify({"success": False, "error": "provide alpha_amount or percent"}), 400
        from tools.tools_stake_enhanced import stake_remove_by_identifier as _stake_remove_by_identifier
        inv = getattr(_stake_remove_by_identifier, "invoke", None)
        payload = {
            "identifier": identifier,
            "alpha_amount": (float(alpha_amount) if alpha_amount is not None else None),
            "percent": (float(percent) if percent is not None else None),
            "wallet_name": wallet_name,
            "wallet_hotkey": wallet_hotkey,
            "auto_confirm": auto_confirm,
            "dry_run": dry_run,
        }
        res = inv(payload) if callable(inv) else _stake_remove_by_identifier(**payload)
        ok = bool((res or {}).get("success", True))
        return jsonify(res), (200 if ok else 500)
    except Exception as e:  # noqa: BLE001
        logger.error(f"remove-by-identifier failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_staking.post("/batch/add")
def batch_add():
    try:
        data = request.get_json(force=True) or {}
        stake_operations = data.get("stake_operations") or data.get("operations") or []
        validate_before_execution = bool(data.get("validate_before_execution", True))
        if not isinstance(stake_operations, list) or not stake_operations:
            return jsonify({"success": False, "error": "stake_operations must be a non-empty list of {netuid, amount}"}), 400
        from tools.tools_stake_enhanced import batch_stake_operations as _batch
        inv = getattr(_batch, "invoke", None)
        payload = {
            "stake_operations": [
                {"netuid": int(op.get("netuid")), "amount": float(op.get("amount"))}
                for op in stake_operations if op.get("netuid") is not None and op.get("amount") is not None
            ],
            "validate_before_execution": validate_before_execution,
        }
        res = inv(payload) if callable(inv) else _batch(**payload)
        ok = bool((res or {}).get("success", True))
        return jsonify(res), (200 if ok else 500)
    except Exception as e:  # noqa: BLE001
        logger.error(f"batch/add failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_staking.post("/batch/remove")
def batch_remove():
    try:
        data = request.get_json(force=True) or {}
        operations = data.get("operations") or []
        if not isinstance(operations, list) or not operations:
            return jsonify({"success": False, "error": "operations must be a non-empty list of {netuid, alpha} where alpha is float or percent string like '10%'"}), 400
        from tools.tools_stake_enhanced import batch_stake_remove as _batch_rm
        inv = getattr(_batch_rm, "invoke", None)
        norm_ops = []
        for op in operations:
            if op.get("netuid") is None or op.get("alpha") is None:
                continue
            val = op.get("alpha")
            if isinstance(val, str) and val.strip().endswith("%"):
                norm_ops.append({"netuid": int(op["netuid"]), "alpha": str(val).strip()})
            else:
                norm_ops.append({"netuid": int(op["netuid"]), "alpha": float(val)})
        if not norm_ops:
            return jsonify({"success": False, "error": "no valid operations"}), 400
        payload = {"operations": norm_ops}
        res = inv(payload) if callable(inv) else _batch_rm(**payload)
        ok = bool((res or {}).get("success", True))
        return jsonify(res), (200 if ok else 500)
    except Exception as e:  # noqa: BLE001
        logger.error(f"batch/remove failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500
