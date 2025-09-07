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

from logs.logger import setup_logger
from tools.url_utils import normalize_base, build_url

logger = setup_logger("price_alert", "logs/price_alert.log")


class PriceAlertService:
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
        self._state: Dict[str, Any] = {"last": {}}  # {netuid: price}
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
    def get_config(self) -> Dict[str, Any]:
        return {
            "interval_seconds": self.interval_seconds,
            "min_change_pct": self.min_change_pct,
            "alert_channel_id": self.alert_channel_id,
        }
    def update_config(self, cfg: Dict[str, Any]) -> Dict[str, Any]:
        try:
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

    def _cycle(self) -> Dict[str, Any]:
        netuids = self._get_portfolio_netuids()
        logger.info(f"PriceAlertService cycle: portfolio netuids={netuids}")
        if not netuids:
            logger.info("No portfolio netuids found; skipping alert")
            return {"success": True, "message": "no_netuids"}

        prices = self._fetch_live_prices()
        if not prices:
            return {"success": False, "error": "no_prices"}

        lines = []
        changes = []
        buy_candidates = []  # >= +threshold
        sell_watch = []      # <= -threshold
        last: Dict[str, Any] = self._state.get("last", {})
        now_seen: Dict[str, Any] = dict(last)
        for n in netuids:
            cur = prices.get(n)
            if cur is None:
                continue
            prev = last.get(str(n))
            pct = None
            if isinstance(prev, (int, float)) and prev > 0:
                pct = (cur / float(prev) - 1.0) * 100.0
            # Filter by min_change_pct if configured
            if pct is None or abs(pct) >= self.min_change_pct:
                lines.append(f"{n:>3}: {cur:.6f} TAO/α{f' ({pct:+.2f}%)' if pct is not None else ''}")
                changes.append({"netuid": n, "price": cur, "change_pct": pct})
            # Collect signal buckets for UI emphasis (±3% default via tier manager thresholds)
            try:
                if pct is not None:
                    if pct >= float(os.getenv("PRICE_ALERT_BUY_SIGNAL_PCT", os.getenv("ALERT_ENTRY_5M_RET_PCT", 3.0))):
                        buy_candidates.append({"netuid": n, "change_pct": pct})
                    elif pct <= -float(os.getenv("PRICE_ALERT_SELL_SIGNAL_PCT", os.getenv("ALERT_ENTRY_5M_RET_PCT", 3.0))):
                        sell_watch.append({"netuid": n, "change_pct": pct})
            except Exception:
                pass
            # Update last seen
            now_seen[str(n)] = float(cur)

        self._state["last"] = now_seen
        self._save_state()

        if not lines:
            logger.info("No significant changes; nothing to alert")
            return {"success": True, "message": "no_changes"}

        msg = "📈 Portfolio Price Update (live)\n" + "\n".join(lines)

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
                            fmt_params = {"title": "Portfolio Price Update (live)", "sections": clean_sections, "timeframe": tf}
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
                embed = {"title": "Portfolio Price Update (live)", "description": content, "color": color, "fields": fields, "buttons": buttons}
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
                # Fallback to direct subnet backfill per netuid
                from tools.subnetTools import fetch_subnet_ohlc_windowed_to_csv
                for n in netuids:
                    try:
                        fetch_subnet_ohlc_windowed_to_csv(int(n), hours_from_end=2, res='1m', out_name=f"minute_subnet_{int(n)}_ohlc_1m.csv")
                    except Exception:
                        continue
            except Exception:
                pass
