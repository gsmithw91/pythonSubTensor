#!/usr/bin/env python3
"""
Price Alert Service

Periodic notifier that fetches live subnet prices for portfolio netuids and posts concise
updates to Discord. Designed to be lightweight: no CSV writes, minimal state.

Environment variables:
- PRICE_ALERT_INTERVAL_SECONDS: Poll interval (default 900 = 15m)
- PRICE_ALERT_MIN_CHANGE_PCT: Only alert if abs change vs last seen >= this (default 0)
- DISCORD_ALERT_CHANNEL_ID: Optional channel for alerts (overrides default)
- PORTFOLIO_WALLET_NAME: Optional wallet override (else default wallet)

Behavior:
- On each cycle, derive netuids from get_portfolio_status.
- Fetch live subnets, filter by those netuids, compute current price and delta vs last.
- Post a single consolidated message to Discord with per-subnet lines.
- Persist last seen prices to a small JSON file (data/servicesnapshots/price_alert_state.json).
"""

from __future__ import annotations

import json
import os
import threading
import time
from pathlib import Path
from typing import Dict, Any, List, Optional

from config.logging_config import get_logger
price_alert_logger = get_logger("price_alert", extra={"service":"alerts"})
from services.core.generic_db_service import get_generic_db_service
from tools.url_utils import normalize_base, build_url
from config.config import get_default_wallet_name

# Import the new configuration loader
try:
    from config.services_config_loader import (
        get_services_config,
        get_services_config_bool,
        get_services_config_int,
        get_services_config_float
    )
except ImportError:
    # Fallback to environment-only if config loader not available
    def get_services_config(key_path, env_var=None, default=None, value_type=str):
        return os.getenv(env_var, default) if env_var else default
    def get_services_config_bool(key_path, env_var=None, default=False):
        val = os.getenv(env_var, str(default))
        return val.lower() in ("1", "true", "yes", "on")
    def get_services_config_int(key_path, env_var=None, default=0):
        return int(os.getenv(env_var, str(default)))
    def get_services_config_float(key_path, env_var=None, default=0.0):
        return float(os.getenv(env_var, str(default)))
from tools.tools_database import (
    init_trading_schema as _db_init,
    list_profit_targets as _db_list_targets,
    get_alert_settings as _db_get_settings,
)
from tools.tools_ohlc_db import ohlc_query
from datetime import datetime as _dt
import sqlite3

logger = get_logger("price_alert", extra={"service":"alerts"})


class PriceAlertService:
    # Standardized metadata
    name: str = "price_alert"
    version: str = "0.1.0"
    def __init__(self,
                 interval_seconds: int = 900,
                 min_change_pct: float = 0.0,
                 alert_channel_id: Optional[int] = None,
                 state_path: str = "data/servicesnapshots/price_alert_state.json",
                 orchestrator=None,
                 discord_service=None,
                 ) -> None:
        self.interval_seconds = max(60, int(interval_seconds))
        self.min_change_pct = float(min_change_pct)
        self.alert_channel_id = alert_channel_id
        self.state_path = state_path
        self._running = False
        self._thread: Optional[threading.Thread] = None
        # State layout:
        #  - last: {netuid: last_seen_price}
        #  - entry: {netuid: tracked_entry_price}
        #  - peak: {netuid: highest_price_since_entry}
        #  - took_profit: {netuid: bool}
        self._state: Dict[str, Any] = {"last": {}, "entry": {}, "peak": {}, "took_profit": {}}
        self._orchestrator = orchestrator
        self._discord = discord_service
        # Tier manager (optional)
        try:
            from services.alerts.alert_tier_manager import AlertTierManager
            self._tiers = AlertTierManager()
        except Exception:
            self._tiers = None

        try:
            Path(self.state_path).parent.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        self._load_state()

    # -------------- Lifecycle --------------
    def start(self) -> bool:
        if self._running:
            return False
        try:
            # Ensure trading schema exists for targets/ledger
            _ = _db_init.invoke({}) if hasattr(_db_init, 'invoke') else _db_init()
        except Exception:
            pass
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        logger.info(f"PriceAlertService started with interval={self.interval_seconds}s")
        return True

    def stop(self) -> bool:
        if not self._running:
            return False
        self._running = False
        return True

    def status(self) -> Dict[str, Any]:
        return {
            "running": self._running,
            "interval_seconds": self.interval_seconds,
            "min_change_pct": self.min_change_pct,
            "alert_channel_id": self.alert_channel_id,
            "last_seen_count": len(self._state.get("last", {})),
            "state_path": self.state_path,
        }

    # BaseService-compatible health and metrics helpers
    def health_check(self) -> Dict[str, Any]:
        try:
            status = "ok" if self._running else "degraded"
            details = {
                "interval_seconds": self.interval_seconds,
                "min_change_pct": self.min_change_pct,
                "last_seen_count": len(self._state.get("last", {})),
            }
            return {"status": status, "details": details}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_metrics(self) -> Dict[str, Any]:
        try:
            # Track basic counters we can derive from state; extend over time
            return {
                "tracked_assets": int(len(self._state.get("last", {}))),
            }
        except Exception:
            return {}
    def get_config(self) -> Dict[str, Any]:
        return {
            "enabled": bool(self._running),
            "interval_seconds": self.interval_seconds,
            "min_change_pct": self.min_change_pct,
            "alert_channel_id": self.alert_channel_id,
        }
    def update_config(self, cfg: Dict[str, Any]) -> Dict[str, Any]:
        try:
            # Handle enable/disable at runtime
            if "enabled" in cfg:
                want = bool(cfg.get("enabled"))
                if want and not self._running:
                    self.start()
                elif not want and self._running:
                    self.stop()
            if "interval_seconds" in cfg:
                self.interval_seconds = max(60, int(cfg["interval_seconds"]))
            if "min_change_pct" in cfg:
                self.min_change_pct = float(cfg["min_change_pct"])
            if "alert_channel_id" in cfg:
                v = cfg["alert_channel_id"]
                self.alert_channel_id = int(v) if v not in (None, "", 0) else None
            # Persist into state file under 'config'
            self._state.setdefault("config", {}).update(self.get_config())
            self._save_state()
            return {"success": True, "config": self.get_config()}
        except Exception as e:
            return {"success": False, "error": str(e)}

    # -------------- Core loop --------------
    def _run_loop(self):
        while self._running:
            t0 = time.time()
            try:
                self._cycle()
            except Exception as e:
                logger.exception("PriceAlertService cycle failed: %s", e)
            # Sleep the remainder of interval
            dt = time.time() - t0
            time.sleep(max(1.0, self.interval_seconds - dt))

    def run_cycle_now(self) -> Dict[str, Any]:
        try:
            return self._cycle()
        except Exception as e:
            return {"success": False, "error": str(e)}

    # -------------- Helpers --------------
    def _load_state(self):
        try:
            p = Path(self.state_path)
            if p.exists() and p.stat().st_size > 0:
                with open(p, 'r') as f:
                    self._state = json.load(f)
        except Exception:
            self._state = {"last": {}}

    def _save_state(self):
        try:
            with open(self.state_path, 'w') as f:
                json.dump(self._state, f, indent=2)
        except Exception:
            pass

    def _get_portfolio_netuids(self) -> List[int]:
        try:
            from tools.tools_stake_enhanced import get_portfolio_status
            # Invoke directly to avoid LLM overhead
            res = get_portfolio_status.invoke({}) if hasattr(get_portfolio_status, 'invoke') else get_portfolio_status()
            positions = res.get("data", {}).get("portfolio", {}).get("positions", []) if isinstance(res, dict) else []
            netuids = sorted({int(p.get("netuid")) for p in positions if p.get("netuid") is not None})
            return netuids
        except Exception as e:
            logger.warning(f"Failed to derive portfolio netuids: {e}")
            return []

    def _load_profit_targets(self) -> Dict[int, Dict[str, float]]:
        """Load per-netuid targets for the active wallet.

        Returns a map: netuid -> {take_profit_pct, reentry_pullback_pct}
        """
        try:
            wallet = get_default_wallet_name()
            # Find active snapshot from settings or env
            active_snapshot = None
            try:
                sret = _db_get_settings.invoke({"keys": ["profit_targets_snapshot_id"]}) if hasattr(_db_get_settings, 'invoke') else _db_get_settings(keys=["profit_targets_snapshot_id"])
                active_snapshot = (sret.get("settings") or {}).get("profit_targets_snapshot_id")
            except Exception:
                active_snapshot = None
            if not active_snapshot:
                active_snapshot = os.getenv("PROFIT_TARGETS_SNAPSHOT_ID") or None
            list_args = {"wallet_name": wallet}
            if active_snapshot is not None:
                list_args["snapshot_id"] = active_snapshot
            ret = _db_list_targets.invoke(list_args) if hasattr(_db_list_targets, 'invoke') else _db_list_targets(**list_args)
            targets = {}
            for item in (ret.get("targets") or []):
                try:
                    if not bool(item.get("alert_enabled", True)):
                        continue
                    n = int(item.get("netuid"))
                    targets[n] = {
                        "take_profit_pct": float(item.get("take_profit_pct", 0.0)),
                        "reentry_pullback_pct": float(item.get("reentry_pullback_pct", 0.0)),
                    }
                except Exception:
                    continue
            return targets
        except Exception:
            return {}

    def _get_portfolio_positions_map(self) -> Dict[int, Dict[str, float]]:
        """Return a map of netuid -> {tao_value, alpha_amount} for current portfolio positions."""
        try:
            from tools.tools_stake_enhanced import get_portfolio_status
            res = get_portfolio_status.invoke({}) if hasattr(get_portfolio_status, 'invoke') else get_portfolio_status()
            positions = res.get("data", {}).get("portfolio", {}).get("positions", []) if isinstance(res, dict) else []
            m: Dict[int, Dict[str, float]] = {}
            for p in positions or []:
                try:
                    n = int(p.get("netuid"))
                except Exception:
                    continue
                tao_val = float(p.get("tao_value", 0.0) or 0.0)
                alpha_amt = float(p.get("alpha_amount", 0.0) or 0.0)
                acc = m.setdefault(n, {"tao_value": 0.0, "alpha_amount": 0.0})
                acc["tao_value"] += tao_val
                acc["alpha_amount"] += alpha_amt
            return m
        except Exception:
            return {}

    def _fetch_live_prices(self) -> Dict[int, float]:
        try:
            # Prefer wrapper for normalized rows
            from tools.tools_subnet import fetch_subnets_live
            rows = fetch_subnets_live.invoke({}) if hasattr(fetch_subnets_live, 'invoke') else fetch_subnets_live()
            prices: Dict[int, float] = {}
            for r in rows:
                n = r.get("netuid")
                p = r.get("price_tao_per_alpha")
                if n is not None and p is not None:
                    prices[int(n)] = float(p)
            return prices
        except Exception as e:
            logger.error(f"Failed to fetch live subnets: {e}")
            return {}

    # ---- DB coverage + returns helpers ----
    def _interval_from_hint(self, hint: str) -> str:
        m = (hint or "").lower()
        if "15m" in m:
            return "15m"
        if "5m" in m:
            return "5m"
        if "1h" in m or "60m" in m:
            return "1h"
        if "1d" in m or "24h" in m:
            return "1d"
        return "15m"

    def _seconds_from_timeframe(self, tf: str) -> int:
        s = (tf or "1h").strip().lower()
        try:
            if s.endswith("m"):
                return int(float(s[:-1]) * 60)
            if s.endswith("h"):
                return int(float(s[:-1]) * 3600)
            if s.endswith("d"):
                return int(float(s[:-1]) * 86400)
            return int(float(s) * 3600)
        except Exception:
            return 3600

    def _ensure_recent_ohlc(self, netuids: List[int], interval: str, lookback_seconds: int) -> None:
        try:
            if not netuids:
                return
            start_unix = int(_dt.utcnow().timestamp()) - int(lookback_seconds)
            db_path = os.getenv("OHLC_DB_PATH") or get_services_config("database.ohlc_db_path", "OHLC_DB_PATH", "data/market_data.db")
            missing: List[int] = []
            res = ohlc_query.invoke({
                "db_path": db_path,
                "interval": interval,
                "netuids": netuids,
                "start_unix": start_unix,
                "end_unix": None,
                "limit": 100000,
            }) if hasattr(ohlc_query, 'invoke') else ohlc_query(db_path, interval, netuids, start_unix, None, 100000)
            rows = res.get("rows") or []
            by_net: Dict[int, int] = {}
            for r in rows:
                try:
                    n = int(r.get("netuid"))
                except Exception:
                    continue
                by_net[n] = by_net.get(n, 0) + 1
            for n in netuids:
                if by_net.get(int(n), 0) < 2:
                    missing.append(int(n))
            if missing:
                try:
                    from tools.tools_subnet import upsert_multi_subnet_ohlc_last_hours_to_db
                    hours = max(1, int(lookback_seconds / 3600))
                    payload = {"netuids": missing, "hours_from_end": hours, "res": interval, "db_path": db_path}
                    _ = upsert_multi_subnet_ohlc_last_hours_to_db.invoke(payload) if hasattr(upsert_multi_subnet_ohlc_last_hours_to_db, 'invoke') else upsert_multi_subnet_ohlc_last_hours_to_db(**payload)
                except Exception as e:
                    logger.warning(f"ensure_recent_ohlc upsert failed: {e}")
        except Exception as e:
            logger.warning(f"ensure_recent_ohlc failed: {e}")

    def _compute_returns_from_db(self, netuids: List[int], timeframe: str, res_hint: str) -> Dict[int, float]:
        out: Dict[int, float] = {}
        try:
            if not netuids:
                return out
            window = self._seconds_from_timeframe(timeframe)
            interval = self._interval_from_hint(res_hint)
            db_path = os.getenv("OHLC_DB_PATH") or get_services_config("database.ohlc_db_path", "OHLC_DB_PATH", "data/market_data.db")
            start_unix = int(_dt.utcnow().timestamp()) - int(window)
            res = ohlc_query.invoke({
                "db_path": db_path,
                "interval": interval,
                "netuids": netuids,
                "start_unix": start_unix,
                "end_unix": None,
                "limit": 100000,
            }) if hasattr(ohlc_query, 'invoke') else ohlc_query(db_path, interval, netuids, start_unix, None, 100000)
            rows = res.get("rows") or []
            by_net: Dict[int, List[Dict[str, Any]]] = {}
            for r in rows:
                try:
                    n = int(r.get("netuid"))
                except Exception:
                    continue
                by_net.setdefault(n, []).append(r)
            for n, arr in by_net.items():
                try:
                    arr.sort(key=lambda x: int(x.get("timestamp_unix", 0)))
                    if len(arr) < 2:
                        continue
                    first_open = float(arr[0].get("open", 0.0) or 0.0)
                    last_close = float(arr[-1].get("close", 0.0) or 0.0)
                    if first_open <= 0:
                        continue
                    out[int(n)] = (last_close / first_open - 1.0) * 100.0
                except Exception:
                    continue
            return out
        except Exception as e:
            logger.warning(f"compute_returns_from_db failed: {e}")
            return out

    def _cycle(self) -> Dict[str, Any]:
        netuids = self._get_portfolio_netuids()
        logger.info(f"PriceAlertService cycle: portfolio netuids={netuids}")
        if not netuids:
            logger.info("No portfolio netuids found; skipping alert")
            return {"success": True, "message": "no_netuids"}

        prices = self._fetch_live_prices()
        # Ensure DB has coverage for alert timeframe
        timeframe = os.getenv("PRICE_ALERT_TIMEFRAME", os.getenv("PRICE_ALERT_ANALYSIS_TIMEFRAME", "1h"))
        res_hint = os.getenv("PRICE_ALERT_RET_RES", "15m")
        lookback_seconds = self._seconds_from_timeframe(timeframe)
        interval = self._interval_from_hint(res_hint)
        self._ensure_recent_ohlc(netuids, interval=interval, lookback_seconds=lookback_seconds)
        returns_map = self._compute_returns_from_db(netuids, timeframe=timeframe, res_hint=res_hint)

        lines = []
        changes = []
        buy_candidates = []  # >= +threshold
        sell_watch = []      # <= -threshold
        last: Dict[str, Any] = self._state.get("last", {})
        now_seen: Dict[str, Any] = dict(last)
        # Helper to parse float threshold envs safely (tolerate comments)
        def _pf(name: str, default_val: float) -> float:
            val = os.getenv(name)
            if val is None:
                return default_val
            try:
                token = str(val).strip().split()[0]
                return float(token)
            except Exception:
                return default_val

        # Get portfolio positions first
        positions_map = self._get_portfolio_positions_map()
        
        # Per-wallet overrides via DB
        target_overrides = self._load_profit_targets()
        default_tp = _pf("PROFIT_TAKE_PCT", 10.0)
        default_re = _pf("REENTRY_PULLBACK_PCT", 5.0)
        # Compute true cost basis from ledger to override entry prices where possible
        cost_basis: Dict[int, float] = self._compute_cost_basis_map(get_default_wallet_name(), positions_map)

        for n in netuids:
            cur = prices.get(n)
            if cur is None:
                # Still allow DB-based alert even if live price missing
                pass
            # Returns from DB over timeframe
            pct = returns_map.get(n)
            # Filter by min_change_pct if configured
            if pct is None or abs(pct) >= self.min_change_pct:
                if cur is not None:
                    lines.append(f"{n:>3}: {cur:.6f} TAO/α{f' ({pct:+.2f}%)' if pct is not None else ''}")
                else:
                    lines.append(f"{n:>3}: {pct:+.2f}% ({timeframe})")
                changes.append({"netuid": n, "price": cur, "change_pct": pct})
            # Collect signal buckets for UI emphasis (±3% default via tier manager thresholds)
            try:
                if pct is not None:
                    buy_thr = _pf("PRICE_ALERT_BUY_SIGNAL_PCT", _pf("ALERT_ENTRY_5M_RET_PCT", 3.0))
                    sell_thr = _pf("PRICE_ALERT_SELL_SIGNAL_PCT", _pf("ALERT_ENTRY_5M_RET_PCT", 3.0))
                    if pct >= buy_thr:
                        buy_candidates.append({"netuid": n, "change_pct": pct})
                    elif pct <= -sell_thr:
                        sell_watch.append({"netuid": n, "change_pct": pct})
            except Exception:
                pass

            # Initialize entry/peak tracking if missing
            try:
                s_entry = self._state.setdefault("entry", {})
                s_peak = self._state.setdefault("peak", {})
                s_tp = self._state.setdefault("took_profit", {})
                key = str(n)
                if key not in s_entry:
                    # Prefer cost basis if available
                    cb = cost_basis.get(n)
                    s_entry[key] = float(cb) if isinstance(cb, (int, float)) and cb > 0 else float(cur)
                # Update peak since entry
                if key not in s_peak or float(cur) > float(s_peak.get(key, 0.0)):
                    s_peak[key] = float(cur)
                # Check take-profit
                entry_price = float(s_entry.get(key, cur))
                peak_price = float(s_peak.get(key, cur))
                # Resolve targets (DB override per netuid, else defaults)
                t_cfg = target_overrides.get(n, {})
                tp_pct = float(t_cfg.get("take_profit_pct", default_tp))
                re_pct = float(t_cfg.get("reentry_pullback_pct", default_re))
                tp_hit = (float(cur) >= entry_price * (1.0 + tp_pct / 100.0)) and not bool(s_tp.get(key, False))
                if tp_hit:
                    # Build actionable alert
                    pos = positions_map.get(n, {"tao_value": 0.0, "alpha_amount": 0.0})
                    payload = {
                        "title": "Take Profit Target Hit",
                        "description": f"Subnet {n} reached +{tp_pct:.1f}% vs entry. Consider trimming to lock gains.",
                        "netuid": n,
                        "price": float(cur),
                        "change_pct": ((cur / entry_price - 1.0) * 100.0),
                        "position": {"tao_value": pos.get("tao_value", 0.0), "alpha_amount": pos.get("alpha_amount", 0.0)},
                        "suggested_action": f"/unstake_quote netuid:{n} alpha_amount:{max(0.0, pos.get('alpha_amount', 0.0)*0.25):.6f}",
                        "buttons": [],
                        "tier": "tp",
                    }
                    try:
                        from tools.url_utils import normalize_base, build_url
                        backend_url = get_services_config("urls.backend_base_url", "BACKEND_BASE_URL", "http://127.0.0.1:5001")
                        frontend_url = get_services_config("urls.frontend_base_url", "FRONTEND_BASE_URL", backend_url.replace(":5001", ":3000"))
                        base = normalize_base(backend_url, "http://127.0.0.1:5001")
                        base_ui = normalize_base(frontend_url, base.replace(":5001", ":3000"))
                        payload["buttons"] = [
                            {"label": "Returns", "url": build_url(base, "/returns", {"scope": "all", "mode": "all", "netuids": n, "timeframe": "1h", "res_hint": "1m"})},
                            {"label": "Unstake UI", "url": f"{base_ui}?netuid={n}&prefill=unstake&alpha=0.25"},
                        ]
                    except Exception:
                        pass
                    try:
                        if self._discord is not None:
                            self._discord.notify_trade_alert(payload, channel_id=self.alert_channel_id)
                    except Exception:
                        pass
                    # Mark as taken; start watching for re-entry
                    s_tp[key] = True
                    s_peak[key] = float(cur)
                # Check re-entry only after profit taken
                took = bool(self._state.get("took_profit", {}).get(str(n), False))
                if took and float(cur) <= peak_price * (1.0 - re_pct / 100.0):
                    payload = {
                        "title": "Re-Entry Opportunity",
                        "description": f"Subnet {n} pulled back {re_pct:.1f}% from peak. Consider re‑entry.",
                        "netuid": n,
                        "price": float(cur),
                        "change_pct": ((cur / peak_price - 1.0) * 100.0),
                        "position": positions_map.get(n, {"tao_value": 0.0, "alpha_amount": 0.0}),
                        "suggested_action": f"/stake_quote netuid:{n} tao_amount:0.5",
                        "buttons": [],
                        "tier": "reentry",
                    }
                    try:
                        from tools.url_utils import normalize_base, build_url
                        backend_url = get_services_config("urls.backend_base_url", "BACKEND_BASE_URL", "http://127.0.0.1:5001")
                        frontend_url = get_services_config("urls.frontend_base_url", "FRONTEND_BASE_URL", backend_url.replace(":5001", ":3000"))
                        base = normalize_base(backend_url, "http://127.0.0.1:5001")
                        base_ui = normalize_base(frontend_url, base.replace(":5001", ":3000"))
                        payload["buttons"] = [
                            {"label": "Returns", "url": build_url(base, "/returns", {"scope": "all", "mode": "all", "netuids": n, "timeframe": "1h", "res_hint": "1m"})},
                            {"label": "Stake UI", "url": f"{base_ui}?netuid={n}&prefill=stake&tao=0.5"},
                        ]
                    except Exception:
                        pass
                    try:
                        if self._discord is not None:
                            self._discord.notify_trade_alert(payload, channel_id=self.alert_channel_id)
                    except Exception:
                        pass
                    # Reset entry to current to avoid spamming, and clear took_profit
                    self._state["entry"][str(n)] = float(cur)
                    self._state["peak"][str(n)] = float(cur)
                    self._state["took_profit"][str(n)] = False
            except Exception:
                pass
            # Update last seen
            if cur is not None:
                now_seen[str(n)] = float(cur)

        self._state["last"] = now_seen
        self._save_state()

    def _compute_cost_basis_map(self, wallet_name: str, positions_map: Dict[int, Dict[str, float]]) -> Dict[int, float]:
        """Compute average entry price (TAO/α) per netuid using trade_ledger events.

        Approach: accumulate cost_tao and alpha_position using stake_add events (requires price). On stake_remove,
        reduce alpha_position and cost_tao proportionally. Returns avg price = cost_tao / alpha_position.
        """
        try:
            # Allow tests to override via env
            db_path = os.getenv("GENERIC_DB_PATH") or get_services_config("database.generic_db_path", "GENERIC_DB_PATH", "data/system.db")
            out: Dict[int, float] = {}
            with sqlite3.connect(db_path) as conn:
                for n in positions_map.keys():
                    alpha_pos = 0.0
                    cost_tao = 0.0
                    rows = conn.execute(
                        """
                        SELECT timestamp, action, tao_amount, alpha_amount, price_tao_per_alpha
                        FROM trade_ledger
                        WHERE wallet_name = ? AND netuid = ?
                        ORDER BY timestamp ASC
                        """,
                        (wallet_name, int(n)),
                    ).fetchall()
                    for (_ts, action, tao_amt, alpha_amt, price) in rows:
                        act = (action or "").lower()
                        if act == "stake_add":
                            try:
                                tao = float(tao_amt or 0.0)
                                px = float(price or 0.0)
                                if tao > 0 and px > 0:
                                    add_alpha = tao / px
                                    # new cost_tao and alpha
                                    cost_tao += tao
                                    alpha_pos += add_alpha
                            except Exception:
                                continue
                        elif act == "stake_remove":
                            try:
                                a = float(alpha_amt or 0.0)
                                if a > 0 and alpha_pos > 1e-12:
                                    ratio = min(1.0, a / alpha_pos)
                                    cost_tao *= (1.0 - ratio)
                                    alpha_pos -= a
                            except Exception:
                                continue
                    if alpha_pos > 1e-12 and cost_tao > 0:
                        out[int(n)] = cost_tao / alpha_pos
            return out
        except Exception:
            return {}

        if not lines:
            logger.info("No significant changes; nothing to alert")
            return {"success": True, "message": "no_changes"}

        msg = f"📈 Portfolio Return Update ({timeframe})\n" + "\n".join(lines)

        # Optional enrichment via analysis tool for the subset changed
        try:
            if os.getenv("PRICE_ALERT_ENRICH_WITH_ANALYSIS", "0") in ("1","true","True"):
                netuids_changed = [c["netuid"] for c in changes if c.get("netuid") is not None]
                if netuids_changed:
                    from tools.tools_returns_quick import quick_returns_summary
                    payload = {
                        "netuids": netuids_changed,
                        "timeframe": os.getenv("PRICE_ALERT_ANALYSIS_TIMEFRAME", "1h"),
                        "res_hint": os.getenv("PRICE_ALERT_ANALYSIS_RES", "1m"),
                        "mode": "all",
                        "top_n": min(len(netuids_changed), 5),
                    }
                    qr = quick_returns_summary.invoke(payload) if hasattr(quick_returns_summary,'invoke') else quick_returns_summary(**payload)
                    if qr.get("success") and qr.get("message"):
                        msg += "\n\n" + qr.get("message")
        except Exception:
            pass
        # Update tier manager (promotions/demotions)
        try:
            if self._tiers is not None:
                self._tiers.update_with_changes(changes)
                # Demote idle based on configured windows; use our interval as window length
                self._tiers.run_demotions(window_seconds=self.interval_seconds)
        except Exception:
            pass

        # Trigger high-frequency collection for severe movers (>~10%) with cooldown
        try:
            severe_threshold = float(os.getenv("PRICE_ALERT_SEVERE_PCT", os.getenv("ALERT_ENTRY_1M_RET_PCT", 10.0)))
            cooldown_s = int(os.getenv("PRICE_ALERT_SEVERE_BACKFILL_COOLDOWN_S", 1800))  # 30m default
            last_bf = self._state.setdefault("last_backfill", {})
            to_backfill = []
            now_ts = int(time.time())
            for c in changes:
                pct = c.get("change_pct")
                n = c.get("netuid")
                if n is None or pct is None:
                    continue
                if abs(float(pct)) >= severe_threshold:
                    last_ts = last_bf.get(str(int(n)))
                    if not isinstance(last_ts, int) or (now_ts - last_ts) >= cooldown_s:
                        to_backfill.append(int(n))
                        last_bf[str(int(n))] = now_ts
            if to_backfill and os.getenv("PRICE_ALERT_TRIGGER_MINUTE_BACKFILL", "1") in ("1","true","True"):
                threading.Thread(target=self._trigger_minute_backfill, args=(to_backfill,), daemon=True).start()
                self._save_state()
        except Exception:
            pass

        # DB logging (optional via env ALERTS_DB_ENABLE)
        try:
            if os.getenv("ALERTS_DB_ENABLE", "1") in ("1","true","True"):
                self._log_to_db(changes, buy_candidates, sell_watch, msg)
        except Exception:
            pass

        self._send_discord(msg, buy_candidates=buy_candidates, sell_watch=sell_watch)

        # Optional: send targeted trade alerts for top movers (limit to budget)
        try:
            if self._discord is not None and os.getenv("PRICE_ALERT_TRADE_ALERTS", "1") in ("1","true","True"):
                top_n = int(os.getenv("ALERT_TOP_ALERTS_PER_CYCLE", "3") or 3)
                # sort by abs change descending
                movers = sorted([c for c in changes if c.get("change_pct") is not None], key=lambda x: abs(x.get("change_pct") or 0), reverse=True)[:top_n]
                default_amt = os.getenv("ALERT_ACTION_DEFAULT_BUDGET_TAO", "0.5")
                for c in movers:
                    n = c.get("netuid")
                    if self._tiers and not self._tiers.can_alert(n):
                        continue
                    payload = {
                        "title": "Momentum Alert" if (c.get("change_pct") or 0) > 0 else "Drop Alert",
                        "description": "Potential opportunity detected.",
                        "netuid": n,
                        "price": c.get("price"),
                        "change_pct": c.get("change_pct"),
                        "tier": "15m",
                        "suggested_amount": default_amt,
                    }
                    try:
                        self._discord.notify_trade_alert(payload, channel_id=self.alert_channel_id)
                        if self._tiers:
                            self._tiers.record_alert(n)
                    except Exception:
                        pass
        except Exception:
            pass
        logger.info("Sent price alert for %d netuids", len(lines))
        return {"success": True, "notified": len(lines), "changes": changes}

    def _send_discord(self, content: str, buy_candidates=None, sell_watch=None):
        try:
            if self._discord is None:
                return
            # Prefer routing through alert_agent if configured
            use_agent = os.getenv("PRICE_ALERT_USE_ALERT_AGENT", "0") in ("1","true","True") and self._orchestrator is not None
            tf = os.getenv("PRICE_ALERT_ANALYSIS_TIMEFRAME", "1h")
            res = os.getenv("PRICE_ALERT_ANALYSIS_RES", "1m")
            base = normalize_base(os.getenv("BACKEND_BASE_URL"), "http://127.0.0.1:5001")
            if use_agent:
                try:
                    netuids = self._get_portfolio_netuids()
                    if netuids:
                        # 1) Returns summary via alert_agent fast path
                        payload = {"netuids": netuids, "timeframe": tf, "res_hint": res, "mode": "all", "top_n": 5}
                        exec_fn = self._orchestrator.get("execute_agent_command") if isinstance(self._orchestrator, dict) else None
                        if exec_fn:
                            if hasattr(exec_fn, 'invoke'):
                                ret = exec_fn.invoke({"agent_name": "alert_agent", "command": "quick_returns_summary", "parameters": payload})
                            else:
                                ret = exec_fn(agent_name="alert_agent", command="quick_returns_summary", parameters=payload)
                            raw = (ret.get("data", {}) or {}).get("raw_result", {}) if isinstance(ret, dict) else {}
                            res_obj = raw.get("result", raw)
                            sections = (res_obj.get("summary", {}) or {}).get("sections", {}) if isinstance(res_obj, dict) else {}
                            # Filter non-list metadata keys to satisfy tool schema
                            clean_sections = {k: v for k, v in sections.items() if isinstance(v, list)}
                            # 2) Build embed via alert_agent formatter
                            fmt_params = {"title": f"Portfolio Return Update ({tf})", "sections": clean_sections, "timeframe": tf}
                            if hasattr(exec_fn, 'invoke'):
                                fmt = exec_fn.invoke({"agent_name": "alert_agent", "command": "alert_format_embed", "parameters": fmt_params})
                            else:
                                fmt = exec_fn(agent_name="alert_agent", command="alert_format_embed", parameters=fmt_params)
                            raw2 = (fmt.get("data", {}) or {}).get("raw_result", {}) if isinstance(fmt, dict) else {}
                            embed = raw2.get("result", raw2)
                            if isinstance(embed, dict):
                                # Add description and button link
                                embed["description"] = content
                                # Emphasize signals
                                try:
                                    sig_fields = []
                                    if buy_candidates:
                                        top_buys = sorted(buy_candidates, key=lambda x: x.get("change_pct", 0), reverse=True)[:5]
                                        sig_fields.append({"name": "🟢 Buy Signals (≥ thr)", "value": "\n".join([f"{r['netuid']} {r['change_pct']:+.2f}%" for r in top_buys]) or "(none)", "inline": True})
                                    if sell_watch:
                                        top_sells = sorted(sell_watch, key=lambda x: abs(x.get("change_pct", 0)), reverse=True)[:5]
                                        sig_fields.append({"name": "🔴 Sell Watch (≤ -thr)", "value": "\n".join([f"{r['netuid']} {r['change_pct']:+.2f}%" for r in top_sells]) or "(none)", "inline": True})
                                    embed.setdefault("fields", []).extend(sig_fields)
                                    # Legend
                                    embed.setdefault("fields", []).append({"name": "Legend", "value": "🟢 Buy ≥ thr | 🔴 Sell ≤ -thr", "inline": False})
                                except Exception:
                                    pass
                                # Color shifting
                                try:
                                    if sell_watch:
                                        embed["color"] = 0xef4444  # red
                                    elif buy_candidates:
                                        embed["color"] = 0x16a34a  # green
                                except Exception:
                                    pass
                                ret_url = build_url(base, "/returns", {"scope": "staked", "timeframe": tf, "res_hint": res, "mode": "all", "top_n": 10})
                                embed.setdefault("buttons", []).append({"label": "Open Returns", "url": ret_url})
                                try:
                                    base_ui = normalize_base(os.getenv("FRONTEND_BASE_URL") or base.replace(":5001", ":3000"))
                                    embed.setdefault("buttons", []).append({"label": "Stake UI", "url": base_ui})
                                except Exception:
                                    pass
                                self._discord.notify_embed(embed, channel_id=self.alert_channel_id)
                                return
                except Exception:
                    pass
            # Fallback: local build (no agent) or plain text
            try:
                netuids = self._get_portfolio_netuids()
                fields = []
                buttons = []
                if netuids:
                    from tools.tools_returns_quick import quick_returns_summary
                    payload = {"netuids": netuids, "timeframe": tf, "res_hint": res, "mode": "all", "top_n": 5}
                    qr = quick_returns_summary.invoke(payload) if hasattr(quick_returns_summary,'invoke') else quick_returns_summary(**payload)
                    sections = (qr.get("summary",{}) or {}).get("sections", {}) if isinstance(qr, dict) else {}
                    def fmt_list(rows, metric_key):
                        out = []
                        for r in rows or []:
                            if metric_key == "return_pct":
                                out.append(f"{r.get('netuid')} — {r.get('return_pct',0):+.2f}%")
                            else:
                                out.append(f"{r.get('netuid')} — {r.get(metric_key,0):.2f}%")
                        return "\n".join(out) or "(none)"
                    if sections.get("top_gainers"):
                        fields.append({"name": f"Top Gainers ({tf})", "value": fmt_list(sections.get("top_gainers"), "return_pct"), "inline": True})
                    if sections.get("top_decliners"):
                        fields.append({"name": f"Top Decliners ({tf})", "value": fmt_list(sections.get("top_decliners"), "return_pct"), "inline": True})
                    if sections.get("most_volatile"):
                        fields.append({"name": f"Most Volatile ({tf})", "value": fmt_list(sections.get("most_volatile"), "stdev_pct"), "inline": True})
                    buttons.append({"label": "Open Returns", "url": build_url(base, "/returns", {"scope": "staked", "timeframe": tf, "res_hint": res, "mode": "all", "top_n": 10})})
                    try:
                        base_ui = normalize_base(os.getenv("FRONTEND_BASE_URL") or base.replace(":5001", ":3000"))
                        buttons.append({"label": "Stake UI", "url": base_ui})
                    except Exception:
                        pass
                # Append clear buy/sell signal sections
                try:
                    if buy_candidates:
                        top_buys = sorted(buy_candidates, key=lambda x: x.get("change_pct", 0), reverse=True)[:5]
                        fields.append({"name": "🟢 Buy Signals (≥ thr)", "value": "\n".join([f"{r['netuid']} {r['change_pct']:+.2f}%" for r in top_buys]) or "(none)", "inline": True})
                    if sell_watch:
                        top_sells = sorted(sell_watch, key=lambda x: abs(x.get("change_pct", 0)), reverse=True)[:5]
                        fields.append({"name": "🔴 Sell Watch (≤ -thr)", "value": "\n".join([f"{r['netuid']} {r['change_pct']:+.2f}%" for r in top_sells]) or "(none)", "inline": True})
                    fields.append({"name": "Legend", "value": "🟢 Buy ≥ thr | 🔴 Sell ≤ -thr", "inline": False})
                except Exception:
                    pass
                color = 0x22c55e
                try:
                    if sell_watch:
                        color = 0xef4444
                    elif buy_candidates:
                        color = 0x16a34a
                except Exception:
                    pass
                embed = {"title": f"Portfolio Return Update ({tf})", "description": content, "color": color, "fields": fields, "buttons": buttons}
                self._discord.notify_embed(embed, channel_id=self.alert_channel_id)
            except Exception:
                self._discord.notify_message(content, channel_id=self.alert_channel_id)
        except Exception:
            pass

    def _trigger_minute_backfill(self, netuids: List[int]) -> None:
        """Kick off a quick minute-resolution backfill for severe movers."""
        try:
            hours = int(os.getenv("PRICE_ALERT_SEVERE_BACKFILL_HOURS", 2))
            res = os.getenv("PRICE_ALERT_SEVERE_BACKFILL_RES", "1m")
            from tools.tools_orchestrator import ohlc_backfill_tool
            payload = {"hours_from_end": hours, "res": res, "netuids": netuids}
            try:
                _ = ohlc_backfill_tool.invoke(payload) if hasattr(ohlc_backfill_tool, 'invoke') else ohlc_backfill_tool(**payload)
            except TypeError:
                _ = ohlc_backfill_tool(payload)
        except Exception:
            try:
                # Fallback: direct DB-first upsert per netuid (no CSV)
                from tools.tools_subnet import upsert_subnet_ohlc_last_hours_to_db
                for n in netuids:
                    try:
                        _ = upsert_subnet_ohlc_last_hours_to_db.invoke({
                            "netuid": int(n),
                            "hours_from_end": int(os.getenv("PRICE_ALERT_SEVERE_BACKFILL_HOURS", 2)),
                            "res": os.getenv("PRICE_ALERT_SEVERE_BACKFILL_RES", "1m"),
                            "db_path": os.getenv("OHLC_DB_PATH") or get_services_config("database.ohlc_db_path", "OHLC_DB_PATH", "data/market_data.db"),
                        })
                    except Exception:
                        continue
            except Exception:
                pass

    def _log_to_db(self, changes: List[Dict[str, Any]], buy_candidates: Optional[List[Dict[str, Any]]], sell_watch: Optional[List[Dict[str, Any]]], message: str) -> None:
        try:
            svc = get_generic_db_service()
            # Ensure alerts_log table exists
            schema = {
                "id": "INTEGER PRIMARY KEY AUTOINCREMENT",
                "service": "TEXT",
                "event_time": "INTEGER",
                "run_id": "TEXT",
                "netuid": "INTEGER",
                "category": "TEXT",
                "price": "REAL",
                "change_pct": "REAL",
                "message": "TEXT",
                "extra": "TEXT"
            }
            _ = svc.create_table("alerts_log", schema=schema, primary_key=None, if_not_exists=True)
            ts = int(time.time())
            run_id = f"price_{ts}"
            rows = []
            bc = {int(r.get("netuid")) for r in (buy_candidates or []) if r.get("netuid") is not None}
            sc = {int(r.get("netuid")) for r in (sell_watch or []) if r.get("netuid") is not None}
            for c in changes or []:
                n = c.get("netuid")
                if n is None:
                    continue
                cat = "info"
                try:
                    n_int = int(n)
                    if n_int in bc:
                        cat = "buy"
                    elif n_int in sc:
                        cat = "sell"
                except Exception:
                    pass
                rows.append({
                    "service": "price",
                    "event_time": ts,
                    "run_id": run_id,
                    "netuid": int(n),
                    "category": cat,
                    "price": c.get("price"),
                    "change_pct": c.get("change_pct"),
                    "message": None,
                    "extra": None,
                })
            # Add summary row
            rows.append({
                "service": "price",
                "event_time": ts,
                "run_id": run_id,
                "netuid": None,
                "category": "summary",
                "price": None,
                "change_pct": None,
                "message": message,
                "extra": None,
            })
            if rows:
                svc.insert_rows("alerts_log", rows)
        except Exception as e:
            logger.warning(f"DB log failed: {e}")
