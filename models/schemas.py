"""
Pydantic data models for the automobile service report pipeline.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


# ── Video Metadata ────────────────────────────────────────────────────────────

class VideoMetadata(BaseModel):
    file_path: str
    filename: str
    duration: float
    fps: float
    width: int = 0
    height: int = 0
    has_audio: bool = True
    audio_sample_rate: int = 0


# ── Transcription ─────────────────────────────────────────────────────────────

class TranscriptSegment(BaseModel):
    start: float
    end: float
    text: str
    confidence: float = 1.0


class AudioTranscript(BaseModel):
    segments: list[TranscriptSegment]

    @property
    def full_text(self) -> str:
        return " ".join(s.text.strip() for s in self.segments)

    @property
    def timestamped_text(self) -> str:
        lines = []
        for s in self.segments:
            m_s = int(s.start) // 60
            s_s = int(s.start) % 60
            m_e = int(s.end) // 60
            s_e = int(s.end) % 60
            lines.append(f"[{m_s}:{s_s:02d}–{m_e}:{s_e:02d}] {s.text.strip()}")
        return "\n".join(lines)


# ── Vision ────────────────────────────────────────────────────────────────────

class FrameDescription(BaseModel):
    frame_index: int
    timestamp: float
    image_path: str
    description: str = ""


# ── Report Pipeline ───────────────────────────────────────────────────────────

class VideoInspection(BaseModel):
    video_id: str
    video_name: str
    duration: float
    transcript: str = ""
    frame_descriptions: list[FrameDescription] = Field(default_factory=list)

    @property
    def inspection_text(self) -> str:
        """Compile all inspection data into a single text block for the LLM."""
        lines: list[str] = []

        if self.transcript:
            lines.append("=== AUDIO / SPEECH TRANSCRIPT ===")
            lines.append(self.transcript)
            lines.append("")

        if self.frame_descriptions:
            lines.append("=== VISUAL INSPECTION — FRAME-BY-FRAME ANALYSIS ===")
            for fd in self.frame_descriptions:
                if fd.description:
                    lines.append(f"[{fd.timestamp:.1f}s] {fd.description}")
            lines.append("")

        return "\n".join(lines)


class ReportStatus(BaseModel):
    report_id: str
    video_name: str
    status: str          # "processing" | "done" | "error"
    message: str = ""
    created_at: datetime = Field(default_factory=datetime.utcnow)
