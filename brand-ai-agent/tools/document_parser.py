"""Parse PDF / DOCX / TXT into plain text."""

from __future__ import annotations

import io
from pathlib import Path


def parse_document(filename: str, raw: bytes, *, max_chars: int = 50_000) -> str:
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        return _parse_pdf(raw)[:max_chars]
    if ext in (".docx", ".doc"):
        return _parse_docx(raw)[:max_chars]
    try:
        return raw.decode("utf-8").strip()[:max_chars]
    except UnicodeDecodeError:
        return raw.decode("latin-1", errors="replace").strip()[:max_chars]


def _parse_pdf(raw: bytes) -> str:
    import pdfplumber

    parts: list[str] = []
    with pdfplumber.open(io.BytesIO(raw)) as pdf:
        for page in pdf.pages[:40]:
            t = page.extract_text() or ""
            if t.strip():
                parts.append(t.strip())
    return "\n\n".join(parts)


def _parse_docx(raw: bytes) -> str:
    from docx import Document

    doc = Document(io.BytesIO(raw))
    return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
