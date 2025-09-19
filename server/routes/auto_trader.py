from __future__ import annotations

"""
Auto-Trader Manager Routes

Endpoints to manage multiple automated trading instances, view events, and
control runtime settings. Thin wrapper around services.execution.automated_trader_manager.

Base path: /api/auto-trader
"""

from typing import Any, Dict

from flask import Blueprint, jsonify, request
from flask import Response

from config.logging_config import get_logger
from services.execution.automated_trader_manager import get_auto_trader_manager

bp_auto_trader = Blueprint("auto_trader", __name__, url_prefix="/api/auto-trader")
logger = get_logger("auto_trader_routes", extra={"service": "routes.auto_trader"})


@bp_auto_trader.get("/instances")
def list_instances():
    try:
        mgr = get_auto_trader_manager()
        return jsonify(mgr.list_instances())
    except Exception as e:  # noqa: BLE001
        logger.error(f"list_instances failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_auto_trader.post("/instances")
def create_instance():
    try:
        data: Dict[str, Any] = request.get_json(silent=True) or {}
        service_id = data.get("service_id") or data.get("name")
        if not service_id:
            return jsonify({"success": False, "error": "service_id required"}), 400
        name = data.get("name") or service_id
        cfg = data.get("config") or {}
        mgr = get_auto_trader_manager()
        out = mgr.create_instance(service_id=service_id, name=name, config=cfg)
        return jsonify(out)
    except Exception as e:  # noqa: BLE001
        logger.error(f"create_instance failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_auto_trader.post("/instances/propose-from-text")
def propose_from_text():
    try:
        data = request.get_json(silent=True) or {}
        text = (data.get("text") or "").strip()
        if not text:
            return jsonify({"success": False, "error": "text required"}), 400
        # Try orchestrator agent to propose config
        cfg = {
            "strategies": ["balanced", "momentum"],
            "execution_mode": "dry",
            "budget_tao": 0.0
        }
        try:
            from tools.tools_orchestrator import execute_agent_command
            res = execute_agent_command.invoke({
                "agent_name": "analysis_agent",
                "command": "propose_auto_trader_config",
                "parameters": {"text": text}
            }) if hasattr(execute_agent_command, 'invoke') else execute_agent_command(agent_name="analysis_agent", command="propose_auto_trader_config", parameters={"text": text})
            if res and res.get("success") and res.get("config"):
                cfg.update(res.get("config"))
        except Exception:
            # simple heuristic parse for numbers
            import re
            m = re.search(r"(\d+(?:\.\d+)?)\s*tao", text.lower())
            if m:
                try:
                    cfg["budget_tao"] = float(m.group(1))
                except Exception:
                    pass
        return jsonify({"success": True, "proposed_config": cfg})
    except Exception as e:
        logger.error(f"propose_from_text failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_auto_trader.get("/instances/<service_id>/status")
def instance_status(service_id: str):
    try:
        mgr = get_auto_trader_manager()
        return jsonify(mgr.status(service_id))
    except Exception as e:  # noqa: BLE001
        logger.error(f"instance_status failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_auto_trader.post("/instances/<service_id>/start")
def instance_start(service_id: str):
    try:
        mgr = get_auto_trader_manager()
        return jsonify(mgr.start(service_id))
    except Exception as e:  # noqa: BLE001
        logger.error(f"instance_start failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_auto_trader.post("/instances/<service_id>/stop")
def instance_stop(service_id: str):
    try:
        mgr = get_auto_trader_manager()
        return jsonify(mgr.stop(service_id))
    except Exception as e:  # noqa: BLE001
        logger.error(f"instance_stop failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_auto_trader.post("/instances/<service_id>/run-now")
def instance_run_now(service_id: str):
    try:
        mgr = get_auto_trader_manager()
        return jsonify(mgr.run_now(service_id))
    except Exception as e:  # noqa: BLE001
        logger.error(f"instance_run_now failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_auto_trader.route("/instances/<service_id>/config", methods=["GET", "POST"])
def instance_config(service_id: str):
    try:
        mgr = get_auto_trader_manager()
        if request.method == "GET":
            st = mgr.status(service_id)
            if not st.get("success"):
                return jsonify(st), 404
            return jsonify({"success": True, "config": st.get("status", {}).get("stats") or st.get("status")})
        # POST -> update selected fields
        data = request.get_json(silent=True) or {}
        allowed = {k: data[k] for k in [
            "strategies", "interval_seconds", "dry_run", "max_tao_per_cycle",
            "execution_mode", "wallet_name", "paper_user_id", "budget_tao", "fee_bps", "slippage_bps"
        ] if k in data}
        out = mgr.update_config(service_id, **allowed)
        return jsonify(out)
    except Exception as e:  # noqa: BLE001
        logger.error(f"instance_config failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_auto_trader.get("/instances/<service_id>/events")
def instance_events(service_id: str):
    try:
        limit = int((request.args.get("limit") or "50").split()[0])
        mgr = get_auto_trader_manager()
        return jsonify(mgr.get_events(service_id, limit=limit))
    except Exception as e:  # noqa: BLE001
        logger.error(f"instance_events failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_auto_trader.get("/instances/<service_id>/receipts")
def instance_receipts(service_id: str):
    try:
        limit = int((request.args.get("limit") or "100").split()[0])
        mgr = get_auto_trader_manager()
        return jsonify(mgr.get_receipts(service_id, limit=limit))
    except Exception as e:  # noqa: BLE001
        logger.error(f"instance_receipts failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_auto_trader.get("/instances/<service_id>/returns-detailed")
def instance_returns_detailed(service_id: str):
    try:
        mode = (request.args.get("mode") or "realized").lower()
        mgr = get_auto_trader_manager()
        out = mgr.returns_detailed(service_id, mode=mode)
        return jsonify(out), (200 if out.get("success") else 400)
    except Exception as e:  # noqa: BLE001
        logger.error(f"returns_detailed failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_auto_trader.get("/instances/<service_id>/returns")
def instance_returns(service_id: str):
    try:
        mgr = get_auto_trader_manager()
        # Mode parameter accepted for future expansion (realized/unrealized), currently informational
        _mode = (request.args.get("mode") or "basic").lower()
        return jsonify(mgr.returns_summary(service_id))
    except Exception as e:  # noqa: BLE001
        logger.error(f"instance_returns failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_auto_trader.get("/leaderboard")
def leaderboard():
    try:
        mgr = get_auto_trader_manager()
        res = mgr.list_instances()
        profiles = res.get("profiles") or []
        rows = []
        for p in profiles:
            sid = p.get("service_id")
            if not sid:
                continue
            summ = mgr.returns_summary(sid)
            # Include basic realized/unrealized pnl if available
            rlz = mgr.returns_detailed(sid, mode="realized")
            unrl = mgr.returns_detailed(sid, mode="unrealized")
            perf = mgr.performance_metrics(sid, timeframe=request.args.get("timeframe", "24h"), interval=request.args.get("interval", "1h"))
            s = (summ.get("summary") or {})
            rows.append({
                "service_id": sid,
                "cycles": int(s.get("cycles", 0)),
                "actions_add": int(s.get("actions_add", 0)),
                "actions_remove": int(s.get("actions_remove", 0)),
                "pnl_realized_tao": float(rlz.get("pnl_tao") or 0.0) if rlz.get("success") else 0.0,
                "pnl_unrealized_tao": float(unrl.get("pnl_tao") or 0.0) if unrl.get("success") else 0.0,
                "sharpe": float(perf.get("sharpe")) if perf.get("success") else None,
                "max_drawdown": float(perf.get("max_drawdown")) if perf.get("success") else None,
            })
        rows.sort(key=lambda r: (-r["cycles"], -r["actions_add"]))
        return jsonify({"success": True, "rows": rows})
    except Exception as e:  # noqa: BLE001
        logger.error(f"leaderboard failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_auto_trader.get("/instances/<service_id>/backtest")
def instance_backtest(service_id: str):
    try:
        timeframe = (request.args.get("timeframe") or "24h").strip()
        res_hint = (request.args.get("res_hint") or "1h").strip()
        mgr = get_auto_trader_manager()
        out = mgr.backtest_summary(service_id, timeframe=timeframe, res_hint=res_hint)
        return jsonify(out), (200 if out.get("success") else 400)
    except Exception as e:  # noqa: BLE001
        logger.error(f"instance_backtest failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_auto_trader.get("/strategies/presets")
def strategies_presets():
    """Generate a few strategies using current DB-backed context for quick start."""
    try:
        from tools.tools_strategy import generate_investment_strategy
        presets = []
        kinds = [
            ("balanced", "moderate"),
            ("momentum", "moderate"),
            ("contrarian", "moderate"),
        ]
        for stype, risk in kinds:
            if hasattr(generate_investment_strategy, 'invoke'):
                gen = generate_investment_strategy.invoke({
                    "strategy_type": stype,
                    "risk_tolerance": risk,
                    "target_timeframe": "24h",
                    "use_risk_engine": True,
                })
            else:
                gen = generate_investment_strategy(strategy_type=stype, risk_tolerance=risk, target_timeframe="24h", use_risk_engine=True)
            if gen and gen.get("success"):
                stg = gen.get("strategy") or {}
                presets.append({
                    "strategy_type": stype,
                    "risk_tolerance": risk,
                    "investment_amount": stg.get("investment_amount"),
                    "allocation": stg.get("allocation") or {},
                    "sample_reasoning": (stg.get("recommendations") or [{}])[0].get("reasoning") if stg.get("recommendations") else None,
                })
        return jsonify({"success": True, "presets": presets})
    except Exception as e:  # noqa: BLE001
        logger.error(f"strategies_presets failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_auto_trader.get("/instances/<service_id>/performance")
def instance_performance(service_id: str):
    try:
        timeframe = (request.args.get("timeframe") or "24h").strip()
        interval = (request.args.get("interval") or "1h").strip()
        mgr = get_auto_trader_manager()
        out = mgr.performance_metrics(service_id, timeframe=timeframe, interval=interval)
        return jsonify(out), (200 if out.get("success") else 400)
    except Exception as e:  # noqa: BLE001
        logger.error(f"instance_performance failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_auto_trader.get("/instances/<service_id>/insight")
def instance_insight(service_id: str):
    """Return a friendly, agent-backed insight for the last cycle."""
    try:
        mgr = get_auto_trader_manager()
        ev = mgr.get_events(service_id, limit=1)
        rows = ev.get("events") or []
        payload = (rows[0].get("payload") if rows else None) or {}
        # Try agent path first
        try:
            from tools.tools_orchestrator import execute_agent_command
            summary = execute_agent_command.invoke({
                "agent_name": "analysis_agent",
                "command": "summarize_payload",
                "parameters": {"payload": payload, "focus": "auto_trader_cycle_reasoning"}
            }) if hasattr(execute_agent_command, 'invoke') else execute_agent_command(agent_name="analysis_agent", command="summarize_payload", parameters={"payload": payload, "focus": "auto_trader_cycle_reasoning"})
            if summary and summary.get("success", True):
                return jsonify({"success": True, "insight": summary})
        except Exception:
            pass
        # Fallback local summarization
        try:
            import json
            res = payload.get("results") or []
            strat = res[0].get("strategy") if res else None
            reasoning = None
            if isinstance(strat, dict):
                recs = strat.get("recommendations") or []
                if recs:
                    reasoning = recs[0].get("reasoning")
            return jsonify({"success": True, "insight": {"reasoning": reasoning, "raw": json.dumps(payload)[:4000]}})
        except Exception:
            return jsonify({"success": True, "insight": {"message": "No data"}})
    except Exception as e:  # noqa: BLE001
        logger.error(f"instance_insight failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_auto_trader.get("/instances/<service_id>/returns/export")
def instance_returns_export(service_id: str):
    try:
        fmt = (request.args.get("format") or "csv").lower()
        mode = (request.args.get("mode") or "realized").lower()
        mgr = get_auto_trader_manager()
        if fmt == "csv":
            det = mgr.returns_detailed(service_id, mode=mode)
            if not det.get("success"):
                return jsonify(det), 400
            import io, csv
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(["service_id", "mode", "pnl_tao"])
            writer.writerow([service_id, det.get("mode"), det.get("pnl_tao")])
            return Response(output.getvalue(), mimetype='text/csv', headers={'Content-Disposition': f'attachment; filename="{service_id}_pnl_{mode}.csv"'})
        if fmt == "png":
            import io
            import matplotlib
            matplotlib.use('Agg')
            import matplotlib.pyplot as plt
            chart_type = (request.args.get("type") or "equity").lower()
            fig, ax = plt.subplots(figsize=(6,3))
            if chart_type == "bar":
                rlz = mgr.returns_detailed(service_id, mode="realized")
                unrl = mgr.returns_detailed(service_id, mode="unrealized")
                vals = [float(rlz.get("pnl_tao") or 0.0) if rlz.get("success") else 0.0,
                        float(unrl.get("pnl_tao") or 0.0) if unrl.get("success") else 0.0]
                ax.bar(["realized","unrealized"], vals, color=["#22c55e", "#3b82f6"]) 
                ax.set_title(f"PnL (TAO) for {service_id}")
            else:
                perf = mgr.performance_metrics(service_id)
                pts = perf.get("points") or []
                if pts:
                    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
                    ax.plot(xs, ys, color="#10b981")
                    ax.set_title(f"Equity (norm) {service_id}")
            buf = io.BytesIO()
            plt.tight_layout()
            fig.savefig(buf, format='png')
            plt.close(fig)
            buf.seek(0)
            from flask import send_file
            return send_file(buf, mimetype='image/png', download_name=f"{service_id}_{chart_type}.png")
        return jsonify({"success": False, "error": "unsupported_format"}), 400
    except Exception as e:  # noqa: BLE001
        logger.error(f"returns_export failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500
