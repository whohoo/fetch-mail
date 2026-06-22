from __future__ import annotations

import fitz  # PyMuPDF


def decrypt_and_extract(pdf_path: str, password: str) -> str:
    doc = fitz.open(pdf_path)
    if doc.is_encrypted and password:
        doc.authenticate(password)
    try:
        text_parts = []
        for page in doc:
            text_parts.append(page.get_text())
        return "\n".join(text_parts)
    finally:
        doc.close()
