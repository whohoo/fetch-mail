from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass
class Config:
    email: str = ""
    auth_code: str = ""
    search_subject: str = ""
    pdf_password: str = ""
    imap_server: str = "imap.qq.com"
    imap_port: int = 993
    download_all: bool = False

    @classmethod
    def from_env(cls) -> "Config":
        return cls(
            email=os.environ["QQ_EMAIL"],
            auth_code=os.environ["QQ_AUTH_CODE"],
            search_subject=os.environ["QQ_SEARCH_SUBJECT"],
            pdf_password=os.environ.get("PDF_PASSWORD", ""),
            download_all=os.environ.get("DOWNLOAD_ALL", "0") == "1",
        )
