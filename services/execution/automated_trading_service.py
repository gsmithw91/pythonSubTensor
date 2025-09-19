#!/usr/bin/env python3
"""
Automated Trading Service

Hands-off strategy execution loop that can run momentum/contrarian/balanced
allocations and simple rebalancing/arbitrage-style reallocations across
subnets. Integrates with existing tools for strategy generation, decision
validation, and staking execution. Exposes a minimal service interface
compatible with /api/services start/stop/status/run-now.

Env controls (safe defaults):
- ENABLE_AUTOMATED_TRADER_SERVICE (0)
- AUTO_TRADER_INTERVAL_SECONDS (300)
- AUTO_TRADER_DRY_RUN (1)
- AUTO_TRADER_DEFAULT_STRATEGIES (balanced,momentum)
- AUTO_TRADER_MAX_TAO_PER_CYCLE (0.25)
"""

from __future__ import annotations

import os
import threading
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

from config.logging_config import get_logger

trader_logger = get_logger("automated_trader", extra={"service": "auto_trader"})
from services.core.generic_db_service import get_generic_db_service


class AutomatedTradingService:
    """Periodic auto-trader executing configured strategies with risk checks."""

    name: str = "automated_trading_service"
    version: str = "0.1.0"

    def __init__(
        self,
        interval_seconds: Optional[int] = None,
        strategies: Optional[List[str]] = None,
        dry_run: Optional[bool] = None,
        max_tao_per_cycle: Optional[float] = None,
        # execution controls
        execution_mode: Optional[str] = None,  # 'dry' | 'live' | 'paper'
        wallet_name: Optional[str] = None,
        paper_user_id: Optional[str] = None,
        budget_tao: Optional[float] = None,
        fee_bps: Optional[float] = None,
        slippage_bps: Optional[float] = None,
        live_enabled: Optional[bool] = None,
        auto_duration_hours: Optional[float] = None,
    ) -> None:
        self.interval_seconds = int(os.getenv("AUTO_TRADER_INTERVAL_SECONDS", str(interval_seconds or 300)))
        self.strategies = strategies or self._parse_str_list(os.getenv("AUTO_TRADER_DEFAULT_STRATEGIES", "balanced,momentum"))
        self.dry_run = self._to_bool(os.getenv("AUTO_TRADER_DRY_RUN", "1" if dry_run is None else ("1" if dry_run else "0")))
        self.max_tao_per_cycle = float(os.getenv("AUTO_TRADER_MAX_TAO_PER_CYCLE", str(max_tao_per_cycle or 0.25)))

        # Execution controls
        self.execution_mode = (os.getenv("AUTO_TRADER_EXECUTION_MODE") or execution_mode or ("dry" if self._to_bool(os.getenv("AUTO_TRADER_DRY_RUN", "1")) else "live")).strip().lower()
        self.wallet_name = os.getenv("AUTO_TRADER_WALLET_NAME") or wallet_name or "default"
        self.paper_user_id = os.getenv("AUTO_TRADER_PAPER_USER_ID") or (paper_user_id or "")
        self.budget_tao = float(os.getenv("AUTO_TRADER_BUDGET_TAO", str(budget_tao or 0.0)))
        self.fee_bps = float(os.getenv("AUTO_TRADER_FEE_BPS", str(fee_bps or 0.0)))
        self.slippage_bps = float(os.getenv("AUTO_TRADER_SLIPPAGE_BPS", str(slippage_bps or 0.0)))

        self.live_enabled = self._to_bool(os.getenv("AUTO_TRADER_LIVE_ENABLED", "1" if (live_enabled is True) else ("0" if (live_enabled is False) else "0")))
        self.auto_duration_hours = float(os.getenv("AUTO_TRADER_AUTO_DURATION_HOURS", str(auto_duration_hours or 0.0)))

        self._running = False
        self._lock = threading.Lock()
        self._thread: Optional[threading.Thread] = None

        self.stats: Dict[str, Any] = {
            "start_time": None,
            "last_cycle": None,
            "cycles": 0,
            "last_execution": None,
            "last_error": None,
            "executions_succeeded": 0,
            "executions_failed": 0,
            "budget_spent": 0.0,
        }
        # Identifier for receipts/events
        self.service_id = os.getenv("AUTO_TRADER_SERVICE_ID", "auto_trader_global")
        # Ensure receipts table exists
        try:
            self._ensure_receipts_tables()
        except Exception:
            pass

    # ---------- Lifecycle ----------
    def start(self) -> Dict[str, Any]:
        if self._running:
            return {"success": False, "error": "already_running"}
        if not self._to_bool(os.getenv("ENABLE_AUTOMATED_TRADER_SERVICE", "0")):
            trader_logger.info("AutomatedTradingService start requested but disabled via env. Starting anyway on-demand.")
        self._running = True
        self.stats["start_time"] = datetime.now().isoformat()
        self._thread = threading.Thread(target=self._loop, name="AutomatedTradingLoop", daemon=True)
        self._thread.start()
        trader_logger.info(
            "AutomatedTradingService started | interval=%ss strategies=%s dry_run=%s max_tao_per_cycle=%.6f",
            self.interval_seconds,
            ",".join(self.strategies),
            self.dry_run,
            self.max_tao_per_cycle,
        )
        return {"success": True}

    def stop(self) -> Dict[str, Any]:
        if not self._running:
            return {"success": False, "error": "not_running"}
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5.0)
        trader_logger.info("AutomatedTradingService stopped")
        return {"success": True}

    def is_running(self) -> bool:
        return self._running

    # ---------- Introspection ----------
    def status(self) -> Dict[str, Any]:
        return {
            "running": self._running,
            "interval_seconds": self.interval_seconds,
            "strategies": list(self.strategies or []),
            "dry_run": self.dry_run,
            "max_tao_per_cycle": self.max_tao_per_cycle,
            "execution_mode": self.execution_mode,
            "wallet_name": self.wallet_name,
            "paper_user_id": self.paper_user_id,
            "budget_tao": self.budget_tao,
            "budget_spent": float(self.stats.get("budget_spent") or 0.0),
            "fee_bps": self.fee_bps,
            "slippage_bps": self.slippage_bps,
            "live_enabled": self.live_enabled,
            "auto_duration_hours": self.auto_duration_hours,
            "stats": self.stats.copy(),
        }

    def health_check(self) -> Dict[str, Any]:
        try:
            return {"status": "ok" if self._running else "degraded", "details": self.status()}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_metrics(self) -> Dict[str, Any]:
        s = self.stats
        return {
            "cycles": int(s.get("cycles") or 0),
            "success": int(s.get("executions_succeeded") or 0),
            "failed": int(s.get("executions_failed") or 0),
            "running": self._running,
        }

    # ---------- Config API (used by /api/services/<name>/config) ----------
    def get_config(self) -> Dict[str, Any]:
        return {
            "interval_seconds": self.interval_seconds,
            "strategies": list(self.strategies or []),
            "dry_run": self.dry_run,
            "max_tao_per_cycle": self.max_tao_per_cycle,
            "execution_mode": self.execution_mode,
            "wallet_name": self.wallet_name,
            "paper_user_id": self.paper_user_id,
            "budget_tao": self.budget_tao,
            "budget_spent": float(self.stats.get("budget_spent") or 0.0),
            "fee_bps": self.fee_bps,
            "slippage_bps": self.slippage_bps,
            "live_enabled": self.live_enabled,
            "auto_duration_hours": self.auto_duration_hours,
        }

    def update_config(self, **kwargs) -> Dict[str, Any]:
        try:
            if "interval_seconds" in kwargs:
                self.interval_seconds = int(kwargs["interval_seconds"]) or self.interval_seconds
            if "strategies" in kwargs:
                v = kwargs["strategies"]
                if isinstance(v, str):
                    v = self._parse_str_list(v)
                self.strategies = list(v or [])
            if "dry_run" in kwargs:
                self.dry_run = bool(kwargs["dry_run"]) if isinstance(kwargs["dry_run"], bool) else self._to_bool(str(kwargs["dry_run"]))
            if "max_tao_per_cycle" in kwargs:
                self.max_tao_per_cycle = float(kwargs["max_tao_per_cycle"]) or self.max_tao_per_cycle
            if "execution_mode" in kwargs and kwargs["execution_mode"]:
                self.execution_mode = str(kwargs["execution_mode"]).strip().lower()
            if "wallet_name" in kwargs and kwargs["wallet_name"] is not None:
                self.wallet_name = str(kwargs["wallet_name"]) or self.wallet_name
            if "paper_user_id" in kwargs and kwargs["paper_user_id"] is not None:
                self.paper_user_id = str(kwargs["paper_user_id"]) or self.paper_user_id
            if "budget_tao" in kwargs and kwargs["budget_tao"] is not None:
                self.budget_tao = float(kwargs["budget_tao"]) or self.budget_tao
            if "fee_bps" in kwargs and kwargs["fee_bps"] is not None:
                self.fee_bps = float(kwargs["fee_bps"]) or self.fee_bps
            if "slippage_bps" in kwargs and kwargs["slippage_bps"] is not None:
                self.slippage_bps = float(kwargs["slippage_bps"]) or self.slippage_bps
            if "live_enabled" in kwargs and kwargs["live_enabled"] is not None:
                self.live_enabled = bool(kwargs["live_enabled"]) if isinstance(kwargs["live_enabled"], bool) else self._to_bool(str(kwargs["live_enabled"]))
            if "auto_duration_hours" in kwargs and kwargs["auto_duration_hours"] is not None:
                self.auto_duration_hours = float(kwargs["auto_duration_hours"]) or self.auto_duration_hours
            return {"success": True, "config": self.get_config()}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # ---------- Actions ----------
    def run_now(self) -> Dict[str, Any]:
        """Run a single cycle immediately (outside the loop)."""
        try:
            return self._cycle()
        except Exception as e:
            return {"success": False, "error": str(e)}

    # ---------- Internals ----------
    def _loop(self) -> None:
        # small delay to avoid racing server startup
        time.sleep(1.5)
        while self._running:
            t0 = time.time()
            try:
                self._cycle()
            except Exception as e:
                trader_logger.exception("Automated trader cycle error: %s", e)
            dt = time.time() - t0
            time.sleep(max(1.0, self.interval_seconds - dt))
            # Optional auto-stop after duration
            try:
                if self.auto_duration_hours and self.stats.get("start_time"):
                    start_ts = datetime.fromisoformat(str(self.stats.get("start_time")))
                    if (datetime.now() - start_ts).total_seconds() >= (self.auto_duration_hours * 3600.0):
                        trader_logger.info("Auto-trader duration reached; stopping.")
                        self.stop()
                        break
            except Exception:
                pass

    def _cycle(self) -> Dict[str, Any]:
        if not self._lock.acquire(blocking=False):
            return {"success": False, "error": "cycle_locked"}
        try:
            # 1) Ensure data presence/backfill when possible (best effort)
            self._ensure_minimum_data()

            # 2) Select strategies for this tick
            strategies = list(self.strategies or [])
            results: List[Dict[str, Any]] = []
            for strat in strategies:
                try:
                    res = self._execute_strategy(strat)
                except Exception as e:  # noqa: BLE001
                    res = {"success": False, "strategy": strat, "error": str(e)}
                results.append(res)

            ok = any(r.get("success") for r in results)
            self.stats["last_execution"] = {
                "timestamp": datetime.now().isoformat(),
                "results": results,
            }
            if ok:
                self.stats["executions_succeeded"] = int(self.stats.get("executions_succeeded") or 0) + 1
            else:
                self.stats["executions_failed"] = int(self.stats.get("executions_failed") or 0) + 1

            # Emit receipts + Discord alert summary for continuous notifications
            try:
                self._log_receipts_from_results(self.service_id, results)
            except Exception as _e:
                trader_logger.debug(f"receipt logging skipped: {_e}")

            return {"success": ok, "results": results}
        finally:
            try:
                self.stats["cycles"] = int(self.stats.get("cycles") or 0) + 1
                self.stats["last_cycle"] = datetime.now().isoformat()
                self._lock.release()
            except Exception:
                pass

    # ----- Strategy execution helpers -----
    def _execute_strategy(self, strategy_type: str) -> Dict[str, Any]:
        """Generate, validate, and (optionally) execute a plan for the given strategy type."""
        strategy_type = (strategy_type or "").strip().lower()
        trader_logger.info("Executing strategy: %s (dry_run=%s)", strategy_type, self.dry_run)

        # For rebalance, delegate to the existing agent/service
        if strategy_type in {"rebalance", "rebalance_auto", "auto_rebalance"}:
            try:
                from agents.rebalance_agent import rebalance_now as _rebalance_now
                result = _rebalance_now.invoke({"dry_run": self.dry_run}) if hasattr(_rebalance_now, 'invoke') else _rebalance_now(dry_run=self.dry_run)
                return {"success": bool(result.get("success", True)), "strategy": strategy_type, "result": result}
            except Exception as e:
                return {"success": False, "strategy": strategy_type, "error": str(e)}

        # For arbitrage-style, use subnet price deltas to rotate small amounts
        if strategy_type in {"arbitrage", "arb"}:
            return self._simple_arbitrage_rotate()

        # Default path: generate strategy via tools.tools_strategy
        try:
            from tools.tools_strategy import generate_investment_strategy
            from tools.tools_decision import convert_strategy_to_staking_actions, validate_execution_feasibility
            from tools.tools_stake_enhanced import batch_stake_operations, batch_stake_remove

            # Limit TAO per cycle via investment_amount
            if hasattr(generate_investment_strategy, 'invoke'):
                gen = generate_investment_strategy.invoke({
                    "strategy_type": strategy_type,
                    "risk_tolerance": "moderate",
                    "time_horizon": "short",
                    "investment_amount": self.max_tao_per_cycle,
                    "target_timeframe": "24h",
                    "use_risk_engine": True,
                })
            else:
                gen = generate_investment_strategy(
                    analysis_summary_file=None,
                    strategy_type=strategy_type,
                    risk_tolerance="moderate",
                    time_horizon="short",
                    investment_amount=self.max_tao_per_cycle,
                    target_timeframe="24h",
                    use_risk_engine=True,
                )
            if not gen or not gen.get("success"):
                return {"success": False, "strategy": strategy_type, "error": (gen or {}).get("error", "generation_failed")}
            strategy = gen.get("strategy") or gen

            conv = convert_strategy_to_staking_actions.invoke({"strategy": strategy}) if hasattr(convert_strategy_to_staking_actions, 'invoke') else convert_strategy_to_staking_actions(strategy=strategy)
            if not conv or not conv.get("success"):
                return {"success": False, "strategy": strategy_type, "error": (conv or {}).get("error", "conversion_failed")}
            execution_plan = conv.get("execution_plan") or conv.get("staking_actions") or {}

            # API expects parameter name 'staking_actions'
            val = (
                validate_execution_feasibility.invoke({"staking_actions": execution_plan})
                if hasattr(validate_execution_feasibility, 'invoke')
                else validate_execution_feasibility(staking_actions=execution_plan)
            )
            # Normalize feasibility across possible response shapes
            feasible = False
            try:
                feasible = bool(val.get("feasible")) or bool((val.get("validation") or {}).get("is_feasible"))
                if not feasible:
                    feasible = bool(((val.get("frontend") or {}).get("data") or {}).get("is_feasible"))
            except Exception:
                feasible = False
            success_flag = bool(val.get("success", True))
            if not (success_flag and feasible):
                return {"success": False, "strategy": strategy_type, "error": "validation_failed", "validation": val}

            # Execute
            add_ops = [
                {"netuid": int(a.get("subnet_id") or a.get("netuid")), "amount": float(a.get("amount_tao") or a.get("amount") or 0)}
                for a in execution_plan.get("actions", [])
                if (str(a.get("action_type") or a.get("action") or "").lower() in {"stake_add", "buy", "add"})
                and float(a.get("amount_tao") or a.get("amount") or 0) > 0
            ]
            rem_ops = [
                {"netuid": int(a.get("subnet_id") or a.get("netuid")), "alpha": float(a.get("alpha_amount") or a.get("amount") or 0)}
                for a in execution_plan.get("actions", [])
                if (str(a.get("action_type") or a.get("action") or "").lower() in {"stake_remove", "sell", "remove", "unstake"})
                and float(a.get("alpha_amount") or a.get("amount") or 0) > 0
            ]

            # Risk guardrails: enforce per-cycle and optional budget
            proposed_tao = sum(o.get("amount", 0.0) for o in add_ops)
            if self.budget_tao and not self.dry_run and self.execution_mode in {"live", "paper"}:
                remaining = max(0.0, float(self.budget_tao) - float(self.stats.get("budget_spent") or 0.0))
                if proposed_tao > remaining:
                    # Cap or skip
                    if remaining <= 0:
                        return {"success": False, "strategy": strategy_type, "error": "budget_exhausted", "remaining": remaining}
                    # Scale down the first op to remaining and drop others
                    add_ops = ([{**add_ops[0], "amount": remaining}] if add_ops else [])

            # Apply fee/slippage adjustments (effective amount only for reporting)
            def _apply_costs(amount: float) -> float:
                fb = float(self.fee_bps or 0.0) / 10000.0
                sb = float(self.slippage_bps or 0.0) / 10000.0
                return max(0.0, amount * (1.0 - fb - sb))

            effective_add = sum(_apply_costs(o.get("amount", 0.0)) for o in add_ops)

            result: Dict[str, Any] = {"success": True, "message": "no_ops"}
            # Execution mode dispatch
            mode = (self.execution_mode or ("dry" if self.dry_run else "live")).strip().lower()
            if mode == "dry":
                # no-op, but return the plan
                result = {"success": True, "mode": mode, "planned_add": add_ops, "planned_remove": rem_ops, "executed_add": add_ops, "executed_remove": rem_ops}
            elif mode == "live":
                if not self.live_enabled:
                    return {"success": False, "strategy": strategy_type, "error": "live_disabled"}
                if add_ops:
                    result = batch_stake_operations.invoke({"operations": add_ops, "wallet_name": self.wallet_name}) if hasattr(batch_stake_operations, 'invoke') else batch_stake_operations(operations=add_ops, wallet_name=self.wallet_name)
                if rem_ops:
                    try:
                        out = batch_stake_remove.invoke({"operations": rem_ops, "wallet_name": self.wallet_name}) if hasattr(batch_stake_remove, 'invoke') else batch_stake_remove(operations=rem_ops, wallet_name=self.wallet_name)
                        result = {"success": bool(result.get("success", True)) and bool(out.get("success", True)), "add": result, "remove": out}
                    except Exception:
                        pass
                result["executed_add"] = add_ops
                result["executed_remove"] = rem_ops
                try:
                    self.stats["budget_spent"] = float(self.stats.get("budget_spent") or 0.0) + float(proposed_tao or 0.0)
                except Exception:
                    pass
            elif mode == "paper":
                try:
                    from tools.tools_paper_trading_client import paper_get_or_create_wallet, paper_trade
                    uid = self.paper_user_id or "auto_trader"
                    # Ensure wallet exists
                    if hasattr(paper_get_or_create_wallet, 'invoke'):
                        _ = paper_get_or_create_wallet.invoke({"user_id": uid, "name": f"auto_{uid}"})
                    else:
                        _ = paper_get_or_create_wallet(user_id=uid, name=f"auto_{uid}")
                    # Execute buys
                    paper_results: List[Dict[str, Any]] = []
                    for o in add_ops:
                        payload = {"user_id": uid, "asset_type": "SUBNET", "side": "buy", "asset_id": int(o.get("netuid")), "tao_amount": float(o.get("amount"))}
                        r = paper_trade.invoke(payload) if hasattr(paper_trade, 'invoke') else paper_trade(**payload)
                        paper_results.append(r)
                    # Execute sells (approximate using alpha as tao_amount for simplicity)
                    for o in rem_ops:
                        payload = {"user_id": uid, "asset_type": "SUBNET", "side": "sell", "asset_id": int(o.get("netuid")), "tao_amount": float(o.get("alpha"))}
                        r = paper_trade.invoke(payload) if hasattr(paper_trade, 'invoke') else paper_trade(**payload)
                        paper_results.append(r)
                    result = {"success": True, "mode": mode, "paper_results": paper_results, "executed_add": add_ops, "executed_remove": rem_ops}
                    try:
                        self.stats["budget_spent"] = float(self.stats.get("budget_spent") or 0.0) + float(proposed_tao or 0.0)
                    except Exception:
                        pass
                except Exception as e:  # noqa: BLE001
                    result = {"success": False, "mode": mode, "error": str(e)}
            else:
                result = {"success": False, "error": f"unknown_execution_mode:{mode}"}

            return {
                "success": bool(result.get("success", True)),
                "strategy": strategy_type,
                "dry_run": self.dry_run,
                "execution_mode": mode,
                "result": result,
                "actions": {"add": len(add_ops), "remove": len(rem_ops)},
                "costs": {"effective_add_tao": effective_add, "fees_bps": self.fee_bps, "slippage_bps": self.slippage_bps},
            }
        except Exception as e:  # noqa: BLE001
            return {"success": False, "strategy": strategy_type, "error": str(e)}

    def _simple_arbitrage_rotate(self) -> Dict[str, Any]:
        """Heuristic rotation: move a small amount from worst to best subnet by recent return.

        This is a conservative placeholder for true arbitrage. It uses quick
        returns to identify recent outperformers/underperformers among currently
        staked subnets, then proposes a minimal reallocation.
        """
        try:
            from tools.tools_returns_quick import quick_returns_summary
            from tools.tools_stake_enhanced import get_portfolio_status, batch_stake_operations

            port = get_portfolio_status.invoke({}) if hasattr(get_portfolio_status, 'invoke') else get_portfolio_status()
            stakes = (port.get("data", {}).get("stakes", {}) if isinstance(port, dict) else {})
            staked_netuids = [int(n) for n in stakes.keys()]
            if not staked_netuids:
                return {"success": False, "strategy": "arbitrage", "error": "no_staked_subnets"}

            ret = quick_returns_summary.invoke({
                "netuids": staked_netuids,
                "timeframe": "24h",
                "res_hint": "1h",
                "mode": "all",
                "top_n": len(staked_netuids),
                "use_live_price_latest": True,
            }) if hasattr(quick_returns_summary, 'invoke') else quick_returns_summary(
                netuids=staked_netuids, timeframe="24h", res_hint="1h", mode="all", top_n=len(staked_netuids), use_live_price_latest=True
            )
            rows = (ret.get("summary", {}) or {}).get("rows", []) if isinstance(ret, dict) else []
            if len(rows) < 2:
                return {"success": False, "strategy": "arbitrage", "error": "insufficient_candidates"}

            # pick best and worst by return_pct
            best = max(rows, key=lambda r: float(r.get("return_pct", 0)))
            worst = min(rows, key=lambda r: float(r.get("return_pct", 0)))
            if int(best.get("netuid")) == int(worst.get("netuid")):
                return {"success": True, "strategy": "arbitrage", "result": "no_rotation_needed"}

            amount = float(self.max_tao_per_cycle)
            op = {"netuid": int(best.get("netuid")), "amount": amount}
            if self.dry_run:
                return {"success": True, "strategy": "arbitrage", "dry_run": True, "proposed_op": op, "from": int(worst.get("netuid")), "to": int(best.get("netuid"))}

            res = batch_stake_operations.invoke({"operations": [op], "wallet_name": "default"}) if hasattr(batch_stake_operations, 'invoke') else batch_stake_operations(operations=[op], wallet_name="default")
            return {"success": bool(res.get("success", True)), "strategy": "arbitrage", "op": op, "result": res}
        except Exception as e:  # noqa: BLE001
            return {"success": False, "strategy": "arbitrage", "error": str(e)}

    # ----- Receipts + Alerts helpers -----
    def _ensure_receipts_tables(self) -> None:
        gdb = get_generic_db_service()
        # events table (best-effort, may be used by external tools)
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
        # receipts table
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

    def _log_receipts_from_results(self, service_id: str, results: List[Dict[str, Any]]) -> None:
        """Aggregate operations from results, store receipts, and emit a Discord alert via AlertsRouter."""
        # Aggregate ops across strategies
        executed_add: List[Dict[str, Any]] = []
        executed_remove: List[Dict[str, Any]] = []
        mode = (self.execution_mode or ("dry" if self.dry_run else "live")).strip().lower()
        for r in results or []:
            try:
                body = r or {}
                if not body.get("success"):
                    continue
                add = body.get("executed_add") or body.get("planned_add") or []
                rem = body.get("executed_remove") or body.get("planned_remove") or []
                if isinstance(add, list):
                    executed_add.extend(add)
                if isinstance(rem, list):
                    executed_remove.extend(rem)
            except Exception:
                continue
        # No ops → skip
        if not executed_add and not executed_remove:
            return

        gdb = get_generic_db_service()
        rows = []
        now = datetime.now().isoformat()
        for op in executed_add:
            try:
                nid = int(op.get("netuid") or op.get("subnet_id"))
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
                    "fee_bps": float(self.fee_bps or 0.0),
                    "slippage_bps": float(self.slippage_bps or 0.0),
                    "strategy": ",".join(self.strategies or []),
                })
            except Exception:
                continue
        for op in executed_remove:
            try:
                nid = int(op.get("netuid") or op.get("subnet_id"))
                amt = float(op.get("alpha") or op.get("alpha_amount") or op.get("amount") or 0.0)
                price = self._fetch_latest_price(nid)
                rows.append({
                    "service_id": service_id,
                    "ts": now,
                    "mode": mode,
                    "side": "sell",
                    "netuid": nid,
                    "amount_tao": amt,
                    "price_close": price,
                    "fee_bps": float(self.fee_bps or 0.0),
                    "slippage_bps": float(self.slippage_bps or 0.0),
                    "strategy": ",".join(self.strategies or []),
                })
            except Exception:
                continue
        if rows:
            try:
                gdb.insert_rows("auto_trader_receipts", rows)
            except Exception:
                pass
            # Emit Discord alert via AlertsRouter
            try:
                from server.service_hub import get_alerts_router_service
                ars = get_alerts_router_service()
                if ars is not None:
                    msg = f"AutoTrader {service_id}: {len(rows)} trade(s) executed"
                    payload = {
                        "service_id": service_id,
                        "trades": [{
                            "side": r["side"], "netuid": r["netuid"], "amount": r["amount_tao"], "price": r["price_close"], "mode": r["mode"]
                        } for r in rows],
                        "links": {
                            "csv": f"/api/auto-trader/instances/{service_id}/returns/export?format=csv&mode=realized",
                            "png": f"/api/auto-trader/instances/{service_id}/returns/export?format=png&type=bar",
                        }
                    }
                    ars.emit_alert(source="auto_trader", severity="info", message=msg, payload=payload, channels=["discord"])  # type: ignore
            except Exception as e:
                trader_logger.debug(f"alerts emit failed: {e}")

    def _ensure_minimum_data(self) -> None:
        """Best-effort data warmup/backfill to aid strategies.

        Uses the OHLC minute service/backfill endpoints when available. This is
        intentionally non-fatal and conservative.
        """
        try:
            # Ping OHLC minute service to keep warm; optional backfill via presets
            from tools.tools_services_client import list_ohlc_backfill_presets, trigger_ohlc_minute_run
            if hasattr(trigger_ohlc_minute_run, 'invoke'):
                _ = trigger_ohlc_minute_run.invoke({})
            else:
                _ = trigger_ohlc_minute_run()
            # List presets just to ensure the route is healthy (no-op)
            try:
                _ = list_ohlc_backfill_presets.invoke({}) if hasattr(list_ohlc_backfill_presets, 'invoke') else list_ohlc_backfill_presets()
            except Exception:
                pass
        except Exception:
            # Non-fatal; strategies can still run off current DB/CSV state
            pass

    # ---------- utilities ----------
    @staticmethod
    def _parse_str_list(val: Optional[str]) -> List[str]:
        if not val:
            return []
        return [x.strip() for x in str(val).split(',') if x.strip()]

    @staticmethod
    def _to_bool(val: Optional[str]) -> bool:
        return str(val or "").strip().lower() in ("1", "true", "yes", "on")
