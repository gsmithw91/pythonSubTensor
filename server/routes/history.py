from __future__ import annotations

from flask import Blueprint, jsonify, request

from config.logging_config import get_logger

logger = get_logger("routes.history", extra={"service": "routes.history"})

bp_history = Blueprint("history", __name__, url_prefix="/api/history")


def _svc():
    """Resolve or instantiate the HistoryService via registry."""
    try:
        # Prefer service_hub instance if available
        from server.service_hub import get_service
        svc = get_service("history_service")
        if svc is not None:
            return svc
    except Exception:
        pass
    # Fallback to dynamic import via registry metadata
    try:
        from services.service_registry import get_service_registry
        reg = get_service_registry()
        info = reg.get_service("history_service")
        if info and info.instance is not None:
            return info.instance
        if info:
            import importlib
            mod = importlib.import_module(info.module_path)
            cls = getattr(mod, info.class_name)
            inst = cls()
            reg.set_service_instance("history_service", inst)
            try:
                from server.service_hub import set_service
                set_service("history_service", inst)
            except Exception:
                pass
            return inst
    except Exception as e:  # noqa: BLE001
        logger.error(f"failed to resolve history_service: {e}")
    return None


@bp_history.get("/status")
def status():
    try:
        svc = _svc()
        if svc is None:
            return jsonify({"success": False, "error": "history_service unavailable"}), 503
        return jsonify({"success": True, "status": svc.status(), "health": svc.health_check()}), 200
    except Exception as e:  # noqa: BLE001
        return jsonify({"success": False, "error": str(e)}), 500


@bp_history.post("/account/backfill")
def account_backfill():
    try:
        data = request.get_json(silent=True) or {}
        address = (data.get("address") or "").strip()
        days_back = int(data.get("days_back", 90))
        network = (data.get("network") or "finney").strip()
        if not address:
            return jsonify({"success": False, "error": "address required"}), 400
        svc = _svc()
        if svc is None:
            return jsonify({"success": False, "error": "history_service unavailable"}), 503
        res = svc.backfill_account_history(address=address, days_back=days_back, network=network)
        return jsonify(res), 200 if res.get("success", False) else 500
    except Exception as e:  # noqa: BLE001
        return jsonify({"success": False, "error": str(e)}), 500


@bp_history.get("/account")
def account_query():
    try:
        address = (request.args.get("address") or "").strip()
        if not address:
            return jsonify({"success": False, "error": "address required"}), 400
        start_ts = request.args.get("start_ts")
        end_ts = request.args.get("end_ts")
        start_ts_i = int(start_ts) if start_ts and str(start_ts).isdigit() else None
        end_ts_i = int(end_ts) if end_ts and str(end_ts).isdigit() else None
        limit = int(request.args.get("limit", 1000))
        from tools.tools_history_db import wallet_history_query
        from tools.tool_invoke import call_tool
        res = call_tool(
            wallet_history_query,
            {"address": address, "start_ts": start_ts_i, "end_ts": end_ts_i, "limit": limit},
        )
        return jsonify(res), 200 if res.get("success", False) else 500
    except Exception as e:  # noqa: BLE001
        return jsonify({"success": False, "error": str(e)}), 500


@bp_history.post("/stake/backfill")
def stake_backfill():
    try:
        data = request.get_json(silent=True) or {}
        coldkey = (data.get("coldkey") or "").strip()
        hotkey = (data.get("hotkey") or "").strip()
        netuid = data.get("netuid")
        days_back = int(data.get("days_back", 90))
        if not (coldkey and hotkey and netuid is not None):
            return jsonify({"success": False, "error": "coldkey, hotkey, netuid required"}), 400
        svc = _svc()
        if svc is None:
            return jsonify({"success": False, "error": "history_service unavailable"}), 503
        res = svc.backfill_stake_history(coldkey=coldkey, hotkey=hotkey, netuid=int(netuid), days_back=days_back)
        return jsonify(res), 200 if res.get("success", False) else 500
    except Exception as e:  # noqa: BLE001
        return jsonify({"success": False, "error": str(e)}), 500


@bp_history.get("/stake")
def stake_query():
    try:
        coldkey = (request.args.get("coldkey") or "").strip()
        hotkey = (request.args.get("hotkey") or "").strip()
        netuid = request.args.get("netuid")
        if not (coldkey and hotkey and netuid and str(netuid).isdigit()):
            return jsonify({"success": False, "error": "coldkey, hotkey, netuid required"}), 400
        start_ts = request.args.get("start_ts")
        end_ts = request.args.get("end_ts")
        start_ts_i = int(start_ts) if start_ts and str(start_ts).isdigit() else None
        end_ts_i = int(end_ts) if end_ts and str(end_ts).isdigit() else None
        limit = int(request.args.get("limit", 2000))
        from tools.tools_history_db import stake_history_query
        from tools.tool_invoke import call_tool
        res = call_tool(
            stake_history_query,
            {
                "coldkey": coldkey,
                "hotkey": hotkey,
                "netuid": int(netuid),
                "start_ts": start_ts_i,
                "end_ts": end_ts_i,
                "limit": limit,
            },
        )
        return jsonify(res), 200 if res.get("success", False) else 500
    except Exception as e:  # noqa: BLE001
        return jsonify({"success": False, "error": str(e)}), 500


@bp_history.post("/warmup")
def warmup_history():
    """Backfill and warm up history for a wallet.

    Body JSON params (all optional):
    - wallet_name: Coldkey wallet name (defaults from config)
    - address: Account SS58 address (for account history); auto-detected when possible
    - coldkey: Coldkey SS58 address (for stake history); auto-detected when possible
    - days_back: Days of history to backfill (default 30)
    - include_account: bool (default true)
    - include_stake: bool (default true)
    - network: 'finney' (default) or other supported network
    """
    try:
        data = request.get_json(silent=True) or {}
        days_back = int(data.get("days_back", 30))
        include_account = bool(data.get("include_account", True))
        include_stake = bool(data.get("include_stake", True))
        network = str(data.get("network", "finney")).strip() or "finney"

        # Resolve wallet name
        wallet_name = (data.get("wallet_name") or "").strip() or None
        if not wallet_name:
            try:
                from config.config import get_default_wallet_name
                wallet_name = get_default_wallet_name()
            except Exception:
                wallet_name = None

        # Try to auto-detect coldkey/account address from btcli wallet balance
        address = (data.get("address") or "").strip() or None
        coldkey_addr = (data.get("coldkey") or "").strip() or None
        try:
            from tools.tools_btcli import btcli_wallet_balance
            wb = btcli_wallet_balance(wallet_name=wallet_name)
            # Prefer schema with balances map when present
            # Fall back to rows[0].coldkey when available
            if isinstance(wb, dict):
                # rows shape
                rows = wb.get("rows") or []
                if rows and not address:
                    # If 'coldkey' looks like SS58, use as address
                    ck = (rows[0] or {}).get("coldkey")
                    if isinstance(ck, str) and len(ck) >= 20 and ck[0] in ("5", "6"):
                        address = address or ck
                        coldkey_addr = coldkey_addr or ck
        except Exception as e:
            logger.info(f"wallet balance introspection failed: {e}")

        svc = _svc()
        if svc is None:
            return jsonify({"success": False, "error": "history_service unavailable"}), 503

        summary = {"account": None, "stake": []}

        # Backfill account history
        if include_account:
            if not address:
                logger.warning("Warmup: no account address available; skipping account history backfill")
                summary["account"] = {"success": False, "skipped": True, "reason": "address_missing"}
            else:
                acct_res = svc.backfill_account_history(address=address, days_back=days_back, network=network)
                summary["account"] = acct_res

        # Backfill stake history for current positions
        if include_stake:
            try:
                from tools.tools_btcli import btcli_stake_list
                stake_data = btcli_stake_list(wallet_name=wallet_name)
                stake_info = (stake_data or {}).get("stake_info") if isinstance(stake_data, dict) else None
                if not stake_info:
                    summary["stake"].append({"success": False, "skipped": True, "reason": "no_stake_info"})
                else:
                    # Derive coldkey address if still missing
                    if not coldkey_addr:
                        coldkey_addr = address  # best-effort fallback
                    # Iterate hotkey/netuid pairs
                    for hotkey, stakes in stake_info.items():
                        for s in stakes or []:
                            try:
                                netuid = int(s.get("netuid")) if isinstance(s, dict) else None
                            except Exception:
                                netuid = None
                            if coldkey_addr and hotkey and netuid is not None:
                                res = svc.backfill_stake_history(coldkey=coldkey_addr, hotkey=hotkey, netuid=netuid, days_back=days_back)
                                summary["stake"].append({"hotkey": hotkey, "netuid": netuid, **res})
                            else:
                                summary["stake"].append({
                                    "hotkey": hotkey,
                                    "netuid": netuid,
                                    "success": False,
                                    "skipped": True,
                                    "reason": "missing_addresses"
                                })
            except Exception as e:
                summary["stake"].append({"success": False, "error": str(e)})

        return jsonify({
            "success": True,
            "wallet_name": wallet_name,
            "address": address,
            "coldkey": coldkey_addr,
            "days_back": days_back,
            "network": network,
            "summary": summary,
        })
    except Exception as e:  # noqa: BLE001
        logger.error(f"warmup failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500
