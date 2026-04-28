"""
FastAPI Backend — Automobile Service Report API
================================================
Endpoints:
  POST /reports/generate         Upload video → start background pipeline
  GET  /reports/{id}/status      Poll processing status
  GET  /reports/{id}/download    Download generated PDF
  GET  /reports                  List all reports
  DELETE /reports/{id}           Delete report and files
  GET  /health                   Check API connectivity
"""
from __future__ import annotations

import shutil
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import BackgroundTasks, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from loguru import logger

from config import settings
from models.schemas import ReportStatus
from pipeline.video_pipeline import process_video

app = FastAPI(
    title="Automobile Service Report API",
    description="Upload a vehicle inspection video → download a professional PDF service report",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory state (survives until server restart)
_status: dict[str, ReportStatus] = {}
_report_paths: dict[str, Path]   = {}

SUPPORTED_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}


# ── Background task ───────────────────────────────────────────────────────────

def _run_pipeline(report_id: str, video_path: str) -> None:
    try:
        _status[report_id].status  = "processing"
        _status[report_id].message = "Extracting frames and audio..."
        pdf_path = process_video(report_id, video_path)
        _report_paths[report_id]   = pdf_path
        _status[report_id].status  = "done"
        _status[report_id].message = "Report ready"
        logger.info(f"[{report_id}] Done → {pdf_path.name}")
    except Exception as exc:
        _status[report_id].status  = "error"
        _status[report_id].message = str(exc)
        logger.error(f"[{report_id}] Pipeline failed: {exc}")


# ── Endpoints ─────────────────────────────────────────────────────────────────

@app.post("/reports/generate", response_model=ReportStatus, status_code=202)
async def generate_report_endpoint(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
) -> ReportStatus:
    """Upload a vehicle inspection video and start report generation."""
    suffix = Path(file.filename or "video.mp4").suffix.lower()
    if suffix not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            400,
            f"Unsupported file type '{suffix}'. Accepted: {', '.join(SUPPORTED_EXTENSIONS)}",
        )

    report_id  = str(uuid.uuid4())
    video_path = settings.videos_dir / f"{report_id}{suffix}"

    with open(video_path, "wb") as f:
        shutil.copyfileobj(file.file, f)

    status = ReportStatus(
        report_id=report_id,
        video_name=file.filename or f"{report_id}{suffix}",
        status="processing",
        message="Queued",
        created_at=datetime.now(timezone.utc),
    )
    _status[report_id] = status
    background_tasks.add_task(_run_pipeline, report_id, str(video_path))

    logger.info(f"Queued: {file.filename} → {report_id}")
    return status


@app.get("/reports/{report_id}/status", response_model=ReportStatus)
async def get_status(report_id: str) -> ReportStatus:
    """Poll the processing status of a report."""
    if report_id not in _status:
        raise HTTPException(404, "Report not found")
    return _status[report_id]


@app.get("/reports/{report_id}/download")
async def download_report(report_id: str):
    """Download the generated PDF service report."""
    if report_id not in _status:
        raise HTTPException(404, "Report not found")

    st = _status[report_id]
    if st.status == "processing":
        raise HTTPException(409, "Report is still being generated. Please wait.")
    if st.status == "error":
        raise HTTPException(422, f"Report generation failed: {st.message}")

    pdf_path = _report_paths.get(report_id)
    if not pdf_path or not pdf_path.exists():
        raise HTTPException(404, "PDF file not found on server")

    safe_name = st.video_name.rsplit(".", 1)[0][:40]
    filename  = f"service_report_{safe_name}.pdf"
    return FileResponse(str(pdf_path), media_type="application/pdf", filename=filename)


@app.get("/reports", response_model=list[ReportStatus])
async def list_reports() -> list[ReportStatus]:
    """List all reports sorted newest first."""
    return sorted(_status.values(), key=lambda s: s.created_at, reverse=True)


@app.delete("/reports/{report_id}", status_code=204)
async def delete_report(report_id: str) -> None:
    """Delete a report and all associated files."""
    if report_id not in _status:
        raise HTTPException(404, "Report not found")

    _status.pop(report_id)
    pdf_path = _report_paths.pop(report_id, None)

    if pdf_path and pdf_path.exists():
        pdf_path.unlink(missing_ok=True)

    for vid_file in settings.videos_dir.glob(f"{report_id}.*"):
        vid_file.unlink(missing_ok=True)
    for d in [settings.frames_dir / report_id, settings.audio_dir / report_id]:
        if d.exists():
            shutil.rmtree(d)

    logger.info(f"Deleted report {report_id}")


@app.get("/health")
async def health() -> dict:
    """Check OpenAI and Groq connectivity."""
    import openai
    result: dict = {}

    try:
        openai.OpenAI(api_key=settings.openai_api_key).models.list()
        result["openai"] = "ok"
    except Exception as exc:
        result["openai"] = f"error: {exc}"

    try:
        from langchain_groq import ChatGroq
        ChatGroq(model=settings.groq_model, api_key=settings.groq_api_key)
        result["groq"] = "ok"
        result["groq_model"] = settings.groq_model
    except Exception as exc:
        result["groq"] = f"error: {exc}"

    result["status"] = (
        "ok"
        if all(v == "ok" for k, v in result.items() if k not in {"status", "groq_model"})
        else "degraded"
    )
    return result
