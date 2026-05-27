from __future__ import annotations
from jarvis_ai.system_logger import trace_class

import email
import imaplib
import logging
import smtplib
import time
from dataclasses import dataclass
from email.header import decode_header
from email.mime.text import MIMEText
from email.utils import parsedate_to_datetime
from typing import Any, Optional


@dataclass(slots=True)
@trace_class
class EmailConfig:
    imap_server: str = ""
    imap_port: int = 993
    smtp_server: str = ""
    smtp_port: int = 587
    username: str = ""
    password: str = ""


@trace_class
class EmailClient:
    def __init__(self, config: EmailConfig) -> None:
        self._config = config
        self._imap: Optional[imaplib.IMAP4_SSL] = None
        self._available = False

        if config.imap_server and config.username and config.password:
            self._available = True

    @property
    def available(self) -> bool:
        return self._available

    def _connect_imap(self) -> Optional[imaplib.IMAP4_SSL]:
        if self._imap:
            try:
                self._imap.noop()
                return self._imap
            except Exception:
                self._imap = None

        try:
            self._imap = imaplib.IMAP4_SSL(self._config.imap_server, self._config.imap_port)
            self._imap.login(self._config.username, self._config.password)
            return self._imap
        except Exception as e:
            logging.warning(f"IMAP connection failed: {e}")
            self._imap = None
            return None

    def _decode_mime(self, raw: bytes) -> str:
        decoded_parts = []
        for part, charset in decode_header(raw):
            if isinstance(part, bytes):
                decoded_parts.append(part.decode(charset or "utf-8", errors="replace"))
            else:
                decoded_parts.append(str(part))
        return "".join(decoded_parts)

    def _get_email_body(self, msg: email.message.Message, max_chars: int = 500) -> str:
        body = ""
        if msg.is_multipart():
            for part in msg.walk():
                if part.get_content_type() == "text/plain":
                    payload = part.get_payload(decode=True)
                    if payload:
                        charset = part.get_content_charset() or "utf-8"
                        body = payload.decode(charset, errors="replace")
                        break
                elif part.get_content_type() == "text/html" and not body:
                    payload = part.get_payload(decode=True)
                    if payload:
                        charset = part.get_content_charset() or "utf-8"
                        body = payload.decode(charset, errors="replace")
        else:
            payload = msg.get_payload(decode=True)
            if payload:
                charset = msg.get_content_charset() or "utf-8"
                body = payload.decode(charset, errors="replace")

        body = body.strip()[:max_chars]
        return body

    def get_inbox(
        self,
        folder: str = "INBOX",
        limit: int = 10,
        unread_only: bool = False,
    ) -> list[dict[str, Any]]:
        imap = self._connect_imap()
        if not imap:
            return []

        try:
            imap.select(folder)
            search_criteria = "UNSEEN" if unread_only else "ALL"
            status, message_ids = imap.search(None, search_criteria)
            if status != "OK":
                return []

            ids = message_ids[0].split()
            ids = ids[-limit:] if len(ids) > limit else ids
            emails = []
            for mid in reversed(ids):
                status, msg_data = imap.fetch(mid, "(RFC822)")
                if status != "OK":
                    continue
                raw_email = msg_data[0][1]
                msg = email.message_from_bytes(raw_email)

                subject = self._decode_mime(msg.get("Subject", "(No Subject)"))
                from_str = self._decode_mime(msg.get("From", ""))
                date_str = msg.get("Date", "")

                date_dt = None
                try:
                    date_dt = parsedate_to_datetime(date_str)
                except Exception:
                    pass

                body = self._get_email_body(msg)
                emails.append({
                    "id": mid.decode(),
                    "subject": subject,
                    "from": from_str,
                    "date": date_str,
                    "datetime": date_dt.isoformat() if date_dt else "",
                    "body": body,
                    "unread": True,
                })
            return emails
        except Exception as e:
            logging.warning(f"Failed to fetch inbox: {e}")
            return []

    def send_email(self, to: str, subject: str, body: str) -> bool:
        try:
            msg = MIMEText(body)
            msg["Subject"] = subject
            msg["From"] = self._config.username
            msg["To"] = to

            with smtplib.SMTP(self._config.smtp_server, self._config.smtp_port) as server:
                server.starttls()
                server.login(self._config.username, self._config.password)
                server.send_message(msg)
            return True
        except Exception as e:
            logging.warning(f"Failed to send email: {e}")
            return False

    def format_email(self, email_data: dict[str, Any]) -> str:
        return f"From: {email_data['from']}\nSubject: {email_data['subject']}\n{email_data['body']}"

    def format_email_list(self, emails: list[dict[str, Any]]) -> str:
        if not emails:
            return "No emails found."
        lines = []
        for i, em in enumerate(emails, 1):
            lines.append(f"  {i}. [{em['from']}] {em['subject']}")
        return "\n".join(lines)
