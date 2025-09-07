"""
Notification Notifiers

Multi-channel notifications via Discord (handled by bot), Telegram, email, generic webhooks.
This module provides thin wrappers with environment-based configuration.
"""

from __future__ import annotations

import os
from typing import Optional

def send_telegram_message(text: str, *, bot_token: Optional[str] = None, chat_id: Optional[str] = None) -> bool:
    try:
        import requests
        bot_token = bot_token or os.getenv("TELEGRAM_BOT_TOKEN")
        chat_id = chat_id or os.getenv("TELEGRAM_CHAT_ID")
        if not bot_token or not chat_id:
            return False
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        resp = requests.post(url, json={"chat_id": chat_id, "text": text}, timeout=8)
        return resp.ok
    except Exception:
        return False


def send_email_smtp(subject: str, body: str, *, smtp_host: Optional[str] = None, smtp_port: Optional[int] = None,
                    username: Optional[str] = None, password: Optional[str] = None,
                    to_addr: Optional[str] = None, from_addr: Optional[str] = None) -> bool:
    try:
        import smtplib
        from email.mime.text import MIMEText
        smtp_host = smtp_host or os.getenv("SMTP_HOST")
        smtp_port = smtp_port or int(os.getenv("SMTP_PORT", "587"))
        username = username or os.getenv("SMTP_USER")
        password = password or os.getenv("SMTP_PASS")
        to_addr = to_addr or os.getenv("ALERT_EMAIL_TO")
        from_addr = from_addr or os.getenv("ALERT_EMAIL_FROM", username)
        if not all([smtp_host, smtp_port, username, password, to_addr, from_addr]):
            return False
        msg = MIMEText(body)
        msg['Subject'] = subject
        msg['From'] = from_addr
        msg['To'] = to_addr
        with smtplib.SMTP(smtp_host, smtp_port, timeout=8) as server:
            server.starttls()
            server.login(username, password)
            server.sendmail(from_addr, [to_addr], msg.as_string())
        return True
    except Exception:
        return False


def send_webhook(url: str, payload: dict) -> bool:
    try:
        import requests
        resp = requests.post(url, json=payload, timeout=8)
        return resp.ok
    except Exception:
        return False

