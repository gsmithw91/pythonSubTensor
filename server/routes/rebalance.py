from __future__ import annotations

import os
from typing import Any, Dict

from flask import Blueprint, jsonify, request

from config.logging_config import get_logger


bp_rebalance = Blueprint("rebalance", __name__, url_prefix="/api/rebalance")
logger = get_logger("routes.rebalance", extra={"service": "routes.rebalance"})

def _default_wallet_name() -> str:
    try:
        from config.loader import load_config
        cfg = load_config()
        w = ((cfg.get('wallet') or {}).get('coldkey_name')) if isinstance(cfg.get('wallet'), dict) else None
        if w:
            return str(w)
    except Exception:
        pass
    return os.getenv('COLDKEY_WALLET_NAME', 'STSCryptoVid')


@bp_rebalance.get('/status')
def rebalance_status():
    try:
        from agents.rebalance_agent import rebalance_status as _status
        from tools.tools_database import list_rebalance_targets, get_alert_settings
        payload = _status.invoke({}) if hasattr(_status, 'invoke') else _status()
        try:
            aset = get_alert_settings.invoke({"keys": ["profit_targets_snapshot_id"]}) if hasattr(get_alert_settings, 'invoke') else get_alert_settings(keys=["profit_targets_snapshot_id"])
            active_sid = (aset.get('settings') or {}).get('profit_targets_snapshot_id') if isinstance(aset, dict) else None
            wallet = _default_wallet_name()
            lt_payload = {"wallet_name": wallet}
            if active_sid:
                lt_payload["snapshot_id"] = active_sid
            t = list_rebalance_targets.invoke(lt_payload) if hasattr(list_rebalance_targets, 'invoke') else list_rebalance_targets(**lt_payload)
            targets_map: Dict[str, float] = {}
            if isinstance(t, dict):
                for row in (t.get('targets') or []):
                    try:
                        targets_map[str(int(row.get('netuid')))] = float(row.get('target_pct'))
                    except Exception:
                        continue
            payload = dict(payload or {})
            payload['active_snapshot_id'] = active_sid
            payload['targets'] = targets_map
        except Exception:
            pass
        return jsonify(payload), 200 if payload.get('success', True) else 500
    except Exception as e:  # noqa: BLE001
        return jsonify({"success": False, "error": str(e)}), 500


@bp_rebalance.post('/run-now')
def rebalance_run_now():
    try:
        data = request.get_json(silent=True) or {}
        snapshot_id = data.get('snapshot_id')
        dry_run = bool(data.get('dry_run', True))
        from agents.rebalance_agent import rebalance_now
        payload = {"dry_run": dry_run}
        if snapshot_id is not None:
            payload["snapshot_id"] = snapshot_id
        res = rebalance_now.invoke(payload) if hasattr(rebalance_now, 'invoke') else rebalance_now(**payload)
        return jsonify(res), 200 if res.get('success', True) else 500
    except Exception as e:  # noqa: BLE001
        return jsonify({"success": False, "error": str(e)}), 500


@bp_rebalance.route('/rules', methods=['GET', 'POST'])
def rebalance_rules():
    try:
        from tools.tools_database import list_rebalance_rules, upsert_rebalance_rule, init_trading_schema
        if request.method == 'GET':
            res = list_rebalance_rules.invoke({}) if hasattr(list_rebalance_rules, 'invoke') else list_rebalance_rules()
            return jsonify(res), 200 if res.get('success', True) else 500
        data = request.get_json(silent=True) or {}
        payload = {
            "wallet_name": data.get('wallet_name') or _default_wallet_name(),
            "drift_threshold_pct": float(data.get('drift_threshold_pct', 5.0)),
            "min_trade_tao": float(data.get('min_trade_tao', 0.05)),
            "execute_auto": bool(data.get('execute_auto', False)),
            "dry_run": bool(data.get('dry_run', True)),
            "snapshot_id": data.get('snapshot_id') or '',
        }
        try:
            _ = init_trading_schema.invoke({}) if hasattr(init_trading_schema, 'invoke') else init_trading_schema()
        except Exception:
            pass
        res = upsert_rebalance_rule.invoke(payload) if hasattr(upsert_rebalance_rule, 'invoke') else upsert_rebalance_rule(**payload)
        return jsonify(res), 200 if res.get('success', True) else 500
    except Exception as e:  # noqa: BLE001
        return jsonify({"success": False, "error": str(e)}), 500


@bp_rebalance.route('/targets', methods=['GET', 'POST'])
def rebalance_targets():
    try:
        from tools.tools_database import list_rebalance_targets, upsert_rebalance_target
        if request.method == 'GET':
            wallet = request.args.get('wallet_name') or _default_wallet_name()
            snapshot_id = request.args.get('snapshot_id')
            payload = {"wallet_name": wallet}
            if snapshot_id is not None:
                payload["snapshot_id"] = snapshot_id
            res = list_rebalance_targets.invoke(payload) if hasattr(list_rebalance_targets, 'invoke') else list_rebalance_targets(**payload)
            # Add count field for tests
            try:
                cnt = len((res or {}).get('targets') or [])
                res['count'] = cnt
            except Exception:
                pass
            return jsonify(res), 200 if res.get('success', True) else 500
        data = request.get_json(silent=True) or {}
        wallet = data.get('wallet_name') or _default_wallet_name()
        snapshot_id = data.get('snapshot_id')
        items = data.get('targets') or []
        results = []
        for it in items:
            try:
                payload = {
                    "wallet_name": wallet,
                    "netuid": int(it.get('netuid')),
                    "target_pct": float(it.get('target_pct')),
                    "snapshot_id": snapshot_id,
                }
                res = upsert_rebalance_target.invoke(payload) if hasattr(upsert_rebalance_target, 'invoke') else upsert_rebalance_target(**payload)
                results.append(res)
            except Exception as ie:
                results.append({"success": False, "error": str(ie)})
        ok = all(r.get('success', False) for r in results) if results else False
        # Include count for tests expecting numeric confirmation
        return jsonify({"success": ok, "results": results, "count": len(results)}), 200 if ok else 207
    except Exception as e:  # noqa: BLE001
        return jsonify({"success": False, "error": str(e)}), 500


@bp_rebalance.route('/active-snapshot', methods=['GET', 'POST'])
def rebalance_active_snapshot():
    try:
        from tools.tools_database import get_alert_settings, set_alert_setting, init_trading_schema
        if request.method == 'GET':
            res = get_alert_settings.invoke({"keys": ["profit_targets_snapshot_id"]}) if hasattr(get_alert_settings, 'invoke') else get_alert_settings(keys=["profit_targets_snapshot_id"])
            sid = (res.get('settings') or {}).get('profit_targets_snapshot_id') if isinstance(res, dict) else None
            return jsonify({"success": True, "snapshot_id": sid or ""})
        data = request.get_json(silent=True) or {}
        snapshot_id = str(data.get('snapshot_id') or '')
        try:
            _ = init_trading_schema.invoke({}) if hasattr(init_trading_schema, 'invoke') else init_trading_schema()
        except Exception:
            pass
        res = set_alert_setting.invoke({"key": "profit_targets_snapshot_id", "value": snapshot_id}) if hasattr(set_alert_setting, 'invoke') else set_alert_setting(key="profit_targets_snapshot_id", value=snapshot_id)
        return jsonify(res), 200 if res.get('success', True) else 500
    except Exception as e:  # noqa: BLE001
        return jsonify({"success": False, "error": str(e)}), 500
