#!/usr/bin/env python3
"""
Portfolio Risk Alert Service

Runs in the background and periodically evaluates portfolio-level risk via
tools.tools_alerts_portfolio.evaluate_portfolio_risk_alerts, posting alerts to
Discord and optional channels (Telegram, Email, Webhook). Includes basic
suppression (cooldowns per alert key) and escalation on repeated/worsening
conditions. Configurable at runtime via REST in server/app_enhanced.py.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, asdict
from typing import Dict, Any, Optional, Tuple, List
import os

from config.logging_config import get_logger
risk_alert_logger = get_logger("portfolio_risk_alert", extra={"service":"alerts"})

logger = get_logger("portfolio_risk_service", extra={"service":"alerts"})

try:
    from tools.tools_alerts_portfolio import evaluate_portfolio_risk_alerts as _eval_risk
except Exception:
    _eval_risk = None  # type: ignore

try:
    # Optional discord service will be injected by server
    from services.discord.discord_bot_service_enhanced import DiscordBotService  # noqa: F401
except Exception:
    DiscordBotService = None  # type: ignore

try:
    from services.notify.telegram_notifier import send_telegram_message
    from services.notify.email_notifier import send_email_smtp  
    from services.notify.webhook_notifier import send_webhook
except Exception:
    def send_telegram_message(text: str, **kwargs):  # type: ignore
        return False
    def send_email_smtp(subject: str, body: str, **kwargs):  # type: ignore
        return False
    def send_webhook(url: str, payload: dict):  # type: ignore
        return False


@dataclass
class PortfolioRiskConfig:
    interval_seconds: int = 900
    exposure_cap_pct: float = 60.0
    var_cap_tao: float = 0.5
    max_weight_cap: float = 0.5
    cooldown_seconds: int = 3600
    escalate_after: int = 3
    channels: Tuple[str, ...] = ("discord",)
    alert_channel_id: Optional[int] = None


class PortfolioRiskAlertService:
    # Standardized metadata
    name: str = "portfolio_risk_alert"
    version: str = "0.1.0"
    def __init__(self, *,
                 interval_seconds: int = 900,
                 exposure_cap_pct: float = 60.0,
                 var_cap_tao: float = 0.5,
                 max_weight_cap: float = 0.5,
                 cooldown_seconds: int = 3600,
                 escalate_after: int = 3,
                 channels: Optional[List[str]] = None,
                 alert_channel_id: Optional[int] = None,
                 discord_service=None,
                 alerts_router=None):
        self.config = PortfolioRiskConfig(
            interval_seconds=interval_seconds,
            exposure_cap_pct=exposure_cap_pct,
            var_cap_tao=var_cap_tao,
            max_weight_cap=max_weight_cap,
            cooldown_seconds=cooldown_seconds,
            escalate_after=escalate_after,
            channels=tuple(channels or ["discord"]),
            alert_channel_id=alert_channel_id,
        )
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._last_sent: Dict[str, float] = {}
        self._repeat_count: Dict[str, int] = {}
        self._last_var: Optional[float] = None
        self._discord = discord_service
        self._alerts_router = alerts_router

    def start(self) -> bool:
        if self._running:
            return False
        self._running = True
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()
        logger.info("PortfolioRiskAlertService started")
        return True

    def stop(self) -> None:
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5)
        logger.info("PortfolioRiskAlertService stopped")

    def is_running(self) -> bool:
        return self._running

    def status(self) -> Dict[str, Any]:
        return {
            "running": self._running,
            "config": asdict(self.config),
            "last_var": self._last_var,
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
            val = self._last_var
            return {"var95_last": float(val) if isinstance(val, (int, float)) else None}
        except Exception:
            return {}

    def get_config(self) -> Dict[str, Any]:
        return asdict(self.config)

    def update_config(self, data: Dict[str, Any]) -> Dict[str, Any]:
        try:
            for k, v in (data or {}).items():
                if hasattr(self.config, k):
                    if k == "channels" and isinstance(v, list):
                        setattr(self.config, k, tuple(v))
                    elif k == "alert_channel_id" and v not in (None, ""):
                        try:
                            setattr(self.config, k, int(v))
                        except Exception:
                            pass
                    else:
                        setattr(self.config, k, v)
            return {"success": True, "config": asdict(self.config)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def run_now(self) -> Dict[str, Any]:
        try:
            return self._cycle()
        except Exception as e:
            return {"success": False, "error": str(e)}

    def _run(self):
        while self._running:
            try:
                self._cycle()
            except Exception as e:
                logger.error(f"PortfolioRiskAlertService cycle failed: {e}")
            time.sleep(max(10, int(self.config.interval_seconds)))

    def _alert_key(self, issue: Dict[str, Any]) -> str:
        t = issue.get("type", "unknown")
        n = issue.get("netuid", "-")
        return f"{t}:{n}"

    def _should_send(self, key: str, now_ts: float) -> bool:
        last = self._last_sent.get(key, 0.0)
        return (now_ts - last) >= float(self.config.cooldown_seconds)

    def _record_sent(self, key: str, now_ts: float) -> None:
        self._last_sent[key] = now_ts
        self._repeat_count[key] = self._repeat_count.get(key, 0) + 1

    def _escalation_level(self, key: str, var95: Optional[float] = None) -> str:
        count = self._repeat_count.get(key, 0)
        if var95 is not None and self._last_var is not None:
            try:
                if float(var95) > 1.2 * float(self._last_var):
                    return "urgent"
            except Exception:
                pass
        if count >= int(self.config.escalate_after):
            return "elevated"
        return "normal"

    def _format_message(self, title: str, details: List[str], level: str = "normal") -> str:
        prefix = "⚠️" if level == "elevated" else ("🚨" if level == "urgent" else "🔔")
        return f"{prefix} {title}\n" + "\n".join(f"• {d}" for d in details)

    def _send_notifications(self, title: str, description: str, fields: Optional[List[Tuple[str,str]]] = None, level: str = "normal", issue: Optional[Dict[str, Any]] = None):
        # Discord embed via enhanced service if available
        try:
            color = 0xf59e0b if level == "elevated" else (0xef4444 if level == "urgent" else 0x2563EB)
            if self._discord and "discord" in self.config.channels:
                # Prefer embed with buttons when available
                try:
                    n = (issue or {}).get("netuid")
                    from tools.url_utils import normalize_base, build_url
                    base = normalize_base(os.getenv("BACKEND_BASE_URL"), "http://127.0.0.1:5001")
                    base_ui = normalize_base(os.getenv("FRONTEND_BASE_URL") or base.replace(":5001", ":3000"))
                    # Build suggestions based on issue type
                    suggestions: List[str] = []
                    try:
                        itype = (issue or {}).get("type")
                        if itype == "concentration" and n is not None:
                            suggestions.append(f"/unstake_quote netuid:{int(n)} alpha_amount:0.250000")
                        elif itype == "max_weight" and n is not None:
                            suggestions.append(f"/unstake_quote netuid:{int(n)} alpha_amount:0.250000")
                        else:
                            # Generic portfolio actions
                            suggestions.append("/portfolio")
                    except Exception:
                        pass
                    em_fields = [{"name": k, "value": v, "inline": True} for (k, v) in (fields or [])]
                    if suggestions:
                        em_fields.append({"name": "Try", "value": "\n".join(suggestions), "inline": False})
                    em = {
                        "title": (f"🚨 {title}" if level == "urgent" else title),
                        "description": (description + ("\nImmediate action recommended." if level == "urgent" else "")),
                        "color": color,
                        "fields": em_fields,
                        "critical": True if level == "urgent" else False,
                    }
                    btns = [{"label": "Open Returns", "url": build_url(base, "/returns", {"scope": "all", "mode": "all", "timeframe": "1h", "res_hint": "1m"})}]
                    if n is not None:
                        btns.append({"label": "Stake UI", "url": f"{base_ui}?netuid={n}"})
                    em["buttons"] = btns
                    if hasattr(self._discord, "notify_embed"):
                        self._discord.notify_embed(em, channel_id=self.config.alert_channel_id)
                    else:
                        # Fallback plain alert
                        self._discord.send_alert(title=title, description=description, color=color)
                except Exception:
                    self._discord.send_alert(title=title, description=description, color=color)
        except Exception:
            pass
        # Telegram
        if "telegram" in self.config.channels:
            try:
                send_telegram_message(f"{title}\n\n{description}")
            except Exception:
                pass
        # Email
        if "email" in self.config.channels:
            try:
                send_email_smtp(subject=title, body=description)
            except Exception:
                pass
        # Webhook
        url = os.getenv("PORTFOLIO_RISK_WEBHOOK_URL")
        if url and "webhook" in self.config.channels:
            try:
                payload = {"title": title, "description": description, "fields": fields or [], "level": level}
                send_webhook(url, payload)
            except Exception:
                pass

        # Route to centralized alerts router (DB + Discord) for auditing and UI
        try:
            if self._alerts_router is not None:
                severity = "critical" if level == "urgent" else ("warning" if level == "elevated" else "info")
                payload = {
                    "issue": issue or {},
                    "fields": dict(fields) if fields else {},
                }
                self._alerts_router.emit_alert(
                    source="portfolio_risk",
                    severity=severity,
                    message=description,
                    payload=payload,
                    channels=["discord"],
                )
        except Exception:
            pass

    def _cycle(self) -> Dict[str, Any]:
        if _eval_risk is None:
            return {"success": False, "error": "evaluate_portfolio_risk_alerts not available"}
        res = _eval_risk.invoke({
            "exposure_cap_pct": self.config.exposure_cap_pct,
            "var_cap_tao": self.config.var_cap_tao,
            "max_weight_cap": self.config.max_weight_cap,
        }) if hasattr(_eval_risk, 'invoke') else _eval_risk(
            exposure_cap_pct=self.config.exposure_cap_pct,
            var_cap_tao=self.config.var_cap_tao,
            max_weight_cap=self.config.max_weight_cap,
        )
        now_ts = time.time()
        if not isinstance(res, dict) or not res.get("success"):
            return {"success": False, "error": res.get("error", "risk eval failed") if isinstance(res, dict) else "risk eval failed"}

        alerts = res.get("alerts", {})
        metrics = res.get("metrics", {})
        self._last_var = metrics.get("VaR_95")

        sent: List[Dict[str, Any]] = []
        for issue in (alerts.get("issues", []) or []) + (alerts.get("warnings", []) or []):
            key = self._alert_key(issue)
            if not self._should_send(key, now_ts):
                continue
            level = self._escalation_level(key, var95=self._last_var)
            # Build description
            title = "Portfolio Risk Alert"
            details = []
            if issue.get("type") == "concentration":
                details.append(f"Subnet {issue.get('netuid')}: {issue.get('pct'):.1f}% concentration > cap {self.config.exposure_cap_pct}%")
            elif issue.get("type") == "var":
                details.append(f"VaR(95%): {issue.get('value'):.3f} TAO > cap {self.config.var_cap_tao}")
            elif issue.get("type") == "max_weight":
                details.append(f"Max weight: {issue.get('value'):.2f} > cap {self.config.max_weight_cap}")
            else:
                details.append(issue.get("message", "Risk threshold exceeded"))
            desc = self._format_message(title, details, level)
            self._send_notifications(title, desc, level=level, issue=issue)
            self._record_sent(key, now_ts)
            sent.append({"key": key, "level": level, "issue": issue})
        return {"success": True, "sent": sent, "metrics": metrics}
