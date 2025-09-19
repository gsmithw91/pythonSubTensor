#!/usr/bin/env python3
"""
Automated Trader Manager

Manages multiple AutomatedTradingService instances with DB-backed profiles and
lightweight event logging. Provides a simple in-memory registry of live instances
and persists profiles/configs to the generic DB for restart resilience.

Tables (created on demand via GenericDBService):
- auto_trader_profiles(service_id TEXT PRIMARY KEY, name TEXT, config TEXT, created_at TEXT, updated_at TEXT)
- auto_trader_events(id INTEGER PRIMARY KEY AUTOINCREMENT, service_id TEXT, ts TEXT, level TEXT, kind TEXT, message TEXT, payload TEXT)

NOTE: This is a minimal scaffold to enable endpoints + tests. It delegates
execution to AutomatedTradingService and captures best-effort events.
"""

from __future__ import annotations

import json
import threading
from datetime import datetime
from typing import Any, Dict, List, Optional

from config.logging_config import get_logger
from services.core.generic_db_service import get_generic_db_service
from services.execution.automated_trading_service import AutomatedTradingService

logger = get_logger("auto_trader_manager", extra={"service": "auto_trader"})


class AutomatedTraderManager:
    name = "automated_trader_manager"
    version = "0.1.0"

    def __init__(self) -> None:
        self._instances: Dict[str, AutomatedTradingService] = {}
        self._lock = threading.RLock()
        self._ensure_tables()
        # Best-effort hydrate instances from stored profiles (stopped by default)
        try:
            gdb = get_generic_db_service()
            res = gdb.query("SELECT service_id, config FROM auto_trader_profiles")
            rows = res.get("rows") or []
            with self._lock:
                for r in rows:
                    sid = r.get("service_id")
                    if not sid or sid in self._instances:
                        continue
                    cfg = {}
                    try:
                        cfg = json.loads(r.get("config") or "{}")
                    except Exception:
                        cfg = {}
                    svc = AutomatedTradingService(
                        interval_seconds=cfg.get("interval_seconds"),
                        strategies=cfg.get("strategies"),
                        dry_run=cfg.get("dry_run"),
                        max_tao_per_cycle=cfg.get("max_tao_per_cycle"),
                        execution_mode=cfg.get("execution_mode"),
                        wallet_name=cfg.get("wallet_name"),
                        paper_user_id=cfg.get("paper_user_id"),
                        budget_tao=cfg.get("budget_tao"),
                        fee_bps=cfg.get("fee_bps"),
                        slippage_bps=cfg.get("slippage_bps"),
                        live_enabled=cfg.get("live_enabled"),
                        auto_duration_hours=cfg.get("auto_duration_hours"),
                    )
                    try:
                        svc.service_id = str(sid)
                    except Exception:
                        pass
                    self._load_runtime_for(sid, svc)
                    self._instances[sid] = svc
        except Exception:
            pass

    # ---------- DB setup ----------
    def _ensure_tables(self) -> None:
        gdb = get_generic_db_service()
        gdb.create_table(
            table="auto_trader_profiles",
            schema={
                "service_id": "TEXT PRIMARY KEY",
                "name": "TEXT",
                "config": "TEXT",
                "created_at": "TEXT",
                "updated_at": "TEXT",
            },
            primary_key=["service_id"],
            if_not_exists=True,
        )
        gdb.create_table(
            table="auto_trader_events",
            schema={
                "id": "INTEGER PRIMARY KEY AUTOINCREMENT",
                "service_id": "TEXT",
                "ts": "TEXT",
                "level": "TEXT",
                "kind": "TEXT",
                "message": "TEXT",
                "payload": "TEXT",
            },
            primary_key=["id"],
            if_not_exists=True,
        )
        try:
            gdb.create_index("auto_trader_events", ["service_id", "ts"], unique=False, index_name="idx_auto_trader_events_service_ts")
        except Exception:
            pass
        # Receipts
        gdb.create_table(
            table="auto_trader_receipts",
            schema={
                "id": "INTEGER PRIMARY KEY AUTOINCREMENT",
                "service_id": "TEXT",
                "ts": "TEXT",
                "mode": "TEXT",
                "side": "TEXT",
                "netuid": "INTEGER",
                "amount_tao": "REAL",
                "price_close": "REAL",
                "fee_bps": "REAL",
                "slippage_bps": "REAL",
                "strategy": "TEXT"
            },
            primary_key=["id"],
            if_not_exists=True,
        )
        try:
            gdb.create_index("auto_trader_receipts", ["service_id", "ts"], unique=False, index_name="idx_auto_trader_receipts_service_ts")
        except Exception:
            pass
        # Runtime table
        gdb.create_table(
            table="auto_trader_runtime",
            schema={
                "service_id": "TEXT PRIMARY KEY",
                "budget_spent": "REAL",
                "last_cycle": "TEXT",
                "live_enabled": "INTEGER",
                "auto_duration_end_ts": "TEXT"
            },
            primary_key=["service_id"],
            if_not_exists=True,
        )

    # ---------- Instances ----------
    def create_instance(self, service_id: str, name: Optional[str] = None, config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Create a profile row and instantiate a new AutomatedTradingService (stopped)."""
        cfg = config or {}
        now = datetime.utcnow().isoformat()
        gdb = get_generic_db_service()
        gdb.upsert_rows(
            table="auto_trader_profiles",
            rows=[{
                "service_id": service_id,
                "name": name or service_id,
                "config": json.dumps(cfg),
                "created_at": now,
                "updated_at": now,
            }],
            key_columns=["service_id"],
        )
        with self._lock:
            if service_id in self._instances:
                return {"success": True, "service_id": service_id, "exists": True}
            svc = AutomatedTradingService(
                interval_seconds=cfg.get("interval_seconds"),
                strategies=cfg.get("strategies"),
                dry_run=cfg.get("dry_run"),
                max_tao_per_cycle=cfg.get("max_tao_per_cycle"),
                execution_mode=cfg.get("execution_mode"),
                wallet_name=cfg.get("wallet_name"),
                paper_user_id=cfg.get("paper_user_id"),
                budget_tao=cfg.get("budget_tao"),
                fee_bps=cfg.get("fee_bps"),
                slippage_bps=cfg.get("slippage_bps"),
                live_enabled=cfg.get("live_enabled"),
                auto_duration_hours=cfg.get("auto_duration_hours"),
            )
            try:
                svc.service_id = str(service_id)
            except Exception:
                pass
            try:
                if cfg.get("budget_spent") is not None:
                    svc.stats["budget_spent"] = float(cfg.get("budget_spent"))
            except Exception:
                pass
            self._instances[service_id] = svc
        self._log_event(service_id, "info", "create", f"Created instance {service_id}", cfg)
        return {"success": True, "service_id": service_id}

    def list_instances(self) -> Dict[str, Any]:
        gdb = get_generic_db_service()
        res = gdb.query("SELECT service_id, name, config, created_at, updated_at FROM auto_trader_profiles ORDER BY created_at ASC")
        rows = res.get("rows") or []
        # Include in-memory instances not yet persisted (defensive)
        with self._lock:
            persisted_ids = {r.get("service_id") for r in rows}
            for sid, svc in self._instances.items():
                if sid not in persisted_ids:
                    try:
                        rows.append({
                            "service_id": sid,
                            "name": sid,
                            "config": json.dumps(svc.get_config() if hasattr(svc, 'get_config') else {}),
                            "created_at": None,
                            "updated_at": None,
                        })
                    except Exception:
                        rows.append({"service_id": sid, "name": sid})
        return {"success": True, "profiles": rows}

    def get_instance(self, service_id: str) -> Optional[AutomatedTradingService]:
        with self._lock:
            return self._instances.get(service_id)

    def status(self, service_id: str) -> Dict[str, Any]:
        svc = self.get_instance(service_id)
        if svc is None:
            return {"success": False, "error": "not_found"}
        return {"success": True, "service_id": service_id, "status": svc.status(), "metrics": svc.get_metrics()}

    def start(self, service_id: str) -> Dict[str, Any]:
        svc = self.get_instance(service_id)
        if svc is None:
            return {"success": False, "error": "not_found"}
        out = svc.start()
        if out.get("success"):
            self._log_event(service_id, "info", "start", "Service started", {})
        return out

    def stop(self, service_id: str) -> Dict[str, Any]:
        svc = self.get_instance(service_id)
        if svc is None:
            return {"success": False, "error": "not_found"}
        out = svc.stop()
        if out.get("success"):
            self._log_event(service_id, "info", "stop", "Service stopped", {})
        return out

    def run_now(self, service_id: str) -> Dict[str, Any]:
        svc = self.get_instance(service_id)
        if svc is None:
            return {"success": False, "error": "not_found"}
        out = svc.run_now()
        self._log_event(service_id, "info", "run_now", "Manual cycle", out)
        # Persist runtime (e.g., budget_spent)
        try:
            self._persist_config(service_id, svc.get_config())
        except Exception:
            pass
        # Log receipts for PnL
        try:
            self._log_receipts_from_result(service_id, svc, out)
        except Exception:
            pass
        return out

    def _fetch_latest_price(self, netuid: int) -> float:
        try:
            from tools.tools_ohlc_db import ohlc_query
            res = ohlc_query(None, "1m", [int(netuid)], None, None, 1)
            rows = (res or {}).get("rows") or []
            if rows:
                return float(rows[-1].get("close") or 0.0)
        except Exception:
            pass
        return 0.0

    def _log_receipts_from_result(self, service_id: str, svc: AutomatedTradingService, result: Dict[str, Any]) -> None:
        gdb = get_generic_db_service()
        r = result or {}
        body = r.get("result") or {}
        mode = str(body.get("mode") or svc.execution_mode or ("dry" if svc.dry_run else "live"))
        fee_bps = float(svc.fee_bps or 0.0)
        slippage_bps = float(svc.slippage_bps or 0.0)
        executed_add = body.get("executed_add") or body.get("planned_add") or []
        executed_remove = body.get("executed_remove") or body.get("planned_remove") or []
        rows = []
        now = datetime.utcnow().isoformat()
        for op in executed_add:
            nid = int(op.get("netuid")) if op.get("netuid") is not None else int(op.get("subnet_id"))
            amt = float(op.get("amount") or op.get("amount_tao") or 0.0)
            price = self._fetch_latest_price(nid)
            rows.append({
                "service_id": service_id,
                "ts": now,
                "mode": mode,
                "side": "buy",
                "netuid": nid,
                "amount_tao": amt,
                "price_close": price,
                "fee_bps": fee_bps,
                "slippage_bps": slippage_bps,
                "strategy": ",".join(svc.strategies or [])
            })
        for op in executed_remove:
            nid = int(op.get("netuid")) if op.get("netuid") is not None else int(op.get("subnet_id"))
            amt = float(op.get("alpha") or op.get("amount") or 0.0)
            price = self._fetch_latest_price(nid)
            rows.append({
                "service_id": service_id,
                "ts": now,
                "mode": mode,
                "side": "sell",
                "netuid": nid,
                "amount_tao": amt,
                "price_close": price,
                "fee_bps": fee_bps,
                "slippage_bps": slippage_bps,
                "strategy": ",".join(svc.strategies or [])
            })
        if rows:
            gdb.insert_rows("auto_trader_receipts", rows)
            # Broadcast receipts (best-effort)
            try:
                import server.app_enhanced as mod
                mod.socketio.emit('auto_trader_receipts', {
                    "service_id": service_id,
                    "rows": rows,
                }, room=f"auto_trader:{service_id}", broadcast=True)
            except Exception:
                pass
            # Alert to Discord via AlertsRouterService
            try:
                from server.service_hub import get_alerts_router_service
                ars = get_alerts_router_service()
                if ars is not None:
                    msg = f"AutoTrader {service_id}: {len(rows)} trade(s) executed"
                    payload = {
                        "service_id": service_id,
                        "trades": [{"side": r["side"], "netuid": r["netuid"], "amount": r["amount_tao"], "price": r["price_close"], "mode": r["mode"]} for r in rows],
                        "links": {
                            "csv": f"/api/auto-trader/instances/{service_id}/returns/export?format=csv&mode=realized",
                            "png": f"/api/auto-trader/instances/{service_id}/returns/export?format=png&type=bar",
                        }
                    }
                    ars.emit_alert(source="auto_trader", severity="info", message=msg, payload=payload, channels=["discord"])  # type: ignore
            except Exception:
                pass

    def get_receipts(self, service_id: str, limit: int = 100) -> Dict[str, Any]:
        gdb = get_generic_db_service()
        res = gdb.query("SELECT * FROM auto_trader_receipts WHERE service_id = ? ORDER BY id DESC LIMIT ?", [service_id, limit])
        return {"success": True, "rows": res.get("rows") or []}

    def returns_detailed(self, service_id: str, mode: str = "realized") -> Dict[str, Any]:
        gdb = get_generic_db_service()
        res = gdb.query("SELECT ts, side, netuid, amount_tao, price_close, fee_bps, slippage_bps FROM auto_trader_receipts WHERE service_id = ? ORDER BY ts ASC, id ASC", [service_id])
        rows = res.get("rows") or []
        from collections import defaultdict, deque
        buys: Dict[int, deque] = defaultdict(deque)
        realized = 0.0
        for rr in rows:
            side = (rr.get("side") or "").lower()
            nid = int(rr.get("netuid"))
            qty = float(rr.get("amount_tao") or 0.0)
            price = float(rr.get("price_close") or 0.0)
            cost_adj = 1.0 - (float(rr.get("fee_bps") or 0.0) + float(rr.get("slippage_bps") or 0.0)) / 10000.0
            if side == "buy":
                buys[nid].append([qty, price / cost_adj if cost_adj > 0 else price])
            elif side == "sell":
                remaining = qty
                sell_price = price * cost_adj
                while remaining > 1e-12 and buys[nid]:
                    bqty, bprice = buys[nid][0]
                    use = min(remaining, bqty)
                    realized += use * (sell_price - bprice)
                    bqty -= use
                    remaining -= use
                    if bqty <= 1e-12:
                        buys[nid].popleft()
                    else:
                        buys[nid][0][0] = bqty
        if mode == "realized":
            return {"success": True, "mode": mode, "pnl_tao": realized}
        # unrealized: value remaining lots at latest price
        latest: Dict[int, float] = {}
        for nid in buys.keys():
            latest[nid] = self._fetch_latest_price(nid)
        unreal = 0.0
        for nid, dq in buys.items():
            lp = float(latest.get(nid) or 0.0)
            for bqty, bprice in dq:
                unreal += bqty * (lp - bprice)
        return {"success": True, "mode": "unrealized", "pnl_tao": unreal}

    def performance_metrics(self, service_id: str, timeframe: str = "24h", interval: str = "1h") -> Dict[str, Any]:
        """Compute Sharpe (hourly) and max drawdown from OHLC DB using allocation weights."""
        try:
            svc = self.get_instance(service_id)
            if svc is None:
                return {"success": False, "error": "not_found"}
            # Get allocation via strategy generator
            from tools.tools_strategy import generate_investment_strategy
            if hasattr(generate_investment_strategy, 'invoke'):
                gen = generate_investment_strategy.invoke({
                    "strategy_type": (svc.strategies or ["balanced"])[0],
                    "investment_amount": float(svc.max_tao_per_cycle or 0.0),
                    "target_timeframe": timeframe,
                    "use_risk_engine": True,
                })
            else:
                gen = generate_investment_strategy(strategy_type=(svc.strategies or ["balanced"])[0], investment_amount=float(svc.max_tao_per_cycle or 0.0), target_timeframe=timeframe, use_risk_engine=True)
            if not gen or not gen.get("success"):
                return {"success": False, "error": "strategy_gen_failed"}
            stg = gen.get("strategy") or {}
            alloc = stg.get("allocation") or {}
            if not alloc:
                return {"success": False, "error": "no_allocation"}
            netuids = [int(k) for k in alloc.keys()]
            # Fetch OHLC series from DB
            from tools.tools_ohlc_db import ohlc_query
            import time
            import math
            import numpy as np
            now = int(time.time())
            def tf_to_seconds(tf: str) -> int:
                m = tf.lower()
                if m.endswith('h'): return int(float(m[:-1]) * 3600)
                if m.endswith('d'): return int(float(m[:-1]) * 86400)
                if m.endswith('m'): return int(float(m[:-1]) * 60)
                return 24*3600
            window = tf_to_seconds(timeframe)
            start_unix = now - window
            res = ohlc_query(None, interval, netuids, start_unix, None, 100000) if not hasattr(ohlc_query,'invoke') else ohlc_query.invoke({"db_path": None, "interval": interval, "netuids": netuids, "start_unix": start_unix, "end_unix": None, "limit": 100000})
            rows = res.get("rows") or []
            # If no rows, attempt a backfill for the timeframe/interval preset and retry once
            if not rows:
                try:
                    from tools.tools_services_client import ohlc_backfill_preset_tool
                    preset = "last_24h_1h"
                    tf = (timeframe or "").lower()
                    if tf.endswith('7d'): preset = "last_7d_4h"
                    if tf.endswith('30d'): preset = "last_30d_1d"
                    _ = ohlc_backfill_preset_tool(preset)
                except Exception:
                    pass
                try:
                    res = ohlc_query(None, interval, netuids, start_unix, None, 100000) if not hasattr(ohlc_query,'invoke') else ohlc_query.invoke({"db_path": None, "interval": interval, "netuids": netuids, "start_unix": start_unix, "end_unix": None, "limit": 100000})
                    rows = res.get("rows") or []
                except Exception:
                    rows = []
            if not rows:
                return {"success": False, "error": "no_ohlc"}
            # Group by timestamp, build portfolio close as weighted sum of normalized prices
            from collections import defaultdict
            per_n_closes: Dict[int, Dict[int, float]] = defaultdict(dict)
            ts_set = set()
            for r in rows:
                try:
                    n = int(r.get("netuid")); ts = int(r.get("timestamp_unix")); c = float(r.get("close"))
                except Exception:
                    continue
                per_n_closes[n][ts] = c
                ts_set.add(ts)
            if not ts_set:
                return {"success": False, "error": "no_timeseries"}
            timestamps = sorted(ts_set)
            # Baseline first close per netuid
            base_price: Dict[int, float] = {}
            for n in netuids:
                cs = per_n_closes.get(n, {})
                if cs:
                    base_price[n] = cs.get(min(cs.keys()), list(cs.values())[0])
            total_amt = sum(float(v) for v in alloc.values()) or 1.0
            weights = {int(k): float(v)/total_amt for k,v in alloc.items()}
            equity = []
            for ts in timestamps:
                pv = 0.0
                for n, w in weights.items():
                    c = per_n_closes.get(n, {}).get(ts)
                    b = base_price.get(n)
                    if c is not None and b and b > 0:
                        pv += w * (c / b)
                if pv > 0:
                    equity.append((ts, pv))
            if len(equity) < 3:
                return {"success": False, "error": "short_series"}
            # Hourly returns from equity
            eq_vals = np.array([v for _, v in equity], dtype=float)
            rets = np.diff(eq_vals) / eq_vals[:-1]
            if rets.size < 2 or float(np.std(rets)) == 0.0:
                sharpe = 0.0
            else:
                sharpe = float((np.mean(rets) / (np.std(rets) + 1e-12)) * math.sqrt(max(1, len(rets))))
            # Max drawdown
            peak = -1e9
            max_dd = 0.0
            for v in eq_vals:
                if v > peak: peak = v
                dd = (peak - v) / peak if peak > 0 else 0.0
                if dd > max_dd: max_dd = dd
            return {"success": True, "sharpe": sharpe, "max_drawdown": max_dd, "points": equity[-200:]}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def update_config(self, service_id: str, **kwargs) -> Dict[str, Any]:
        svc = self.get_instance(service_id)
        if svc is None:
            return {"success": False, "error": "not_found"}
        out = svc.update_config(**kwargs)
        if out.get("success"):
            self._persist_config(service_id, out.get("config") or {})
            self._log_event(service_id, "info", "config", "Config updated", out.get("config") or {})
        return out

    def get_events(self, service_id: str, limit: int = 50) -> Dict[str, Any]:
        gdb = get_generic_db_service()
        res = gdb.query("SELECT id, ts, level, kind, message, payload FROM auto_trader_events WHERE service_id = ? ORDER BY id DESC LIMIT ?", [service_id, limit])
        return {"success": True, "events": res.get("rows") or []}

    def _persist_config(self, service_id: str, config: Dict[str, Any]) -> None:
        gdb = get_generic_db_service()
        gdb.upsert_rows(
            table="auto_trader_profiles",
            rows=[{
                "service_id": service_id,
                "config": json.dumps(config),
                "updated_at": datetime.utcnow().isoformat(),
            }],
            key_columns=["service_id"],
        )

    def _log_event(self, service_id: str, level: str, kind: str, message: str, payload: Dict[str, Any]) -> None:
        try:
            gdb = get_generic_db_service()
            gdb.insert_rows(
                table="auto_trader_events",
                rows=[{
                    "service_id": service_id,
                    "ts": datetime.utcnow().isoformat(),
                    "level": level,
                    "kind": kind,
                    "message": message,
                    "payload": json.dumps(payload or {}),
                }]
            )
            # WebSocket broadcast (best-effort)
            try:
                import server.app_enhanced as mod
                mod.socketio.emit('auto_trader_event', {
                    "service_id": service_id,
                    "level": level,
                    "kind": kind,
                    "message": message,
                    "payload": payload,
                }, room=f"auto_trader:{service_id}", broadcast=True)
            except Exception:
                pass
        except Exception as e:
            logger.warning(f"event log failed: {e}")

    # ---------- Auto-start flagged instances ----------
    def auto_start_instances(self) -> Dict[str, Any]:
        try:
            gdb = get_generic_db_service()
            res = gdb.query("SELECT service_id, config FROM auto_trader_profiles")
            rows = res.get("rows") or []
            started = []
            for r in rows:
                sid = r.get("service_id")
                if not sid:
                    continue
                try:
                    cfg = json.loads(r.get("config") or "{}")
                except Exception:
                    cfg = {}
                if not cfg.get("auto_start"):
                    continue
                self.create_instance(sid, name=sid, config=cfg)
                svc = self.get_instance(sid)
                if svc and not svc.is_running():
                    out = svc.start()
                    if out.get("success"):
                        started.append(sid)
            return {"success": True, "started": started}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # ---------- Backtest (approximate) ----------
    def backtest_summary(self, service_id: str, timeframe: str = "24h", res_hint: str = "1h") -> Dict[str, Any]:
        try:
            svc = self.get_instance(service_id)
            if svc is None:
                return {"success": False, "error": "not_found"}
            from tools.tools_strategy import generate_investment_strategy
            strat_type = (svc.strategies or ["balanced"])[0]
            amt = float(svc.max_tao_per_cycle or 0.0) or 0.0
            if hasattr(generate_investment_strategy, 'invoke'):
                gen = generate_investment_strategy.invoke({
                    "strategy_type": strat_type,
                    "investment_amount": amt,
                    "target_timeframe": timeframe,
                    "use_risk_engine": True,
                })
            else:
                gen = generate_investment_strategy(strategy_type=strat_type, investment_amount=amt, target_timeframe=timeframe, use_risk_engine=True)
            if not gen or not gen.get("success"):
                return {"success": False, "error": "strategy_gen_failed"}
            stg = gen.get("strategy") or {}
            alloc = stg.get("allocation") or {}
            if not alloc:
                return {"success": False, "error": "no_allocation"}
            netuids = [int(k) for k in alloc.keys()]
            from tools.tools_returns_quick import quick_returns_summary
            ret = quick_returns_summary.invoke({
                "netuids": netuids,
                "timeframe": timeframe,
                "res_hint": res_hint,
                "mode": "all",
                "top_n": len(netuids)
            }) if hasattr(quick_returns_summary, 'invoke') else quick_returns_summary(netuids=netuids, timeframe=timeframe, res_hint=res_hint, mode="all", top_n=len(netuids))
            rows = (ret.get("summary", {}) or {}).get("rows", []) if isinstance(ret, dict) else []
            returns_map = {int(r.get("netuid")): float(r.get("return_pct", 0.0)) for r in rows}
            total_amt = sum(float(v) for v in alloc.values()) or 1.0
            weighted_return_pct = 0.0
            for k, v in alloc.items():
                nid = int(k)
                w = float(v) / total_amt
                r = returns_map.get(nid, 0.0)
                weighted_return_pct += w * r
            pnl_tao = (amt or total_amt) * (weighted_return_pct / 100.0)
            return {"success": True, "timeframe": timeframe, "return_pct": weighted_return_pct, "pnl_tao": pnl_tao, "netuids": netuids}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # ---------- Returns (best-effort summary) ----------
    def returns_summary(self, service_id: str) -> Dict[str, Any]:
        """Compute a lightweight returns summary from logged events (placeholder).

        For now, aggregates total cycles and action counts from 'run_now' events. A future
        iteration can join with realized PnL from execution receipts.
        """
        gdb = get_generic_db_service()
        res = gdb.query(
            "SELECT payload FROM auto_trader_events WHERE service_id = ? AND kind = 'run_now' ORDER BY id ASC",
            [service_id],
        )
        rows = res.get("rows") or []
        total_cycles = len(rows)
        total_add = 0
        total_remove = 0
        for r in rows:
            try:
                p = json.loads(r.get("payload") or "{}")
                results = p.get("results") or []
                for rr in results:
                    actions = rr.get("actions") or {}
                    total_add += int(actions.get("add", 0))
                    total_remove += int(actions.get("remove", 0))
            except Exception:
                pass
        # Fallback to in-memory stats if no events yet recorded
        if total_cycles == 0:
            svc = self.get_instance(service_id)
            if svc is not None:
                try:
                    total_cycles = int((svc.get_metrics() or {}).get("cycles", 0))
                except Exception:
                    pass
        return {
            "success": True,
            "service_id": service_id,
            "summary": {
                "cycles": total_cycles,
                "actions_add": total_add,
                "actions_remove": total_remove,
            },
        }


# Global singleton
_manager: Optional[AutomatedTraderManager] = None


def get_auto_trader_manager() -> AutomatedTraderManager:
    global _manager
    if _manager is None:
        _manager = AutomatedTraderManager()
    return _manager
