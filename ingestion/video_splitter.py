"""
Ingestion — Video Splitter
==========================
Probe video metadata with ffprobe and extract:
  - audio.wav   (16kHz mono PCM, ready for Whisper)
  - frames/     (JPEG frames at configured FPS)

FFmpeg must be on PATH.  The config.py auto-detects the WinGet install location.
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

from loguru import logger

from models.schemas import VideoMetadata


def probe_video(video_path: str) -> VideoMetadata:
    """Run ffprobe and return video metadata."""
    cmd = [
        "ffprobe",
        "-v", "quiet",
        "-print_format", "json",
        "-show_streams",
        "-show_format",
        video_path,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    data = json.loads(result.stdout)

    video_stream = next(
        (s for s in data["streams"] if s["codec_type"] == "video"), None
    )
    audio_stream = next(
        (s for s in data["streams"] if s["codec_type"] == "audio"), None
    )

    if video_stream is None:
        raise ValueError(f"No video stream found in: {video_path}")

    fps_str = video_stream.get("r_frame_rate", "25/1")
    num, den = fps_str.split("/")
    fps = float(num) / float(den)

    return VideoMetadata(
        file_path=str(Path(video_path).resolve()),
        filename=Path(video_path).name,
        duration=float(data["format"]["duration"]),
        fps=round(fps, 3),
        width=video_stream.get("width", 0),
        height=video_stream.get("height", 0),
        has_audio=audio_stream is not None,
        audio_sample_rate=int(audio_stream["sample_rate"]) if audio_stream else 0,
    )


def extract_audio(video_path: str, output_path: str, sample_rate: int = 16000) -> str | None:
    """Extract audio track as 16kHz mono PCM WAV for Whisper."""
    output = Path(output_path)
    output.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        "ffmpeg",
        "-i", video_path,
        "-vn",
        "-acodec", "pcm_s16le",
        "-ar", str(sample_rate),
        "-ac", "1",
        "-y",
        str(output),
    ]
    logger.info(f"Extracting audio from {Path(video_path).name} → {output.name}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        logger.warning(f"Audio extraction failed: {result.stderr[-200:]}")
        return None

    size_kb = output.stat().st_size / 1024
    logger.debug(f"Audio written: {size_kb:.0f} KB  ({sample_rate} Hz mono)")
    return str(output.resolve())


def extract_frames(video_path: str, output_dir: str, fps: float = 1.0, quality: int = 2) -> list[str]:
    """Extract video frames as JPEG images at a fixed sampling rate."""
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)

    cmd = [
        "ffmpeg",
        "-i", video_path,
        "-vf", f"fps={fps}",
        "-q:v", str(quality),
        "-y",
        str(out / "frame_%06d.jpg"),
    ]
    logger.info(f"Extracting frames @ {fps} FPS from {Path(video_path).name}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"Frame extraction failed:\n{result.stderr[-400:]}")

    frames = sorted(out.glob("frame_*.jpg"))
    logger.info(f"Extracted {len(frames)} frames")
    return [str(f.resolve()) for f in frames]
