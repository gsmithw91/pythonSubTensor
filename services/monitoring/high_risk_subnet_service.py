"""High-risk subnet detector service."""

from __future__ import annotations

import json
import os
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from config.logging_config import get_logger

try:  # Tool wrappers
    from tools.tool_invoke import call_tool, call_tool_noargs  # type: ignore
except Exception:  # pragma: no cover - fallback during constrained tests
    def call_tool(fn, payload):
        return fn(**payload) if callable(fn) else {}

    def call_tool_noargs(fn):
        return fn() if callable(fn) else {}


logger = get_logger("high_risk_subnet_service", extra={"service": "high_risk_subnets"})


@dataclass
class SubnetSnapshot:
    first_seen_ts: int
    first_price: Optional[float] = None
    first_tao_reserve: Optional[float] = None
    last_seen_ts: int = field(default_factory=lambda: int(time.time()))


class HighRiskSubnetService:
    """Detect newly-activated subnets exhibiting high momentum or volatility."""

    name: str = "high_risk_subnet_service"
    version: str = "0.1.0"

    def __init__(
        self,
        interval_seconds: Optional[int] = None,
        max_age_hours: float = 72.0,
        min_candles: int = 4,
        db_path: str = "data/market_data.db",
        cache_path: str = "data/servicesnapshots/high_risk_subnets.json",
        watchlist_size: int = 12,
    ) -> None:
        self.interval_seconds = max(300, int(interval_seconds or int(os.getenv("HIGH_RISK_SUBNET_INTERVAL_SECONDS", "900"))))
        self.max_age_hours = float(os.getenv("HIGH_RISK_SUBNET_MAX_AGE_HOURS", max_age_hours))
        self.min_candles = int(os.getenv("HIGH_RISK_SUBNET_MIN_CANDLES", min_candles))
        self.db_path = db_path
        self.cache_path = Path(cache_path)
        self.watchlist_size = watchlist_size
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self._cycle_lock = threading.Lock()
        self.launch_cache: Dict[str, SubnetSnapshot] = self._load_cache()
        self.watchlist: List[Dict[str, Any]] = []
        self.stats: Dict[str, Any] = {
            "start_time": None,
            "last_cycle": None,
            "cycles": 0,
            "last_error": None,
            "last_run": None,
            "watchlist_count": 0,
        }

    # --- Lifecycle -----------------------------------------------------
    def start(self) -> bool:
        if self._running:
            return False
        self._running = True
        self.stats["start_time"] = datetime.utcnow().isoformat()
        self._thread = threading.Thread(target=self._loop, name="HighRiskSubnetLoop", daemon=True)
        self._thread.start()
        logger.info("HighRiskSubnetService started (interval %ss)", self.interval_seconds)
        return True

    def stop(self) -> bool:
        if not self._running:
            return False
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5.0)
        return True

    def is_running(self) -> bool:
        return self._running

    # --- Introspection -------------------------------------------------
    def status(self) -> Dict[str, Any]:
        return {
            "running": self._running,
            "interval_seconds": self.interval_seconds,
            "max_age_hours": self.max_age_hours,
            "min_candles": self.min_candles,
            "stats": dict(self.stats),
            "watchlist": self.watchlist,
        }

    def health_check(self) -> Dict[str, Any]:
        try:
            return {"status": "ok" if self._running else "degraded", "details": self.status()}
        except Exception as exc:  # pragma: no cover
            return {"status": "error", "message": str(exc)}

    def get_metrics(self) -> Dict[str, Any]:
        try:
            s = self.stats or {}
            return {
                "watchlist_count": int(s.get("watchlist_count", len(self.watchlist) if hasattr(self, "watchlist") else 0) or 0),
                "cycles": int(s.get("cycles", 0) or 0),
                "has_error": bool(s.get("last_error") is not None),
            }
        except Exception:
            return {}

    # --- Core execution ------------------------------------------------
    def _loop(self) -> None:
        while self._running:
            start = time.time()
            try:
                self._cycle(None)
            except Exception as exc:  # pragma: no cover
                logger.error("High-risk subnet cycle failed: %s", exc)
            elapsed = time.time() - start
            sleep_for = max(30.0, self.interval_seconds - elapsed)
            time.sleep(sleep_for)

    def run_now(self, **override: Any) -> Dict[str, Any]:
        return self._cycle(override or {})

    def _cycle(self, override: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        if not self._cycle_lock.acquire(blocking=False):
            return {"success": False, "error": "cycle_locked"}
        try:
            result = self._evaluate_subnets(override or {})
            self.stats["last_cycle"] = datetime.utcnow().isoformat()
            self.stats["cycles"] = int(self.stats.get("cycles", 0) or 0) + 1
            self.stats["last_error"] = None
            self.stats["last_run"] = result
            self.stats["watchlist_count"] = len(self.watchlist)
            return result
        except Exception as exc:  # pragma: no cover
            self.stats["last_error"] = str(exc)
            logger.error("High-risk subnet evaluation error: %s", exc)
            return {"success": False, "error": str(exc)}
        finally:
            try:
                self._cycle_lock.release()
            except Exception:
                pass

    # --- Helpers -------------------------------------------------------
    def _evaluate_subnets(self, override: Dict[str, Any]) -> Dict[str, Any]:
        end_unix = int(override.get("end_unix") or time.time())
        max_age_hours = float(override.get("max_age_hours") or self.max_age_hours)
        max_age_seconds = int(max_age_hours * 3600)
        netuid_filter = override.get("netuids")
        if isinstance(netuid_filter, (list, tuple, set)):
            netuid_filter = [int(n) for n in netuid_filter]
        else:
            netuid_filter = None

        live_rows, live_error = self._fetch_live_rows()
        netuids = [row.get("netuid") for row in live_rows if row.get("netuid") is not None]
        if netuid_filter:
            netuids = [n for n in netuids if n in netuid_filter]
        if not netuids:
            return {
                "success": False,
                "error": "no_live_data",
                "details": {"live_error": live_error},
            }

        analysis: List[Dict[str, Any]] = []
        for netuid in netuids:
            try:
                score = self._score_subnet(
                    int(netuid),
                    live_rows,
                    end_unix=end_unix,
                    max_age_seconds=max_age_seconds,
                )
                if score:
                    analysis.append(score)
            except Exception as exc:
                logger.debug("Skipping subnet %s: %s", netuid, exc)
                continue

        analysis.sort(key=lambda r: r.get("score", 0), reverse=True)
        self.watchlist = analysis[: self.watchlist_size]
        self._persist_cache()
        return {
            "success": True,
            "generated_at": datetime.utcnow().isoformat(),
            "watchlist_size": len(self.watchlist),
            "watchlist": self.watchlist,
            "live_error": live_error,
        }

    def _fetch_live_rows(self) -> Tuple[List[Dict[str, Any]], Optional[str]]:
        try:
            from tools.tools_subnet import fetch_subnets_live  # type: ignore

            rows = call_tool_noargs(fetch_subnets_live)
            if isinstance(rows, dict):
                rows = rows.get("rows", [])  # inconsistent shape fallback
            if not isinstance(rows, list):
                rows = []
            return rows, None
        except Exception as exc:
            logger.warning("fetch_subnets_live failed: %s", exc)
            return [], str(exc)

    def _score_subnet(
        self,
        netuid: int,
        live_rows: List[Dict[str, Any]],
        *,
        end_unix: int,
        max_age_seconds: int,
    ) -> Optional[Dict[str, Any]]:
        from tools.tools_ohlc_db import ohlc_query  # type: ignore

        # Query hourly data for activation window
        start_unix = end_unix - max_age_seconds
        hourly = call_tool(
            ohlc_query,
            {
                "db_path": self.db_path,
                "interval": "1h",
                "netuids": [netuid],
                "start_unix": start_unix,
                "end_unix": end_unix,
                "limit": 500,
            },
        )
        rows = (hourly or {}).get("rows") if isinstance(hourly, dict) else None
        if not rows or len(rows) < max(2, self.min_candles):
            return None

        first_ts = int(rows[0]["timestamp_unix"])
        last_ts = int(rows[-1]["timestamp_unix"])
        age_hours = max(0.0, (last_ts - first_ts) / 3600.0)
        if age_hours > self.max_age_hours + 1:  # small buffer
            return None

        first_close = float(rows[0]["close"])
        last_close = float(rows[-1]["close"])
        if first_close <= 0:
            return None
        price_change_pct = ((last_close - first_close) / first_close) * 100.0
        high_peak = max(float(r["high"]) for r in rows)
        low_trough = min(float(r["low"]) for r in rows)
        trading_range_pct = ((high_peak - low_trough) / first_close) * 100.0 if first_close > 0 else 0.0

        # Recent minute-level volume (last 6 hours)
        try:
            minute_rows = call_tool(
                ohlc_query,
                {
                    "db_path": self.db_path,
                    "interval": "1m",
                    "netuids": [netuid],
                    "start_unix": end_unix - 6 * 3600,
                    "end_unix": end_unix,
                    "limit": 360,
                },
            ).get("rows", [])
        except Exception:
            minute_rows = []
        volumes = [float(r.get("volume") or 0.0) for r in minute_rows]
        if volumes:
            half = max(1, len(volumes) // 2)
            recent_volume = sum(volumes[-half:])
            prior_volume = sum(volumes[:-half]) or 1.0
            volume_ratio = recent_volume / prior_volume
        else:
            recent_volume = 0.0
            volume_ratio = 0.0

        live_map = {int(r.get("netuid")): r for r in live_rows if r.get("netuid") is not None}
        live_info = live_map.get(netuid, {})
        tao_reserve = self._safe_float(live_info.get("tao_reserve"))
        alpha_reserve = self._safe_float(live_info.get("alpha_reserve"))
        price_live = self._safe_float(live_info.get("price_tao_per_alpha"), fallback=last_close)

        launch = self._update_launch_cache(netuid, first_ts, first_close, tao_reserve)
        score, label, notes = self._heuristic_score(
            age_hours=age_hours,
            price_change_pct=price_change_pct,
            trading_range_pct=trading_range_pct,
            volume_ratio=volume_ratio,
            recent_volume=recent_volume,
            tao_reserve=tao_reserve,
        )
        if score <= 0:
            return None

        return {
            "netuid": netuid,
            "label": label,
            "score": round(score, 2),
            "age_hours": round(age_hours, 2),
            "candles": len(rows),
            "price_change_pct": round(price_change_pct, 2),
            "trading_range_pct": round(trading_range_pct, 2),
            "volume_ratio": round(volume_ratio, 2) if volume_ratio else None,
            "recent_volume": round(recent_volume, 4) if recent_volume else None,
            "tao_reserve": tao_reserve,
            "alpha_reserve": alpha_reserve,
            "last_close": round(last_close, 6),
            "live_price": price_live,
            "launch_info": {
                "first_seen_ts": launch.first_seen_ts,
                "first_price": launch.first_price,
                "activation_age_hours": round(max(age_hours, (end_unix - launch.first_seen_ts) / 3600.0), 2),
            },
            "notes": notes,
        }

    def _heuristic_score(
        self,
        *,
        age_hours: float,
        price_change_pct: float,
        trading_range_pct: float,
        volume_ratio: float,
        recent_volume: float,
        tao_reserve: Optional[float],
    ) -> Tuple[float, str, List[str]]:
        notes: List[str] = []
        score = 0.0
        label = "observe"
        liquidity_ok = (tao_reserve or 0.0) >= 0.25

        if age_hours <= 6 and price_change_pct >= 60 and trading_range_pct >= 80:
            label = "momentum_scalp"
            score = 90.0 + min(20.0, price_change_pct / 5.0)
            notes.append("Fresh launch with explosive momentum")
        elif price_change_pct >= 25 and volume_ratio >= 1.5:
            label = "hold_for_launch"
            score = 70.0 + min(15.0, price_change_pct / 6.0) + min(10.0, (volume_ratio - 1.0) * 5.0)
            notes.append("Volume accelerating with positive trend")
        elif price_change_pct <= -35 and trading_range_pct >= 60:
            label = "exit_after_spike"
            score = 55.0 + min(20.0, abs(price_change_pct) / 3.0)
            notes.append("Sharp retrace after launch spike")
        elif price_change_pct >= 15 and trading_range_pct >= 40:
            label = "momentum_watch"
            score = 55.0 + min(10.0, price_change_pct / 8.0)
            notes.append("Moderate upside with volatility")
        else:
            score = 0.0  # not interesting

        if score > 0:
            if not liquidity_ok:
                score *= 0.85
                notes.append("Low TAO reserve — execution risk")
            if volume_ratio >= 2.0 and recent_volume > 0:
                notes.append("Volume surge detected")
            if trading_range_pct >= 120:
                notes.append("Extremely wide trading range")
            if age_hours <= 3:
                notes.append("Early activation window")
        return score, label, notes

    def _update_launch_cache(
        self,
        netuid: int,
        first_ts: int,
        first_price: float,
        tao_reserve: Optional[float],
    ) -> SubnetSnapshot:
        key = str(netuid)
        snap = self.launch_cache.get(key)
        if snap is None or first_ts < snap.first_seen_ts:
            snap = SubnetSnapshot(
                first_seen_ts=first_ts,
                first_price=first_price,
                first_tao_reserve=tao_reserve,
            )
            self.launch_cache[key] = snap
        else:
            snap.last_seen_ts = int(time.time())
            if snap.first_price is None:
                snap.first_price = first_price
            if snap.first_tao_reserve is None and tao_reserve is not None:
                snap.first_tao_reserve = tao_reserve
        return snap

    def _persist_cache(self) -> None:
        try:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            data = {
                key: {
                    "first_seen_ts": value.first_seen_ts,
                    "first_price": value.first_price,
                    "first_tao_reserve": value.first_tao_reserve,
                    "last_seen_ts": value.last_seen_ts,
                }
                for key, value in self.launch_cache.items()
            }
            tmp = self.cache_path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
            tmp.replace(self.cache_path)
        except Exception as exc:
            logger.debug("Failed to persist launch cache: %s", exc)

    def _load_cache(self) -> Dict[str, SubnetSnapshot]:
        try:
            if self.cache_path.exists():
                raw = json.loads(self.cache_path.read_text(encoding="utf-8"))
                out: Dict[str, SubnetSnapshot] = {}
                for key, entry in raw.items():
                    out[key] = SubnetSnapshot(
                        first_seen_ts=int(entry.get("first_seen_ts")),
                        first_price=self._safe_float(entry.get("first_price")),
                        first_tao_reserve=self._safe_float(entry.get("first_tao_reserve")),
                        last_seen_ts=int(entry.get("last_seen_ts") or time.time()),
                    )
                return out
        except Exception as exc:
            logger.debug("Failed to load launch cache: %s", exc)
        return {}

    @staticmethod
    def _safe_float(value: Any, fallback: Optional[float] = None) -> Optional[float]:
        try:
            if value is None:
                return fallback
            return float(value)
        except Exception:
            return fallback
