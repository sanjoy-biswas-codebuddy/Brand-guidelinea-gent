"""FastAPI application for brand guideline generation."""

from __future__ import annotations

import io
import shutil
import tempfile
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from app import BrandInput, generate_brand_guideline

# ── Paths ────────────────────────────────────────────────────────
BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

# ── App ──────────────────────────────────────────────────────────
app = FastAPI(title="Brand AI Agent", version="1.0.0")

# Holds the path of the last generated PDF so /download-pdf can serve it
_last_pdf: dict[str, str] = {}
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


# ── File text extraction helpers ─────────────────────────────────
def _extract_text_from_pdf(raw_bytes: bytes) -> str:
    from pypdf import PdfReader
    reader = PdfReader(io.BytesIO(raw_bytes))
    return "\n\n".join(page.extract_text() or "" for page in reader.pages).strip()


def _extract_text_from_docx(raw_bytes: bytes) -> str:
    from docx import Document
    doc = Document(io.BytesIO(raw_bytes))
    return "\n".join(para.text for para in doc.paragraphs).strip()


def _extract_text_from_file(filename: str, raw_bytes: bytes) -> str:
    ext = Path(filename).suffix.lower()
    if ext == ".pdf":
        return _extract_text_from_pdf(raw_bytes)
    if ext in (".docx",):
        return _extract_text_from_docx(raw_bytes)
    try:
        return raw_bytes.decode("utf-8").strip()
    except UnicodeDecodeError:
        return raw_bytes.decode("latin-1").strip()


# ── Routes ───────────────────────────────────────────────────────
@app.get("/", response_class=HTMLResponse)
def serve_ui() -> HTMLResponse:
    """Serve the chat-style brand guideline agent UI."""
    index_path = STATIC_DIR / "index.html"
    return HTMLResponse(content=index_path.read_text(encoding="utf-8"))


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/generate-brand")
async def generate_brand(
    project_name: str = Form(...),
    target_users: str = Form(...),
    goal: str = Form(...),
    competitors: str = Form(""),
    reference_links: str = Form(""),
    primary_color: str = Form(""),
    secondary_color: str = Form(""),
    heading_font: str = Form(""),
    body_font: str = Form(""),
    logo: UploadFile | None = File(default=None),
    files: list[UploadFile] = File(default=[]),
) -> dict[str, str]:
    """Generate a brand guideline PDF from form inputs + optional uploads."""

    # Competitors may come from the reference links or legacy form field
    comp_list = [c.strip() for c in competitors.split(",") if c.strip()] if competitors.strip() else []

    ref_links = [
        u.strip()
        for u in reference_links.replace(",", "\n").split("\n")
        if u.strip()
    ]

    # Extract text from uploaded files (brand guideline PDFs, docs, etc.)
    uploaded_parts: list[str] = []
    for f in files:
        raw = await f.read()
        if raw:
            text = _extract_text_from_file(f.filename or "file.txt", raw)
            if text:
                uploaded_parts.append(f"[{f.filename}]\n{text}")
    uploaded_content = "\n\n---\n\n".join(uploaded_parts)

    # Save logo to a temp file if provided
    logo_path = ""
    if logo and logo.filename:
        logo_bytes = await logo.read()
        if logo_bytes:
            ext = Path(logo.filename).suffix.lower()
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=ext, prefix="logo_")
            tmp.write(logo_bytes)
            tmp.close()
            logo_path = tmp.name

    request = BrandInput(
        project_name=project_name,
        target_users=target_users,
        competitors=comp_list,
        goal=goal,
        uploaded_content=uploaded_content,
        reference_links=ref_links if ref_links else None,
        primary_color=primary_color.strip(),
        secondary_color=secondary_color.strip(),
        heading_font=heading_font.strip(),
        body_font=body_font.strip(),
        logo_path=logo_path,
    )

    try:
        result = generate_brand_guideline(request)
    except EnvironmentError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500, detail=f"Brand generation failed: {exc}"
        ) from exc
    finally:
        # Clean up temp logo file
        if logo_path:
            Path(logo_path).unlink(missing_ok=True)

    # Store the generated PDF path so /download-pdf can find it
    _last_pdf["path"] = result["pdf_file"]

    return {
        "message": "Brand guideline generated",
        "pdf_file": result["pdf_file"],
        "content": result.get("content", ""),
    }


@app.get("/download-pdf")
def download_pdf() -> FileResponse:
    """Download the most recently generated brand guideline PDF."""
    pdf_path_str = _last_pdf.get("path", "")
    pdf_path = Path(pdf_path_str) if pdf_path_str else None

    if not pdf_path or not pdf_path.exists():
        raise HTTPException(
            status_code=404,
            detail="PDF not generated yet. Run /generate-brand first.",
        )
    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=pdf_path.name,
    )
