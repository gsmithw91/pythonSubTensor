from __future__ import annotations

import threading
import time
from typing import Any, Dict, List, Optional

from config.logging_config import get_logger
alerts_router_logger = get_logger("alerts_router", extra={"service":"alerts"})

from tools.tools_alerts_router_db import log_alert, update_delivery


logger = get_logger("alerts_router", extra={"service":"alerts"})


class AlertsRouterService:
    """Normalize and route alerts to channels (Discord/email/Slack).

    Minimal MVP: store alert in DB and optionally deliver to Discord if available.
    Provides basic dedupe and cooldown per (source, message) pair.
    """

    # Standardized metadata
    name: str = "alerts_router"
    version: str = "0.1.0"

    def __init__(self, *, discord_service=None, email_notifier=None, slack_notifier=None, cooldown_seconds: int = 300, per_source_cooldown: Optional[Dict[str, int]] = None, quota_limits: Optional[Dict[str, Dict[str, int]]] = None) -> None:
        self.discord_service = discord_service
        self.email_notifier = email_notifier
        self.slack_notifier = slack_notifier
        self.cooldown_seconds = int(cooldown_seconds)
        self.per_source_cooldown: Dict[str, int] = per_source_cooldown or {}
        # quota_limits: { source: { 'period_s': int, 'max_count': int } }
        self.quota_limits: Dict[str, Dict[str, int]] = quota_limits or {}
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._last_sent: Dict[str, float] = {}
        # sliding window counters per source
        self._sent_times: Dict[str, List[float]] = {}
        self._running = False

    def start(self) -> bool:
        if self._thread and self._thread.is_alive():
            return False
        self._thread = threading.Thread(target=self._loop, name="AlertsRouterService", daemon=True)
        self._thread.start()
        self._running = True
        logger.info("AlertsRouterService started")
        return True

    def stop(self) -> None:
        self._stop.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)
        self._running = False

    def _loop(self) -> None:
        # Placeholder loop to keep a thread running for future queue processing
        while not self._stop.is_set():
            self._stop.wait(1.0)

    # Base helpers
    def status(self) -> Dict[str, Any]:
        return {
            "running": bool(self._thread and self._thread.is_alive()),
            "cooldown_seconds": self.cooldown_seconds,
            "per_source_cooldown": self.per_source_cooldown,
            "quota_limits": self.quota_limits,
        }

    def health_check(self) -> Dict[str, Any]:
        try:
            st = self.status()
            return {"status": "ok" if st.get("running") else "degraded", "details": st}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_metrics(self) -> Dict[str, Any]:
        try:
            # expose per-source window sizes as rough throughput proxy
            return {
                "sources_tracked": len(self._sent_times),
            }
        except Exception:
            return {}

    def _allowed(self, source: str, message: str) -> bool:
        key = f"{source}:{message.strip()[:80]}"
        now = time.time()
        # Cooldown: prefer per-source override with safe conversion
        cooldown_val = self.per_source_cooldown.get(source, self.cooldown_seconds)
        try:
            cooldown = int(cooldown_val) if str(cooldown_val).strip() else self.cooldown_seconds
        except (ValueError, TypeError):
            cooldown = self.cooldown_seconds
        last = self._last_sent.get(key, 0.0)
        if now - last < cooldown:
            return False
        self._last_sent[key] = now
        # Quota: enforce per-source over a rolling window
        q = self.quota_limits.get(source)
        if q and q.get('period_s') and q.get('max_count'):
            period = int(q['period_s'])
            max_count = int(q['max_count'])
            window = self._sent_times.setdefault(source, [])
            # prune
            cutoff = now - period
            window[:] = [t for t in window if t >= cutoff]
            if len(window) >= max_count:
                return False
            window.append(now)
        return True

    def emit_alert(self, *, source: str, severity: str, message: str, payload: Optional[Dict[str, Any]] = None, channels: Optional[List[str]] = None) -> Dict[str, Any]:
        try:
            if not source or not severity or not message:
                return {"success": False, "error": "missing required fields"}
            if not self._allowed(source, message):
                return {"success": True, "skipped": True, "reason": "cooldown"}

            db_res = log_alert(source=source, severity=severity, message=message, payload=payload or {}, status="pending")
            alert_id = None
            if db_res.get("success"):
                # Best-effort: extract last row id via query – GenericDBService insert_rows doesn't return id
                # For MVP, we won't rely on id here
                pass
            delivered: List[str] = []
            channels = channels or ["discord"]
            for ch in channels:
                ch = ch.strip().lower()
                try:
                    if ch == "discord" and self.discord_service is not None:
                        title = f"[{severity.upper()}] {source}"
                        desc = message
                        color = 0xf59e0b if severity in ("warning", "warn") else 0x10b981 if severity == "info" else 0xef4444
                        fields = []
                        if payload:
                            fields = [{"name": k, "value": str(v)[:256], "inline": True} for k, v in list(payload.items())[:6]]
                        self.discord_service.notify_embed({
                            "title": title,
                            "description": desc,
                            "color": color,
                            "fields": fields,
                            "buttons": []
                        })
                        delivered.append("discord")
                    elif ch == "email" and self.email_notifier is not None:
                        subject = f"[{severity.upper()}] {source}"
                        body = message
                        if payload:
                            body += "\n\n" + "\n".join([f"- {k}: {v}" for k, v in list(payload.items())[:10]])
                        if self.email_notifier.send(subject, body):
                            delivered.append("email")
                    elif ch == "slack" and self.slack_notifier is not None:
                        text = f"[{severity.upper()}] {source}: {message}"
                        if self.slack_notifier.send(text):
                            delivered.append("slack")
                except Exception as e:
                    logger.error(f"Delivery failed for channel {ch}: {e}")
            if delivered:
                try:
                    update_delivery(alert_id or 0, channels=delivered, status="delivered")
                except Exception:
                    pass
            return {"success": True, "delivered": delivered}
        except Exception as e:
            logger.error(f"emit_alert failed: {e}")
            return {"success": False, "error": str(e)}

    # Configuration helpers (used by REST API)
    def get_config(self) -> Dict[str, Any]:
        return {
            "cooldown_seconds": self.cooldown_seconds,
            "per_source_cooldown": self.per_source_cooldown,
            "quota_limits": self.quota_limits,
            "channels": {
                "discord": self.discord_service is not None,
                "email": getattr(self.email_notifier, 'enabled', False) if self.email_notifier is not None else False,
                "slack": getattr(self.slack_notifier, 'enabled', False) if self.slack_notifier is not None else False,
            }
        }

    def update_config(self, update: Dict[str, Any]) -> Dict[str, Any]:
        try:
            cd = update.get("cooldown_seconds")
            if cd is not None:
                self.cooldown_seconds = int(cd)
            psc = update.get("per_source_cooldown")
            if isinstance(psc, dict):
                # coerce int values
                self.per_source_cooldown = {str(k): int(v) for k, v in psc.items()}
            ql = update.get("quota_limits")
            if isinstance(ql, dict):
                fixed: Dict[str, Dict[str, int]] = {}
                for src, spec in ql.items():
                    try:
                        period = int(spec.get('period_s'))
                        maxc = int(spec.get('max_count'))
                        fixed[str(src)] = {"period_s": period, "max_count": maxc}
                    except Exception:
                        continue
                self.quota_limits = fixed
            return {"success": True, "config": self.get_config()}
        except Exception as e:
            return {"success": False, "error": str(e)}
