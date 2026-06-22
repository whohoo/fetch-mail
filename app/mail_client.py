from __future__ import annotations

import base64
import email
import imaplib
import logging
import tempfile
from datetime import date, datetime
from email.header import decode_header
from email.message import Message
from email.utils import parsedate_to_datetime
from typing import List, Tuple

from rich.console import Console
from rich.table import Table

logger = logging.getLogger(__name__)
console = Console()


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

    @staticmethod
    def _encode_imap_utf7(text: str) -> str:
        buf: list[str] = []
        out: list[str] = []
        for ch in text:
            if 0x20 <= ord(ch) <= 0x7E and ch != "&":
                if buf:
                    out.append(MailClient._encode_imap_utf7_buf(buf))
                    buf = []
                out.append(ch)
            else:
                buf.append(ch)
        if buf:
            out.append(MailClient._encode_imap_utf7_buf(buf))
        return "".join(out)

    @staticmethod
    def _encode_imap_utf7_buf(chars: list[str]) -> str:
        raw = "".join(chars).encode("utf-16-be")
        b64 = base64.b64encode(raw).decode("ascii").rstrip("=").replace("/", ",")
        return f"&{b64}-"

    @staticmethod
    def _decode_imap_utf7(text: str) -> str:
        parts: list[str] = []
        buf: list[str] = []
        i = 0
        while i < len(text):
            if text[i] == "&":
                if buf:
                    parts.append("".join(buf))
                    buf = []
                i += 1
                b64 = []
                while i < len(text) and text[i] != "-":
                    b64.append(text[i])
                    i += 1
                if not b64:
                    parts.append("&")
                else:
                    raw = "".join(b64).replace(",", "/")
                    missing = 4 - len(raw) % 4
                    if missing < 4:
                        raw += "=" * missing
                    parts.append(base64.b64decode(raw).decode("utf-16-be"))
                i += 1  # skip '-'
            else:
                buf.append(text[i])
                i += 1
        if buf:
            parts.append("".join(buf))
        return "".join(parts)

    def list_folders(self) -> list[tuple[str, str, bool]]:
        """Return (decoded_name, raw_imap_path, is_selectable) for all mailboxes."""
        if not self._conn:
            raise RuntimeError("not connected")
        result, data = self._conn.list()
        if result != "OK":
            return []
        folders: list[tuple[str, str, bool]] = []
        for item in data:
            raw = item.decode()
            try:
                flags_end = raw.index(")")
                flags = raw[1:flags_end]
                rest = raw[flags_end + 1 :].strip()
                # rest: "/" "folder"
                parts = rest.split('"')
                name = parts[-2] if len(parts) >= 3 else ""
                decoded = MailClient._decode_imap_utf7(name)
                selectable = "\\NoSelect" not in flags
                folders.append((decoded, name, selectable))
            except Exception:
                continue
        return folders

    def search_across_folders(
        self,
        subject: str,
        folders: list[str] | None = None,
        since: date | None = None,
        before: date | None = None,
    ) -> list[bytes]:
        if not self._conn:
            raise RuntimeError("not connected")

        target_folders = folders or ["INBOX"]
        available = self.list_folders()
        logger.debug("Available folders:")
        for decoded, raw, sel in available:
            logger.debug(f"  {decoded} ({raw}) selectable={sel}")

        matched: set[str] = set()
        for user_name in target_folders:
            un = user_name.lower()
            for decoded, raw, selectable in available:
                if not selectable:
                    continue
                if un == "inbox" and raw == "INBOX":
                    matched.add("INBOX")
                elif un in decoded.lower() or decoded.lower() in un:
                    matched.add(raw)

        if not matched:
            logger.warning(f"None of {target_folders} found, falling back to INBOX")
            matched = {"INBOX"}

        all_ids: list[bytes] = []
        seen: set[bytes] = set()
        for folder in matched:
            self._conn.select(folder)
            logger.info(f"Searching folder: {MailClient._decode_imap_utf7(folder)}")

            criteria: list[str] = []
            if since:
                criteria.append(f"SINCE {since.strftime('%d-%b-%Y')}")
            if before:
                criteria.append(f"BEFORE {before.strftime('%d-%b-%Y')}")

            result, data = self._conn.search(None, *criteria)
            if result != "OK":
                continue

            ids = [i for i in (data[0].split() if data[0] else []) if i not in seen]
            all_ids.extend(ids)
            seen.update(ids)

        if not subject:
            return all_ids

        filtered = []
        for mid in all_ids:
            result2, data2 = self._conn.fetch(
                mid, "(BODY.PEEK[HEADER.FIELDS (SUBJECT)])"
            )
            if result2 != "OK":
                continue
            raw = data2[0][1] if isinstance(data2[0], tuple) else data2[0]
            msg = email.message_from_bytes(raw)
            mail_subject = MailClient._decode_header_str(msg.get("Subject", ""))
            if subject.lower() in mail_subject.lower():
                filtered.append(mid)
        return filtered

    def list_mails(self, mail_ids: List[bytes], limit: int = 10) -> None:
        if not self._conn:
            raise RuntimeError("not connected")
        table = Table(title=f"Mails (showing first {min(limit, len(mail_ids))})")
        table.add_column("#", style="dim")
        table.add_column("Date")
        table.add_column("From")
        table.add_column("Subject")
        for i, mid in enumerate(mail_ids[:limit], 1):
            result, data = self._conn.fetch(
                mid, "(BODY.PEEK[HEADER.FIELDS (SUBJECT DATE FROM)])"
            )
            if result != "OK":
                continue
            raw = data[0][1] if isinstance(data[0], tuple) else data[0]
            msg = email.message_from_bytes(raw)
            subject = self._decode_header_str(msg.get("Subject", ""))
            date_raw = msg.get("Date", "")
            try:
                dt = parsedate_to_datetime(date_raw)
                date_ = dt.strftime("%b %d %H:%M")
            except Exception:
                date_ = date_raw
            from_ = self._decode_header_str(msg.get("From", ""))
            table.add_row(str(i), date_, from_, subject)
        console.print(table)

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
            subject = self._decode_header_str(msg.get("Subject", ""))
            logger.info(f"Processing mail: {subject}")
            for part in msg.walk():
                if not self._is_pdf_attachment(part):
                    continue
                filename = self._decode_header_str(part.get_filename())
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
        if (
            part.get_content_maintype() == "application"
            and part.get_content_subtype() == "pdf"
        ):
            return True
        raw_filename = part.get_filename()
        if raw_filename:
            decoded = MailClient._decode_header_str(raw_filename)
            if decoded.lower().endswith(".pdf"):
                return True
        return False

    @staticmethod
    def _decode_header_str(raw: str | None) -> str:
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
