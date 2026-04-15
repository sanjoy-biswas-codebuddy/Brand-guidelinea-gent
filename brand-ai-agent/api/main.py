"""FastAPI — static UI at `/` + URL/document brand guideline pipeline."""

from __future__ import annotations

import asyncio
import io
import tempfile
import uuid
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

import agents.openai_config  # noqa: F401

from app import BrandInput, generate_brand_guideline
from models.guideline_schema import InputMode
from pipeline.brand_guideline_agent import run_brand_guideline_pipeline

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

app = FastAPI(title="AI Brand Guidelines Generator", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:8010",
        "http://localhost:8010",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

_last_pdf: dict[str, str] = {}
_downloads: dict[str, str] = {}
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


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


@app.get("/", response_class=HTMLResponse)
def serve_ui() -> HTMLResponse:
    index_path = STATIC_DIR / "index.html"
    return HTMLResponse(content=index_path.read_text(encoding="utf-8"))


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "ai-brand-guidelines"}


@app.post("/generate-brand-legacy")
async def generate_brand_legacy(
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
    """Original multi-field form (served by static/index.html)."""
    comp_list = (
        [c.strip() for c in competitors.split(",") if c.strip()]
        if competitors.strip()
        else []
    )
    ref_links = [
        u.strip()
        for u in reference_links.replace(",", "\n").split("\n")
        if u.strip()
    ]
    uploaded_parts: list[str] = []
    for f in files:
        raw = await f.read()
        if raw:
            text = _extract_text_from_file(f.filename or "file.txt", raw)
            if text:
                uploaded_parts.append(f"[{f.filename}]\n{text}")
    uploaded_content = "\n\n---\n\n".join(uploaded_parts)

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
        if logo_path:
            Path(logo_path).unlink(missing_ok=True)

    _last_pdf["path"] = result["pdf_file"]
    return {
        "message": "Brand guideline generated",
        "pdf_file": result["pdf_file"],
        "content": result.get("content", ""),
    }


@app.post("/generate-brand")
async def generate_brand_v2(
    input_mode: str = Form(...),
    url: str = Form(""),
    file: UploadFile | None = File(default=None),
    website_name: str = Form(""),
    target_audience: str = Form(""),
    goal: str = Form(""),
    logo: UploadFile | None = File(default=None),
    brand_guideline: UploadFile | None = File(default=None),
):
    """URL or document → structured JSON + landscape PDF.

    Optional briefing: website_name, target_audience, goal.
    Optional assets: logo (image), brand_guideline (reference PDF/DOCX/TXT).
    """
    mode_raw = input_mode.strip().lower()
    if mode_raw in ("website", "url", "web"):
        mode = InputMode.WEBSITE
    elif mode_raw in ("document", "upload", "file", "doc"):
        mode = InputMode.DOCUMENT
    else:
        raise HTTPException(
            status_code=400,
            detail="input_mode must be 'website' or 'document'.",
        )

    file_name: str | None = None
    file_bytes: bytes | None = None
    if file and file.filename:
        file_name = file.filename
        file_bytes = await file.read()

    logo_filename: str | None = None
    logo_bytes: bytes | None = None
    if logo and logo.filename:
        logo_filename = logo.filename
        logo_bytes = await logo.read()

    reference_doc_name: str | None = None
    reference_doc_bytes: bytes | None = None
    if brand_guideline and brand_guideline.filename:
        reference_doc_name = brand_guideline.filename
        reference_doc_bytes = await brand_guideline.read()

    try:
        structured, pdf_path, step_log = await asyncio.to_thread(
            run_brand_guideline_pipeline,
            input_mode=mode,
            url=url.strip() or None,
            file_name=file_name,
            file_bytes=file_bytes,
            website_name=website_name,
            target_audience=target_audience,
            goal=goal,
            logo_filename=logo_filename,
            logo_bytes=logo_bytes,
            reference_doc_name=reference_doc_name,
            reference_doc_bytes=reference_doc_bytes,
        )
    except EnvironmentError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Generation failed: {exc}",
        ) from exc

    did = uuid.uuid4().hex
    _downloads[did] = pdf_path

    return JSONResponse(
        {
            "message": "Brand guideline generated",
            "structured": structured.model_dump(),
            "pdf_download_id": did,
            "pdf_filename": Path(pdf_path).name,
            "steps": step_log,
        }
    )


@app.get("/download-pdf/{download_id}")
def download_pdf_by_id(download_id: str) -> FileResponse:
    path_str = _downloads.get(download_id, "")
    pdf_path = Path(path_str) if path_str else None
    if not pdf_path or not pdf_path.exists():
        raise HTTPException(status_code=404, detail="PDF not found.")
    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=pdf_path.name,
    )


@app.get("/download-pdf")
def download_pdf_last() -> FileResponse:
    """Legacy: last generated PDF (static UI)."""
    pdf_path_str = _last_pdf.get("path", "")
    pdf_path = Path(pdf_path_str) if pdf_path_str else None
    if not pdf_path or not pdf_path.exists():
        if _downloads:
            last_id = list(_downloads.keys())[-1]
            return download_pdf_by_id(last_id)
        raise HTTPException(
            status_code=404,
            detail="PDF not generated yet.",
        )
    return FileResponse(
        path=str(pdf_path),
        media_type="application/pdf",
        filename=pdf_path.name,
    )

@app.get("/preview-html")
def preview_html():
    """Render the last generated brand guideline as HTML in the browser."""
    from tools.guideline_pdf import _build, _theme
    if not _downloads:
        return HTMLResponse("<h1>No brand generated yet. Go to / and generate one first.</h1>")
    last_id = list(_downloads.keys())[-1]
    # Get the stored data
    import json
    data_path = Path("output") / last_id
    # Try to rebuild from the stored structured data
    try:
        json_files = list(data_path.glob("*_structured.json"))
        if json_files:
            with open(json_files[0], "r") as f:
                raw = json.load(f)
            from models.guideline_schema import BrandGuidelineStructured
            d = BrandGuidelineStructured(**raw)
            html_doc = _build(d, None)
            return HTMLResponse(html_doc)
    except Exception as e:
        pass
    # Fallback - build with dummy data
    from models.guideline_schema import BrandGuidelineStructured
    d = BrandGuidelineStructured()
    d.cover.brand_name = "PREVIEW"
    html_doc = _build(d, None)
    return HTMLResponse(html_doc)


@app.get("/analyze-scratchie")
def analyze_scratchie():
    from pypdf import PdfReader
    pdf_path = r"c:\sanjoy\Brand-guidelinea-gent\docs\Scratchie Brand Identity Guidelines 2025 (2).pdf"
    try:
        reader = PdfReader(pdf_path)
        output = []
        for i, page in enumerate(reader.pages[0:19]): # Analyze pages 0-18
            text = page.extract_text()
            output.append(f"--- PAGE {i} ---\n{text}")
        return HTMLResponse("<pre>" + "\n".join(output) + "</pre>")
    except Exception as e:
        return str(e)

