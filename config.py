"""
Central configuration — reads from .env file.
"""
from __future__ import annotations

import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ── API Keys ───────────────────────────────────────────────────────────────
    openai_api_key: str = ""
    groq_api_key: str = ""

    # ── FFmpeg ─────────────────────────────────────────────────────────────────
    # Optional: directory containing ffmpeg.exe / ffprobe.exe
    # Set in .env if ffmpeg is not on PATH (common on Windows WinGet installs)
    ffmpeg_bin_dir: str = ""

    # ── Models ─────────────────────────────────────────────────────────────────
    whisper_model: str = "api"          # "api" or local: tiny/base/small/...
    vlm_model: str = "gpt-4o"           # GPT-4o Vision for frame description
    groq_model: str = "openai/gpt-oss-120b"  # Groq model for report generation

    # ── Ingestion ──────────────────────────────────────────────────────────────
    frames_per_second: float = 0.5      # 0.5 FPS = 1 frame every 2 seconds

    # ── Storage ────────────────────────────────────────────────────────────────
    data_dir: Path = Path("./data")

    @property
    def videos_dir(self) -> Path:
        return self.data_dir / "videos"

    @property
    def frames_dir(self) -> Path:
        return self.data_dir / "frames"

    @property
    def audio_dir(self) -> Path:
        return self.data_dir / "audio"

    @property
    def reports_dir(self) -> Path:
        return self.data_dir / "reports"

    def ensure_dirs(self) -> None:
        for d in [self.videos_dir, self.frames_dir, self.audio_dir, self.reports_dir]:
            d.mkdir(parents=True, exist_ok=True)

    def validate_required(self) -> None:
        if not self.openai_api_key:
            raise ValueError("OPENAI_API_KEY is required in .env")
        if not self.groq_api_key:
            raise ValueError("GROQ_API_KEY is required in .env")


settings = Settings()
settings.ensure_dirs()

# ── Add FFmpeg to PATH if specified ────────────────────────────────────────────
# Also auto-detect the common WinGet install location
_WINGET_FFMPEG = (
    Path.home()
    / "AppData/Local/Microsoft/WinGet/Packages"
    / "Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe"
)
_ffmpeg_candidates = [settings.ffmpeg_bin_dir]
if _WINGET_FFMPEG.exists():
    for candidate in _WINGET_FFMPEG.iterdir():
        bin_path = candidate / "bin"
        if (bin_path / "ffmpeg.exe").exists():
            _ffmpeg_candidates.append(str(bin_path))
            break

for _candidate in _ffmpeg_candidates:
    if _candidate and Path(_candidate).exists():
        os.environ["PATH"] = _candidate + os.pathsep + os.environ.get("PATH", "")
        break
