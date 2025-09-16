#!/usr/bin/env python3
"""
All Subnets Alert Service

Hourly (configurable) alert summarizing top gainers/decliners/most-volatile across
all discovered subnets. Uses quick_returns_summary with netuids discovered from
live snapshot; falls back to live price ranking if returns data unavailable.

Env:
- ALL_SUBNET_ALERT_INTERVAL_SECONDS=3600
- ALL_SUBNET_ALERT_TOP_N=10
- DISCORD_ALL_SUBNET_ALERT_CHANNEL_ID=<optional>
"""

from __future__ import annotations

import os
import threading
import time
from typing import Dict, Any, List, Optional

from config.logging_config import get_logger
all_subnets_alerts_logger = get_logger("all_subnets_alert_service", extra={"service":"alerts"})
from services.core.generic_db_service import get_generic_db_service
from tools.url_utils import normalize_base, build_url

logger = get_logger("all_subnet_alert", extra={"service":"alerts"})


class AllSubnetsAlertService:
    # Standardized metadata
    name: str = "all_subnets_alert"
    version: str = "0.1.0"
    def __init__(self,
                 interval_seconds: int = 900,
                 top_n: int = 10,
                 alert_channel_id: Optional[int] = None,
                 orchestrator=None,
                 discord_service=None,
                 ) -> None:
        self.interval_seconds = max(300, int(interval_seconds))
        self.top_n = max(1, int(top_n))
        self.alert_channel_id = alert_channel_id
        self._orchestrator = orchestrator
        self._discord = discord_service
        self._running = False
        self._thread: Optional[threading.Thread] = None

    def start(self) -> bool:
        if self._running:
            return False
        self._running = True
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()
        logger.info(f"AllSubnetsAlertService started with interval={self.interval_seconds}s top_n={self.top_n}")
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
            "top_n": self.top_n,
            "alert_channel_id": self.alert_channel_id,
        }

    # BaseService-compatible helpers
    def health_check(self) -> Dict[str, Any]:
        try:
            st = self.status()
            return {"status": "ok" if st.get("running") else "degraded", "details": st}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_metrics(self) -> Dict[str, Any]:
        try:
            # Minimal metrics for visibility; extended metrics handled in tools
            return {
                "top_n": int(self.top_n),
            }
        except Exception:
            return {}

    def update_config(self, cfg: Dict[str, Any]) -> Dict[str, Any]:
        try:
            if "interval_seconds" in cfg:
                self.interval_seconds = max(300, int(cfg["interval_seconds"]))
            if "top_n" in cfg:
                self.top_n = max(1, int(cfg["top_n"]))
            if "alert_channel_id" in cfg:
                v = cfg["alert_channel_id"]
                self.alert_channel_id = int(v) if v not in (None, "", 0) else None
            return {"success": True, "config": self.status()}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def _run_loop(self):
        while self._running:
            t0 = time.time()
            try:
                self._cycle()
            except Exception as e:
                logger.exception("AllSubnetsAlertService cycle failed: %s", e)
            dt = time.time() - t0
            time.sleep(max(1.0, self.interval_seconds - dt))

    def run_cycle_now(self) -> Dict[str, Any]:
        try:
            return self._cycle()
        except Exception as e:
            return {"success": False, "error": str(e)}

    def _discover_all_netuids(self) -> List[int]:
        try:
            from tools.tools_subnet import fetch_subnets_live
            rows = fetch_subnets_live.invoke({}) if hasattr(fetch_subnets_live, 'invoke') else fetch_subnets_live()
            ids = sorted({int(r.get("netuid")) for r in rows if r.get("netuid") is not None})
            logger.info(f"Discovered {len(ids)} live netuids")
            return ids
        except Exception as e:
            logger.error(f"Failed to discover netuids: {e}")
            return []

    def _cycle(self) -> Dict[str, Any]:
        tf = os.getenv("ALL_SUBNET_ALERT_TIMEFRAME", "1h")
        res = os.getenv("ALL_SUBNET_ALERT_RES", "1m")
        base = normalize_base(os.getenv("BACKEND_BASE_URL"), "http://127.0.0.1:5001")
        netuids = self._discover_all_netuids()
        if not netuids:
            return {"success": False, "error": "no_netuids"}
        # Try quick returns summary with database-first mode for freshest data
        try:
            from tools.tools_returns_quick import quick_returns_summary
            # Force database-first mode for alerts to get freshest data
            os.environ["RETURNS_PREFER_CSV_FOR_TESTS"] = "false"
            payload = {"netuids": netuids, "timeframe": tf, "res_hint": res, "mode": "all", "top_n": self.top_n, "use_live_price_latest": True}
            qr = quick_returns_summary.invoke(payload) if hasattr(quick_returns_summary,'invoke') else quick_returns_summary(**payload)
            sections = (qr.get("summary",{}) or {}).get("sections", {}) if isinstance(qr, dict) else {}
            # Filter non-list metadata keys to satisfy tool schema (pydantic)
            clean_sections = {k: v for k, v in sections.items() if isinstance(v, list)}
            # Prefer alert_agent formatting via orchestrator if available
            embed = None
            try:
                if self._orchestrator and isinstance(self._orchestrator, dict) and self._orchestrator.get("execute_agent_command"):
                    exec_cmd = self._orchestrator["execute_agent_command"]
                    req = {
                        "agent_name": "alert_agent",
                        "command": "format_alert_embed",
                        "parameters": {"title": "All Subnets Price Update (1h)", "sections": clean_sections, "timeframe": tf},
                    }
                    res = exec_cmd.invoke(req) if hasattr(exec_cmd, 'invoke') else exec_cmd(**req)
                    if isinstance(res, dict):
                        # Normalize embed payload shape
                        data = res.get("data") or res.get("result") or res
                        if isinstance(data, dict) and any(k in data for k in ("fields","title","color")):
                            embed = data
            except Exception:
                embed = None
            # Fallback to tools-based formatter
            if embed is None:
                from tools.tools_alert_bridge import alert_format_embed
                embed = (
                    alert_format_embed.invoke({"title": "All Subnets Price Update (1h)", "sections": clean_sections, "timeframe": tf})
                    if hasattr(alert_format_embed,'invoke')
                    else alert_format_embed(title="All Subnets Price Update (1h)", sections=clean_sections, timeframe=tf)
                )
            if isinstance(embed, dict):
                # Emphasize buy/sell signals from sections using threshold (default 3%)
                try:
                    # Robust parsing for env floats (tolerate inline comments)
                    def _pf(name: str, default_val: float) -> float:
                        val = os.getenv(name)
                        if val is None:
                            return default_val
                        try:
                            token = str(val).strip().split()[0]
                            return float(token)
                        except Exception:
                            return default_val
                    thr = _pf("ALL_ALERT_SIGNAL_PCT", _pf("ALERT_ENTRY_5M_RET_PCT", 3.0))
                    sig_fields = []
                    tg = (clean_sections.get("top_gainers") or [])
                    td = (clean_sections.get("top_decliners") or [])
                    buys = [r for r in tg if float(r.get("return_pct", 0)) >= thr][:5]
                    sells = [r for r in td if abs(float(r.get("return_pct", 0))) >= thr][:5]
                    if buys:
                        sig_fields.append({"name": f"🟢 Buy Signals (≥ {thr:.1f}%)", "value": "\n".join([f"{int(r['netuid'])} {float(r['return_pct']):+.2f}%" for r in buys]), "inline": True})
                    if sells:
                        sig_fields.append({"name": f"🔴 Sell Watch (≤ -{thr:.1f}%)", "value": "\n".join([f"{int(r['netuid'])} {float(r['return_pct']):+.2f}%" for r in sells]), "inline": True})
                    embed.setdefault("fields", []).extend(sig_fields)
                    embed.setdefault("fields", []).append({"name": "Legend", "value": "🟢 Buy ≥ thr | 🔴 Sell ≤ -thr", "inline": False})
                    # Add execute hints for quick action
                    try:
                        suggestions: List[str] = []
                        for r in buys[:3]:
                            suggestions.append(f"/stake_quote netuid:{int(r['netuid'])} tao_amount:0.5")
                        for r in sells[:3]:
                            suggestions.append(f"/unstake_quote netuid:{int(r['netuid'])} alpha_amount:0.250000")
                        if suggestions:
                            embed.setdefault("fields", []).append({"name": "Try", "value": "\n".join(suggestions), "inline": False})
                    except Exception:
                        pass
                    # Color shift
                    if sells:
                        embed["color"] = 0xef4444
                    elif buys:
                        embed["color"] = 0x16a34a
                except Exception:
                    pass
                embed.setdefault("buttons", []).append({"label": "Open Returns", "url": build_url(base, "/returns", {"scope": "all", "timeframe": tf, "res_hint": res, "mode": "all", "top_n": self.top_n})})
                try:
                    base_ui = normalize_base(os.getenv("FRONTEND_BASE_URL") or base.replace(":5001", ":3000"))
                    # Try to pick a top mover to pre-fill Stake card
                    preferred = None
                    try:
                        tg = (clean_sections.get("top_gainers") or [])
                        if tg and isinstance(tg, list) and tg[0].get("netuid") is not None:
                            preferred = int(tg[0]["netuid"])
                        if preferred is None:
                            td = (clean_sections.get("top_decliners") or [])
                            if td and td[0].get("netuid") is not None:
                                preferred = int(td[0]["netuid"])
                    except Exception:
                        preferred = None
                    if preferred is not None:
                        stake_url = f"{base_ui}?netuid={preferred}&prefill=stake&tao=0.5"
                    else:
                        stake_url = base_ui
                    embed.setdefault("buttons", []).append({"label": "Stake UI", "url": stake_url})
                except Exception:
                    pass
                # Attach a brief description about netuids count
                embed["description"] = f"Evaluated from {len(netuids)} live subnets"
                # DB logging for buy/sell signals
                try:
                    if os.getenv("ALERTS_DB_ENABLE", "1") in ("1","true","True"):
                        self._log_to_db_from_sections(clean_sections, thr=float(os.getenv("ALL_ALERT_SIGNAL_PCT", os.getenv("ALERT_ENTRY_5M_RET_PCT", 3.0))), timeframe=tf, res_hint=res)
                except Exception:
                    pass
                # Critical emphasis when movers exceed CRITICAL threshold
                try:
                    crit_thr = float(os.getenv("ALL_ALERT_CRITICAL_PCT", 10.0))
                    tg = (clean_sections.get("top_gainers") or [])
                    td = (clean_sections.get("top_decliners") or [])
                    has_critical = any(abs(float(r.get("return_pct", 0.0) or 0.0)) >= crit_thr for r in (tg + td))
                    if has_critical:
                        embed["title"] = f"🚨 CRITICAL Movers • {embed.get('title','')}"
                        embed["color"] = 0xdc2626
                        embed["description"] = (embed.get("description") or "") + "\nAct now: review top movers and execute trades."
                except Exception:
                    pass
                # Mark as critical to trigger mentions when configured
                embed["critical"] = True if any(abs(float((r or {}).get("return_pct") or 0.0)) >= float(os.getenv("ALL_ALERT_CRITICAL_PCT", 10.0)) for r in (clean_sections.get("top_gainers") or []) + (clean_sections.get("top_decliners") or [])) else False
                self._send_embed(embed)
                logger.info("AllSubnetsAlertService sent returns summary embed")
                return {"success": True, "evaluated": len(netuids), "mode": "returns"}
        except Exception as e:
            logger.warning(f"Returns summary failed, will try live price ranking: {e}")

        # Fallback: live price ranking by current price
        try:
            from tools.tools_subnet import fetch_subnets_live
            rows = fetch_subnets_live.invoke({}) if hasattr(fetch_subnets_live, 'invoke') else fetch_subnets_live()
            top = sorted(rows, key=lambda r: (r.get("price_tao_per_alpha") or 0.0), reverse=True)[: self.top_n]
            # Build fields
            def fmt_top(lst):
                return "\n".join([f"{r.get('netuid')} — {float(r.get('price_tao_per_alpha') or 0):.6f} TAO/α" for r in lst]) or "(none)"
            fields = [
                {"name": f"Top by Price ({self.top_n})", "value": fmt_top(top), "inline": False}
            ]
            embed = {"title": "All Subnets Price Snapshot", "description": f"Now | {len(rows)} subnets", "color": 0x38bdf8, "fields": fields, "buttons": [{"label": "Open Returns", "url": build_url(base, "/returns", {"scope": "all", "timeframe": tf, "res_hint": res, "mode": "all", "top_n": self.top_n})}]}
            # DB logging for top price snapshot (info category)
            try:
                if os.getenv("ALERTS_DB_ENABLE", "1") in ("1","true","True"):
                    self._log_price_snapshot(rows, top_n=self.top_n)
            except Exception:
                pass
            self._send_embed(embed)
            return {"success": True, "evaluated": len(rows), "mode": "live_price"}
        except Exception as e:
            logger.error(f"Fallback live price ranking failed: {e}")
            return {"success": False, "error": str(e)}

    def _send_embed(self, embed: Dict[str, Any]):
        try:
            if self._discord is not None:
                self._discord.notify_embed(embed, channel_id=self.alert_channel_id)
        except Exception:
            pass

    def _log_to_db_from_sections(self, sections: Dict[str, Any], thr: float, timeframe: str, res_hint: str) -> None:
        try:
            svc = get_generic_db_service()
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
            run_id = f"all_subnets_{ts}"
            rows: List[Dict[str, Any]] = []
            tg = sections.get("top_gainers") or []
            td = sections.get("top_decliners") or []
            buys = [r for r in tg if float(r.get("return_pct", 0)) >= thr][:10]
            sells = [r for r in td if abs(float(r.get("return_pct", 0))) >= thr][:10]
            for r in buys:
                try:
                    rows.append({
                        "service": "all_subnets",
                        "event_time": ts,
                        "run_id": run_id,
                        "netuid": int(r.get("netuid")),
                        "category": "buy",
                        "price": None,
                        "change_pct": float(r.get("return_pct")),
                        "message": None,
                        "extra": None,
                    })
                except Exception:
                    continue
            for r in sells:
                try:
                    rows.append({
                        "service": "all_subnets",
                        "event_time": ts,
                        "run_id": run_id,
                        "netuid": int(r.get("netuid")),
                        "category": "sell",
                        "price": None,
                        "change_pct": float(r.get("return_pct")),
                        "message": None,
                        "extra": None,
                    })
                except Exception:
                    continue
            # Add summary row
            rows.append({
                "service": "all_subnets",
                "event_time": ts,
                "run_id": run_id,
                "netuid": None,
                "category": "summary",
                "price": None,
                "change_pct": None,
                "message": f"returns_summary {timeframe}/{res_hint}",
                "extra": None,
            })
            if rows:
                svc.insert_rows("alerts_log", rows)
        except Exception as e:
            logger.warning(f"DB log (all_subnets sections) failed: {e}")

    def _log_price_snapshot(self, rows_live: List[Dict[str, Any]], top_n: int = 10) -> None:
        try:
            svc = get_generic_db_service()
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
            run_id = f"all_subnets_price_{ts}"
            # Top by price
            top = sorted(rows_live, key=lambda r: (r.get("price_tao_per_alpha") or 0.0), reverse=True)[: top_n]
            rows = []
            for r in top:
                try:
                    rows.append({
                        "service": "all_subnets",
                        "event_time": ts,
                        "run_id": run_id,
                        "netuid": int(r.get("netuid")),
                        "category": "info",
                        "price": float(r.get("price_tao_per_alpha") or 0),
                        "change_pct": None,
                        "message": "top_by_price",
                        "extra": None,
                    })
                except Exception:
                    continue
            if rows:
                svc.insert_rows("alerts_log", rows)
        except Exception as e:
            logger.warning(f"DB log (price snapshot) failed: {e}")
