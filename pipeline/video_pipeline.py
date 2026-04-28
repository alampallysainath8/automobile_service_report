"""
Pipeline — Video to Service Report
=====================================
Orchestrates the full pipeline:
  1. Probe video metadata
  2. [Parallel] Extract audio  +  Extract frames
  3. Transcribe audio (Whisper API)
  4. Describe all frames (GPT-4o Vision, parallel)
  5. Generate report content (LangChain + Groq)
  6. Render PDF

Returns the path to the generated PDF.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from loguru import logger

from config import settings
from ingestion.video_splitter import extract_audio, extract_frames, probe_video
from models.schemas import VideoInspection
from report.agent import generate_report
from report.pdf_generator import generate_pdf
from transcription.asr import transcribe
from vision.frame_describer import describe_frames


def process_video(video_id: str, video_path: str) -> Path:
    """
    Run the full pipeline for one video.

    Args:
        video_id:   Unique ID (used for directory names and output file naming).
        video_path: Absolute path to the uploaded video file.

    Returns:
        Path to the generated PDF service report.
    """
    video_path_obj = Path(video_path)
    logger.info(f"[{video_id}] Starting pipeline for: {video_path_obj.name}")

    # ── 1. Probe metadata ────────────────────────────────────────────────────
    meta = probe_video(str(video_path_obj))
    logger.info(
        f"[{video_id}] Duration={meta.duration:.1f}s  "
        f"FPS={meta.fps}  Audio={meta.has_audio}"
    )

    # ── 2. Parallel: extract audio + frames ──────────────────────────────────
    audio_dir   = settings.audio_dir  / video_id
    frame_dir   = settings.frames_dir / video_id
    audio_dir.mkdir(parents=True, exist_ok=True)
    frame_dir.mkdir(parents=True, exist_ok=True)

    audio_output = str(audio_dir / f"{video_id}.wav")

    logger.info(f"[{video_id}] Extracting audio and frames in parallel ...")
    with ThreadPoolExecutor(max_workers=2) as executor:
        audio_fut  = executor.submit(extract_audio, str(video_path_obj), audio_output)
        frames_fut = executor.submit(
            extract_frames, str(video_path_obj), str(frame_dir), settings.frames_per_second
        )
        audio_result = audio_fut.result()
        frame_paths  = frames_fut.result()

    logger.info(f"[{video_id}] {len(frame_paths)} frames extracted")

    # ── 3. Transcribe audio ──────────────────────────────────────────────────
    transcript_text = ""
    if audio_result and meta.has_audio:
        try:
            audio_obj   = transcribe(audio_result)
            transcript_text = audio_obj.timestamped_text
            logger.info(f"[{video_id}] Transcription done: {len(audio_obj.segments)} segments")
        except Exception as exc:
            logger.warning(f"[{video_id}] Transcription failed (continuing): {exc}")

    # ── 4. Describe all frames ───────────────────────────────────────────────
    frame_descriptions = []
    if frame_paths:
        frame_descriptions = describe_frames(frame_paths, fps=settings.frames_per_second)

    # ── 5. Compile inspection ────────────────────────────────────────────────
    inspection = VideoInspection(
        video_id=video_id,
        video_name=video_path_obj.name,
        duration=meta.duration,
        transcript=transcript_text,
        frame_descriptions=frame_descriptions,
    )

    # ── 6. Generate report text (Groq) ───────────────────────────────────────
    report_content = generate_report(inspection)

    # ── 7. Render PDF ────────────────────────────────────────────────────────
    pdf_path = settings.reports_dir / f"{video_id}_service_report.pdf"
    generate_pdf(report_content, video_path_obj.name, pdf_path)

    logger.info(f"[{video_id}] Pipeline complete → {pdf_path.name}")
    return pdf_path
