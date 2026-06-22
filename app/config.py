from __future__ import annotations

import os
from dataclasses import dataclass
from datetime import date


@dataclass
class Config:
    email: str = ""
    auth_code: str = ""
    search_subject: str = ""
    pdf_password: str = ""
    imap_server: str = "imap.qq.com"
    imap_port: int = 993
    download_all: bool = False
    search_since: date | None = None
    search_before: date | None = None
    search_folders: list[str] | None = None

    @classmethod
    def from_env(cls) -> "Config":
        since_raw = os.environ.get("QQ_SEARCH_SINCE")
        before_raw = os.environ.get("QQ_SEARCH_BEFORE")
        folders_raw = os.environ.get("QQ_SEARCH_FOLDERS", "")
        return cls(
            email=os.environ["QQ_EMAIL"],
            auth_code=os.environ["QQ_AUTH_CODE"],
            search_subject=os.environ["QQ_SEARCH_SUBJECT"],
            pdf_password=os.environ.get("PDF_PASSWORD", ""),
            download_all=os.environ.get("DOWNLOAD_ALL", "0") == "1",
            search_since=date.fromisoformat(since_raw) if since_raw else None,
            search_before=date.fromisoformat(before_raw) if before_raw else None,
            search_folders=[f.strip() for f in folders_raw.split(",") if f.strip()] or None,
        )
