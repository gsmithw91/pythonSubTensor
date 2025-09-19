from __future__ import annotations

from typing import Any, Dict, List, Optional

from flask import Blueprint, jsonify, request

from config.logging_config import get_logger
from services.paper_trading.paper_trading_service import get_paper_trading_service

bp_paper = Blueprint("paper", __name__, url_prefix="/api/paper")
logger = get_logger("routes.paper", extra={"service": "routes.paper"})


@bp_paper.post("/wallets")
def create_wallet():
    try:
        data = request.get_json(force=True) or {}
        user_id = str(data.get("user_id") or "")
        name = data.get("name")
        initial_usd = float(data.get("initial_usd") or 0.0)
        initial_tao = float(data.get("initial_tao") or 0.0)
        if not user_id:
            return jsonify({"success": False, "error": "user_id_required"}), 400
        svc = get_paper_trading_service()
        res = svc.create_wallet(user_id, name, initial_usd, initial_tao)
        code = 200 if res.get("success") else 400
        return jsonify(res), code
    except Exception as e:
        logger.error(f"create_wallet failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_paper.get("/wallets/<int:wallet_id>")
def get_wallet(wallet_id: int):
    try:
        svc = get_paper_trading_service()
        port = svc.portfolio(wallet_id)
        code = 200 if port.get("success") else (404 if port.get("error") == "not_found" else 400)
        return jsonify(port), code
    except Exception as e:
        logger.error(f"get_wallet failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

@bp_paper.get("/wallets/by-user/<user_id>")
def get_wallet_by_user(user_id: str):
    try:
        svc = get_paper_trading_service()
        res = svc.find_wallet_by_user(str(user_id))
        code = 200 if res.get("success") else 404
        return jsonify(res), code
    except Exception as e:
        logger.error(f"get_wallet_by_user failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_paper.post("/trade")
def trade():
    try:
        data = request.get_json(force=True) or {}
        wallet_id = int((data.get("wallet_id") or 0))
        asset_type = str(data.get("asset_type") or "")
        side = str(data.get("side") or "")
        asset_id = data.get("asset_id")
        qty = data.get("qty")
        usd_amount = data.get("usd_amount")
        tao_amount = data.get("tao_amount")
        fee_tao = float(data.get("fee") or data.get("fee_tao") or 0.0)
        if not wallet_id:
            return jsonify({"success": False, "error": "wallet_id_required"}), 400
        svc = get_paper_trading_service()
        res = svc.trade(
            wallet_id=wallet_id,
            asset_type=asset_type,
            side=side,
            asset_id=(int(asset_id) if asset_id is not None else None),
            qty=(float(qty) if qty is not None else None),
            usd_amount=(float(usd_amount) if usd_amount is not None else None),
            tao_amount=(float(tao_amount) if tao_amount is not None else None),
            fee_tao=fee_tao,
        )
        if not res.success:
            return jsonify({"success": False, "error": res.error}), 400
        # Return updated portfolio snapshot
        port = get_paper_trading_service().portfolio(wallet_id)
        return jsonify({"success": True, "trade": res.trade, "wallet": res.wallet, "portfolio": port}), 200
    except Exception as e:
        logger.error(f"trade failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_paper.get("/portfolio/<int:wallet_id>")
def portfolio(wallet_id: int):
    try:
        svc = get_paper_trading_service()
        res = svc.portfolio(wallet_id)
        code = 200 if res.get("success") else 400
        return jsonify(res), code
    except Exception as e:
        logger.error(f"portfolio failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_paper.post("/wallets/fund")
def fund_wallet():
    try:
        data = request.get_json(force=True) or {}
        wallet_id = int((data.get("wallet_id") or 0))
        usd_amount = float(data.get("usd_amount") or 0.0)
        tao_amount = float(data.get("tao_amount") or 0.0)
        note = data.get("note")
        if not wallet_id:
            return jsonify({"success": False, "error": "wallet_id_required"}), 400
        if (usd_amount <= 0.0) and (tao_amount <= 0.0):
            return jsonify({"success": False, "error": "positive_amount_required"}), 400
        svc = get_paper_trading_service()
        res = svc.fund_wallet(wallet_id, usd_amount, tao_amount, note)
        code = 200 if res.get("success") else 400
        return jsonify(res), code
    except Exception as e:
        logger.error(f"fund_wallet failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_paper.post("/simulate")
def simulate():
    try:
        from flask import Response
        import io
        data = request.get_json(force=True) or {}
        wallet_id = int((data.get("wallet_id") or 0))
        netuids = [int(n) for n in (data.get("netuids") or [])]
        weights = data.get("weights")
        start_unix = int(data.get("start_unix") or 0)
        end_unix = int(data.get("end_unix") or 0)
        fmt = (request.args.get("format") or str(data.get("format") or "")).strip().lower()
        if not wallet_id or not netuids or not start_unix or not end_unix:
            return jsonify({"success": False, "error": "wallet_id, netuids, start_unix, end_unix required"}), 400
        svc = get_paper_trading_service()
        fee_pct = data.get("fee_pct", 0.0)
        slippage_pct = data.get("slippage_pct", 0.0)
        checkpoints = data.get("checkpoints")
        res = svc.simulate_buy_hold(
            wallet_id,
            netuids,
            weights,
            start_unix,
            end_unix,
            interval=str(data.get("interval") or "1h"),
            fee_pct=fee_pct,
            slippage_pct=slippage_pct,
            checkpoints=checkpoints,
        )
        if not res.get("success"):
            return jsonify(res), 400
        # Optional CSV
        if fmt == "csv":
            import csv
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(["ts","mtm_usd","liquidation_usd","realized_pnl_usd","unrealized_pnl_usd"])
            for row in res.get("timeline") or []:
                writer.writerow([
                    row.get("ts"),
                    f"{float(row.get('mtm_usd') or 0.0):.6f}",
                    f"{float(row.get('liquidation_usd') or 0.0):.6f}",
                    f"{float(row.get('realized_pnl_usd') or 0.0):.6f}",
                    f"{float(row.get('unrealized_pnl_usd') or 0.0):.6f}",
                ])
            return Response(output.getvalue(), mimetype="text/csv")
        # Optional PNG
        if fmt == "png":
            try:
                import matplotlib.pyplot as plt  # type: ignore
                buf = io.BytesIO()
                xs = [int(r.get("ts")) for r in (res.get("timeline") or [])]
                mtm = [float(r.get("mtm_usd") or 0.0) for r in (res.get("timeline") or [])]
                liq = [float(r.get("liquidation_usd") or 0.0) for r in (res.get("timeline") or [])]
                plt.figure(figsize=(6,3))
                if xs:
                    plt.plot(xs, mtm, label="MTM USD")
                    plt.plot(xs, liq, label="Liq USD")
                    plt.legend()
                    plt.tight_layout()
                plt.savefig(buf, format="png")
                plt.close()
                buf.seek(0)
                return Response(buf.getvalue(), mimetype="image/png")
            except Exception as e:
                return jsonify({"success": False, "error": f"plot_failed: {e}"}), 500
        return jsonify(res), 200
    except Exception as e:
        logger.error(f"simulate failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_paper.get("/leaderboard")
def leaderboard():
    try:
        from flask import Response
        import io, csv
        svc = get_paper_trading_service()
        res = svc.leaderboard()
        fmt = (request.args.get("format") or "").strip().lower()
        if fmt == "csv" and res.get("success"):
            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow(["wallet_id","name","total_value_usd","pnl_usd"])
            for r in res.get("leaderboard") or []:
                writer.writerow([
                    r.get("wallet_id"),
                    (r.get("name") or ""),
                    f"{float(r.get('total_value_usd') or 0.0):.6f}",
                    f"{float(r.get('pnl_usd') or 0.0):.6f}",
                ])
            return Response(output.getvalue(), mimetype="text/csv")
        return jsonify(res), 200
    except Exception as e:
        logger.error(f"leaderboard failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500
