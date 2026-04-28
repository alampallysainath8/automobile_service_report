"""
Vision — Frame Describer
========================
Describes all extracted video frames using GPT-4o Vision.
Runs in parallel with ThreadPoolExecutor.

Each frame is described with a focus on automobile damage assessment —
dents, scratches, rust, broken parts, severity, and location.
"""
from __future__ import annotations

import base64
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from loguru import logger

from config import settings
from models.schemas import FrameDescription

_SYSTEM_PROMPT = (
    "You are an automobile damage assessment specialist analyzing vehicle inspection frames. "
    "For each frame, describe:\n"
    "- Any visible damage (dents, scratches, rust, cracks, broken/missing parts)\n"
    "- Specific location on the vehicle (front bumper, hood, driver door, rear quarter panel, etc.)\n"
    "- Severity of damage (Minor / Moderate / Severe)\n"
    "- Any other relevant observations (fluid leaks, tire wear, paint condition, etc.)\n"
    "Be concise but specific. If no vehicle damage is visible, state what IS visible instead."
)


def _describe_one(frame: FrameDescription, model: str) -> FrameDescription:
    import openai

    try:
        with open(frame.image_path, "rb") as f:
            img_b64 = base64.b64encode(f.read()).decode("utf-8")

        client = openai.OpenAI(api_key=settings.openai_api_key)
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/jpeg;base64,{img_b64}",
                                "detail": "low",
                            },
                        },
                        {"type": "text", "text": "Describe any vehicle damage visible in this frame."},
                    ],
                },
            ],
            max_tokens=200,
        )
        frame.description = resp.choices[0].message.content.strip()
    except Exception as e:
        logger.error(f"Frame description failed [{frame.image_path}]: {e}")
        frame.description = "Frame description unavailable."
    return frame


def describe_frames(
    frame_paths: list[str],
    fps: float = 1.0,
    model: str | None = None,
    max_concurrent: int = 5,
) -> list[FrameDescription]:
    """
    Describe all frames in parallel using GPT-4o Vision.

    Args:
        frame_paths:    Sorted list of JPEG frame file paths.
        fps:            Frames-per-second used during extraction (for timestamps).
        model:          Override VLM model (default: settings.vlm_model).
        max_concurrent: Number of parallel API calls.

    Returns:
        list[FrameDescription] sorted by frame_index.
    """
    m = model or settings.vlm_model

    frames = [
        FrameDescription(
            frame_index=i,
            timestamp=round(i / fps, 1),
            image_path=path,
        )
        for i, path in enumerate(frame_paths)
    ]

    logger.info(f"Describing {len(frames)} frames with {m} (max_concurrent={max_concurrent}) ...")

    with ThreadPoolExecutor(max_workers=max_concurrent) as executor:
        futures = {executor.submit(_describe_one, frame, m): frame for frame in frames}
        results: list[FrameDescription] = []
        for future in as_completed(futures):
            results.append(future.result())

    results.sort(key=lambda x: x.frame_index)
    described = sum(1 for r in results if r.description and r.description != "Frame description unavailable.")
    logger.info(f"Frame descriptions complete: {described}/{len(results)} succeeded")
    return results
