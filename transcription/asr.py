"""
Transcription — Whisper ASR
===========================
Converts a 16kHz mono WAV to timestamped transcript segments.

Backends:
  WHISPER_MODEL=api       → OpenAI Whisper API (fast, no GPU)
  WHISPER_MODEL=base/...  → Local Whisper model (offline)
"""
from __future__ import annotations

from pathlib import Path

from loguru import logger

from config import settings
from models.schemas import AudioTranscript, TranscriptSegment


def _transcribe_api(audio_path: str, language: str | None) -> list[TranscriptSegment]:
    import openai

    client = openai.OpenAI(api_key=settings.openai_api_key)
    file_size_mb = Path(audio_path).stat().st_size / 1024 / 1024
    logger.info(f"Transcribing via Whisper API ({file_size_mb:.1f} MB) ...")

    with open(audio_path, "rb") as f:
        response = client.audio.transcriptions.create(
            model="whisper-1",
            file=f,
            response_format="verbose_json",
            timestamp_granularities=["segment"],
            language=language,
        )

    segments = []
    for seg in response.segments:
        segments.append(TranscriptSegment(
            start=seg.start,
            end=seg.end,
            text=seg.text.strip(),
            confidence=getattr(seg, "avg_logprob", 1.0),
        ))
    logger.info(f"Transcribed {len(segments)} segments via Whisper API")
    return segments


def _transcribe_local(audio_path: str, model_size: str, language: str | None) -> list[TranscriptSegment]:
    try:
        import whisper
    except ImportError:
        raise ImportError("Install openai-whisper: uv add openai-whisper")

    logger.info(f"Loading local Whisper model: {model_size}")
    model = whisper.load_model(model_size)
    logger.info(f"Transcribing {Path(audio_path).name} ...")
    result = model.transcribe(audio_path, language=language, verbose=False)

    segments = []
    for seg in result["segments"]:
        segments.append(TranscriptSegment(
            start=seg["start"],
            end=seg["end"],
            text=seg["text"].strip(),
            confidence=seg.get("avg_logprob", 0.0),
        ))
    logger.info(f"Transcribed {len(segments)} segments (local Whisper {model_size})")
    return segments


def transcribe(
    audio_path: str,
    model_size: str | None = None,
    language: str | None = "en",
) -> AudioTranscript:
    """Transcribe audio file into an AudioTranscript with timestamped segments."""
    backend = (model_size or settings.whisper_model).lower()

    if backend == "api":
        segments = _transcribe_api(audio_path, language)
    else:
        segments = _transcribe_local(audio_path, backend, language)

    return AudioTranscript(segments=segments)
