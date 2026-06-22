from __future__ import annotations

import email
import imaplib
import tempfile
from email.header import decode_header
from email.message import Message
from typing import List, Tuple


class MailClient:
    def __init__(self, server: str, port: int):
        self.server = server
        self.port = port
        self._conn: imaplib.IMAP4_SSL | None = None

    def connect(self, email_addr: str, auth_code: str) -> None:
        self._conn = imaplib.IMAP4_SSL(self.server, self.port)
        self._conn.login(email_addr, auth_code)

    def close(self) -> None:
        if self._conn:
            try:
                self._conn.close()
            except Exception:
                pass
            self._conn.logout()

    def search_mails(self, subject: str) -> List[bytes]:
        if not self._conn:
            raise RuntimeError("not connected")
        self._conn.select("INBOX")
        charset = None if subject.isascii() else "UTF-8"
        result, data = self._conn.search(charset, "SUBJECT", subject)
        if result != "OK":
            return []
        return data[0].split() if data[0] else []

    def fetch_pdf_attachments(self, mail_ids: List[bytes]) -> List[Tuple[str, str]]:
        if not self._conn:
            raise RuntimeError("not connected")
        results: List[Tuple[str, str]] = []
        for mid in mail_ids:
            result, data = self._conn.fetch(mid, "(RFC822)")
            if result != "OK":
                continue
            raw_email = data[0][1] if isinstance(data[0], tuple) else data[0]
            msg = email.message_from_bytes(raw_email)
            for part in msg.walk():
                if not self._is_pdf_attachment(part):
                    continue
                filename = self._decode_filename(part.get_filename())
                if not filename:
                    continue
                payload = part.get_payload(decode=True)
                if not payload:
                    continue
                tmp = tempfile.NamedTemporaryFile(
                    suffix=".pdf", prefix="mail_", delete=False
                )
                tmp.write(payload)
                tmp.close()
                results.append((filename, tmp.name))
        return results

    @staticmethod
    def _is_pdf_attachment(part: Message) -> bool:
        if part.get_content_maintype() != "application":
            return False
        if part.get_content_subtype() != "pdf":
            return False
        return True

    @staticmethod
    def _decode_filename(raw: str | None) -> str:
        if not raw:
            return ""
        parts = decode_header(raw)
        decoded = []
        for chunk, charset in parts:
            if isinstance(chunk, bytes):
                decoded.append(chunk.decode(charset or "utf-8", errors="replace"))
            else:
                decoded.append(chunk)
        return "".join(decoded)
