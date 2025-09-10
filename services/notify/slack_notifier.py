from __future__ import annotations

"""
Simple Slack notifier via incoming webhook.

Env vars (optional):
- SLACK_WEBHOOK_URL: Slack Incoming Webhook URL.
"""

import os
import json
from typing import Optional

import requests

from config.logging_config import get_logger
slack_logger = get_logger("slack_notifier", extra={"service":"notify"})

from config.logging_config import get_logger as _get_logger
logger = _get_logger("slack_notifier", extra={"service":"notify"})


class SlackNotifier:
    # Standardized metadata
    name: str = "slack_notifier"
    version: str = "0.1.0"
    def __init__(self, webhook_url: Optional[str] = None) -> None:
        self.webhook_url = webhook_url or os.getenv("SLACK_WEBHOOK_URL")

    @property
    def enabled(self) -> bool:
        return bool(self.webhook_url)

    def send(self, text: str) -> bool:
        if not self.enabled:
            logger.info(f"Slack disabled; would send: {text[:80]}")
            return True
        try:
            resp = requests.post(self.webhook_url, data=json.dumps({"text": text}), headers={"Content-Type": "application/json"}, timeout=10)
            ok = 200 <= resp.status_code < 300
            if ok:
                logger.info("Slack message sent")
            else:
                logger.error(f"Slack send failed: {resp.status_code} {resp.text}")
            return ok
        except Exception as e:
            logger.error(f"Slack send exception: {e}")
            return False

    # BaseService-style helpers
    def status(self) -> dict:
        try:
            return {"enabled": self.enabled}
        except Exception:
            return {"enabled": False}

    def health_check(self) -> dict:
        try:
            st = self.status()
            return {"status": "ok" if st.get("enabled") else "degraded", "details": st}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def get_metrics(self) -> dict:
        try:
            return {}
        except Exception:
            return {}
