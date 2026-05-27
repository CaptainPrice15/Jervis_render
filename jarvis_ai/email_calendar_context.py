from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import logging
import threading
import time
from dataclasses import dataclass
from typing import Any, Optional, Callable
from datetime import datetime

from .config import Settings
from .email_client import EmailClient, EmailConfig


@dataclass
@trace_class
class ContextUpdate:
    source: str
    summary: str
    details: str
    timestamp: str


@trace_class
class EmailCalendarContext:
    def __init__(self, settings: Settings, on_update: Optional[Callable[[ContextUpdate], None]] = None, email_client: Optional[EmailClient] = None):
        self._settings = settings
        self._on_update = on_update
        self._email_client = email_client
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._last_unread_count = 0
        self._init_clients()

    def _init_clients(self) -> None:
        if self._settings.enable_email and not self._email_client:
            ec = EmailConfig(
                imap_server=self._settings.email_imap_server,
                imap_port=self._settings.email_imap_port,
                smtp_server=self._settings.email_smtp_server,
                smtp_port=self._settings.email_smtp_port,
                username=self._settings.email_username,
                password=self._settings.email_password,
            )
            self._email_client = EmailClient(ec)

    @property
    def available(self) -> bool:
        return bool(self._email_client and self._email_client.available)

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._thread.start()
        logging.info("Email context monitoring started")

    def stop(self) -> None:
        self._running = False
        if self._thread:
            self._thread.join(timeout=2)
        logging.info("Email context monitoring stopped")

    def _monitor_loop(self) -> None:
        while self._running:
            try:
                self._check_emails()
            except Exception as e:
                logging.warning(f"Context monitoring error: {e}")
            time.sleep(self._settings.email_check_interval)

    def _check_emails(self) -> None:
        if not self._settings.enable_email or not self._email_client:
            return
        if not self._settings.email_notify_unread:
            return

        try:
            emails = self._email_client.get_inbox(limit=5, unread_only=True)
            unread_count = len(emails)

            if unread_count > self._last_unread_count and self._last_unread_count > 0:
                diff = unread_count - self._last_unread_count
                if self._on_update and emails:
                    top_email = emails[0]
                    self._on_update(ContextUpdate(
                        source="email",
                        summary=f"{diff} new unread email(s)",
                        details=f"Latest: {top_email['from']} - {top_email['subject']}",
                        timestamp=datetime.now().isoformat()
                    ))
            elif unread_count > 0 and self._last_unread_count == 0:
                if self._on_update and emails:
                    self._on_update(ContextUpdate(
                        source="email",
                        summary=f"{unread_count} unread email(s)",
                        details=f"Latest: {emails[0]['from']} - {emails[0]['subject']}",
                        timestamp=datetime.now().isoformat()
                    ))

            self._last_unread_count = unread_count
        except Exception as e:
            logging.warning(f"Email check failed: {e}")

    def get_current_context(self) -> dict[str, Any]:
        context = {"email": {}, "calendar": {}}

        if self._email_client and self._email_client.available:
            try:
                emails = self._email_client.get_inbox(limit=5, unread_only=True)
                context["email"] = {
                    "unread_count": len(emails),
                    "recent": [{"from": e["from"], "subject": e["subject"]} for e in emails[:3]]
                }
            except Exception as e:
                logging.warning(f"Failed to get email context: {e}")

        return context

    def format_context_summary(self) -> str:
        context = self.get_current_context()
        lines = []

        if context["email"]:
            email = context["email"]
            lines.append(f"📧 Emails: {email.get('unread_count', 0)} unread")
            for e in email.get("recent", []):
                lines.append(f"   - {e['subject'][:50]} from {e['from']}")

        return "\n".join(lines) if lines else "No email data available."