from __future__ import annotations

import os
import uuid
import threading
from datetime import datetime
from typing import Any, Dict, List

from flask import Blueprint, jsonify, request

from config.logging_config import get_logger


bp_backtests = Blueprint("backtests", __name__, url_prefix="/api/backtests")
logger = get_logger("routes.backtests", extra={"service": "routes.backtests"})


@bp_backtests.post("/run")
def run_backtest_sync():
    try:
        data = request.get_json(force=True) or {}
        netuids = data.get("netuids") or []
        hours_from_end = int((data.get("hours_from_end") or 24))
        res = str(data.get("res") or "1h")
        strat = str(data.get("strategy_name") or "equal_weight")
        if not isinstance(netuids, list) or not netuids:
            return jsonify({"success": False, "error": "netuids required"}), 400
        # Import inside to avoid module-level coupling
        from tools.tools_backtest_simple import (
            run_backtest_equal_weight as _run_backtest_eqw,
            run_backtest_momentum as _run_backtest_mom,
            run_backtest_risk_parity as _run_backtest_rp,
        )
        fn = _run_backtest_eqw
        if strat.startswith("momentum"):
            fn = _run_backtest_mom
        elif strat.startswith("risk") or strat.startswith("rp"):
            fn = _run_backtest_rp
        resd = fn.invoke({"netuids": netuids, "hours_from_end": hours_from_end, "res": res, "strategy_name": strat}) if hasattr(fn, "invoke") else fn(netuids=netuids, hours_from_end=hours_from_end, res=res, strategy_name=strat)
        return jsonify(resd)
    except Exception as e:  # noqa: BLE001
        logger.error(f"backtests run failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


class BacktestJobManager:
    def __init__(self):
        self.jobs: Dict[str, Dict[str, Any]] = {}
        self.lock = threading.Lock()
        try:
            max_c = int(os.getenv("BACKTEST_MAX_CONCURRENCY", "2").split()[0])
        except Exception:
            max_c = 2
        self._sem = threading.Semaphore(max_c)

    def submit(self, payload: Dict[str, Any]) -> str:
        job_id = str(uuid.uuid4())
        with self.lock:
            self.jobs[job_id] = {
                "id": job_id,
                "status": "queued",
                "submitted_at": datetime.now().isoformat(),
                "payload": payload,
                "result": None,
                "error": None,
            }
        threading.Thread(target=self._worker, args=(job_id,), daemon=True).start()
        return job_id

    def _worker(self, job_id: str):
        self._sem.acquire()
        with self.lock:
            job = self.jobs.get(job_id)
            if not job:
                return
            job["status"] = "running"
            payload = dict(job.get("payload") or {})
        try:
            netuids = payload.get("netuids") or []
            hours_from_end = int(payload.get("hours_from_end") or 24)
            res = str(payload.get("res") or "1h")
            strat = str(payload.get("strategy_name") or "equal_weight")
            from tools.tools_backtest_simple import (
                run_backtest_equal_weight as _run_backtest_eqw,
                run_backtest_momentum as _run_backtest_mom,
                run_backtest_risk_parity as _run_backtest_rp,
            )
            fn = _run_backtest_eqw
            if strat.startswith("momentum"):
                fn = _run_backtest_mom
            elif strat.startswith("risk") or strat.startswith("rp"):
                fn = _run_backtest_rp
            resd = fn.invoke({"netuids": netuids, "hours_from_end": hours_from_end, "res": res, "strategy_name": strat}) if hasattr(fn, "invoke") else fn(netuids=netuids, hours_from_end=hours_from_end, res=res, strategy_name=strat)
            with self.lock:
                job = self.jobs.get(job_id)
                if job is not None:
                    job["status"] = "completed"
                    job["result"] = resd
                    job["completed_at"] = datetime.now().isoformat()
        except Exception as e:  # noqa: BLE001
            with self.lock:
                job = self.jobs.get(job_id)
                if job is not None:
                    job["status"] = "failed"
                    job["error"] = str(e)
                    job["completed_at"] = datetime.now().isoformat()
        finally:
            try:
                self._sem.release()
            except Exception:
                pass

    def get(self, job_id: str) -> Dict[str, Any]:
        with self.lock:
            return dict(self.jobs.get(job_id) or {})

    def recent(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self.lock:
            vals = list(self.jobs.values())
        vals.sort(key=lambda j: j.get("submitted_at", ""), reverse=True)
        return vals[:limit]


_jobs = BacktestJobManager()


@bp_backtests.post("/run-async")
def run_backtest_async():
    try:
        data = request.get_json(force=True) or {}
        netuids = data.get("netuids") or []
        if not isinstance(netuids, list) or not netuids:
            return jsonify({"success": False, "error": "netuids required"}), 400
        job_id = _jobs.submit({
            "netuids": netuids,
            "hours_from_end": int((data.get("hours_from_end") or 24)),
            "res": str(data.get("res") or "1h"),
            "strategy_name": str(data.get("strategy_name") or "equal_weight"),
        })
        return jsonify({"success": True, "job_id": job_id})
    except Exception as e:  # noqa: BLE001
        logger.error(f"backtests run-async failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_backtests.get("/jobs/<job_id>")
def job_status(job_id: str):
    try:
        info = _jobs.get(job_id)
        if not info:
            return jsonify({"success": False, "error": "not_found"}), 404
        return jsonify({"success": True, "job": info})
    except Exception as e:  # noqa: BLE001
        logger.error(f"backtests job status failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_backtests.get("/jobs/recent")
def jobs_recent():
    try:
        limit = int((request.args.get("limit") or "50").split()[0])
        rows = _jobs.recent(limit)
        return jsonify({"success": True, "jobs": rows})
    except Exception as e:  # noqa: BLE001
        logger.error(f"backtests jobs recent failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_backtests.get("/recent")
def recent_backtests():
    try:
        limit = int((request.args.get("limit") or "20").split()[0])
        from tools.tools_backtests_db import list_recent_backtests as _list_backtests
        res = _list_backtests(limit=limit)
        return jsonify({"success": bool(res.get("success", True)), "rows": res.get("rows", [])})
    except Exception as e:  # noqa: BLE001
        logger.error(f"backtests recent failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500


@bp_backtests.get("/<int:backtest_id>")
def get_backtest(backtest_id: int):
    try:
        from tools.tools_backtests_db import get_backtest as _get_backtest
        res = _get_backtest(backtest_id)
        ok = bool(res.get("success", True)) and bool(res.get("rows"))
        return jsonify({"success": ok, "rows": res.get("rows", [])}), (200 if ok else 404)
    except Exception as e:  # noqa: BLE001
        logger.error(f"backtests get failed: {e}")
        return jsonify({"success": False, "error": str(e)}), 500

