from __future__ import annotations

"""
Simple email notifier interface used by AlertsRouterService.

This implementation is deliberately minimal: it logs intent and returns
success when SMTP settings are not configured. When environment variables
are provided, it will attempt to send via SMTP.

Env vars (optional):
- EMAIL_SMTP_HOST
- EMAIL_SMTP_PORT (default 587)
- EMAIL_SMTP_USER
- EMAIL_SMTP_PASS
- EMAIL_FROM
- EMAIL_TO (comma-separated default recipients)
"""

import os
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from typing import List, Optional, Dict, Any

# Import the new configuration loader
try:
    from config.services_config_loader import get_services_config, get_services_config_int
except ImportError:
    # Fallback to environment-only if config loader not available
    def get_services_config(key_path, env_var=None, default=None, value_type=str):
        return os.getenv(env_var, default) if env_var else default
    def get_services_config_int(key_path, env_var=None, default=0):
        return int(os.getenv(env_var, str(default)))

from config.logging_config import get_logger
email_logger = get_logger("email_notifier", extra={"service":"notify"})

from config.logging_config import get_logger as _get_logger
logger = _get_logger("email_notifier", extra={"service":"notify"})


class EmailNotifier:
    # Standardized metadata
    name: str = "email_notifier"
    version: str = "0.1.0"
    def __init__(self,
                 smtp_host: Optional[str] = None,
                 smtp_port: Optional[int] = None,
                 username: Optional[str] = None,
                 password: Optional[str] = None,
                 default_from: Optional[str] = None,
                 default_recipients: Optional[List[str]] = None) -> None:
        # Sensitive credentials still from environment variables
        self.smtp_host = smtp_host or os.getenv("EMAIL_SMTP_HOST")
        self.smtp_port = int(os.getenv("EMAIL_SMTP_PORT", str(smtp_port or 587)))
        self.username = username or os.getenv("EMAIL_SMTP_USER")
        self.password = password or os.getenv("EMAIL_SMTP_PASS")
        self.default_from = default_from or os.getenv("EMAIL_FROM")
        self.default_recipients = default_recipients or [x.strip() for x in (os.getenv("EMAIL_TO", "").split(",") if os.getenv("EMAIL_TO") else []) if x.strip()]

    @property
    def enabled(self) -> bool:
        return bool(self.smtp_host and self.username and self.password and self.default_from)

    def send(self, subject: str, body: str, *, recipients: Optional[List[str]] = None) -> bool:
        if not self.enabled:
            logger.info(f"Email disabled; would send: {subject}")
            return True
        to = recipients or self.default_recipients
        if not to:
            logger.warning("Email enabled but no recipients configured")
            return False
        try:
            msg = MIMEText(body, _charset="utf-8")
            msg["Subject"] = subject
            msg["From"] = self.default_from
            msg["To"] = ", ".join(to)
            with smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=10) as server:
                server.starttls()
                server.login(self.username, self.password)
                server.sendmail(self.default_from, to, msg.as_string())
            logger.info(f"Email sent: {subject} -> {len(to)} recipient(s)")
            return True
        except Exception as e:
            logger.error(f"Email send failed: {e}")
            return False

    # BaseService-style helpers
    def status(self) -> dict:
        try:
            return {
                "enabled": self.enabled,
                "smtp_host": bool(self.smtp_host),
                "has_creds": bool(self.username and self.password),
                "has_from": bool(self.default_from),
                "default_recipient_count": len(self.default_recipients or []),
            }
        except Exception:
            return {"enabled": False}

    def health_check(self) -> dict:
        try:
            st = self.status()
            status = "ok" if st.get("enabled") else "degraded"
            return {"status": status, "details": st}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_metrics(self) -> dict:
        try:
            return {"default_recipient_count": len(self.default_recipients or [])}
        except Exception:
            return {}
