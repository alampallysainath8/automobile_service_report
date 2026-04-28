"""
Report — LangChain Agent (Groq)
================================
Uses a LangChain chain with Groq's Llama model to generate a professional
automobile service report from the compiled video inspection data.

Role: Automobile Service Reporter
Input: Audio transcript + GPT-4o frame descriptions
Output: Structured report text (Markdown-style sections)
"""
from __future__ import annotations

from loguru import logger

from config import settings
from models.schemas import VideoInspection

_SYSTEM_PROMPT = """\
You are a certified automobile service reporter and damage assessment specialist.

Your responsibility is to:
1. Receive vehicle inspection data from a video (audio description + visual frame analysis)
2. Thoroughly understand the damage scenario — its type, location, severity, and cause
3. Produce a professional, comprehensive automobile service inspection report

REPORT FORMAT (follow exactly):

VEHICLE INSPECTION REPORT
==========================

1. INCIDENT OVERVIEW
   A concise summary (2-4 sentences) of the overall vehicle condition and primary findings.

2. DAMAGE ASSESSMENT
   For each damaged area identified:
   - Location: [specific panel/part using automotive reference — driver side, passenger side, front, rear, roof, etc.]
   - Type of Damage: [dent / scratch / rust / crack / paint damage / structural damage / broken part]
   - Severity: [Minor / Moderate / Severe]
   - Description: [detailed description of the damage]

3. RECOMMENDED REPAIRS
   Ordered by priority:
   1. [URGENT]  — safety-critical repairs
   2. [HIGH]    — significant structural or cosmetic damage
   3. [MEDIUM]  — moderate cosmetic or functional issues
   4. [LOW]     — minor cosmetic repairs

4. ADDITIONAL OBSERVATIONS
   Any other findings: fluid leaks, tire condition, interior damage, safety concerns, etc.

5. INSPECTOR'S NOTES
   Professional closing summary with any special considerations, estimated repair timeline guidance,
   or recommendations for follow-up inspection.

Use professional automotive terminology. Be specific and factual. Base all findings strictly
on the provided inspection data. Do not invent damage that is not described in the data.\
"""


def generate_report(inspection: VideoInspection) -> str:
    """
    Generate a service report using LangChain with Groq (Llama 3.3 70B).

    Args:
        inspection: Compiled VideoInspection with transcript + frame descriptions.

    Returns:
        Report content as a formatted string.
    """
    from langchain_groq import ChatGroq
    from langchain_core.messages import HumanMessage, SystemMessage
    from datetime import datetime

    today = datetime.now().strftime("%B %d, %Y")

    user_content = (
        f"VIDEO FILE: {inspection.video_name}\n"
        f"INSPECTION DATE: {today}\n"
        f"VEHICLE DURATION ON CAMERA: {inspection.duration:.1f} seconds\n\n"
        f"{inspection.inspection_text}\n\n"
        "Based on the above inspection data, generate a complete professional "
        "automobile service report following the format in your instructions."
    )

    logger.info(f"Generating service report with Groq ({settings.groq_model}) ...")

    llm = ChatGroq(
        model=settings.groq_model,
        api_key=settings.groq_api_key,
        temperature=0.2,
        max_tokens=2500,
    )

    messages = [
        SystemMessage(content=_SYSTEM_PROMPT),
        HumanMessage(content=user_content),
    ]

    response = llm.invoke(messages)
    report_content = response.content.strip()
    logger.info(f"Report generated: {len(report_content)} characters")
    return report_content
