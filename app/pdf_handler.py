from __future__ import annotations

import pikepdf
import fitz  # PyMuPDF


def decrypt_and_extract(pdf_path: str, password: str) -> str:
    if password:
        pikepdf.open(pdf_path, password=password).close()

    doc = fitz.open(pdf_path)
    try:
        text_parts = []
        for page in doc:
            text_parts.append(page.get_text())
        return "\n".join(text_parts)
    finally:
        doc.close()
