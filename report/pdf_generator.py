"""
Report — PDF Generator
========================
Generates a professional PDF automobile service report using ReportLab.

Layout constants (never change):
  - Header:   dark blue banner with title + company name
  - Margins:  50pt on all sides
  - Fonts:    Helvetica family
  - Colors:   DARK_BLUE (#1a3a5c), MID_BLUE (#2d6a9f)

Dynamic per report:
  - Date
  - Video source name
  - Report content body
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

from loguru import logger

# ── PDF Layout Constants ──────────────────────────────────────────────────────
PDF_TITLE    = "AUTOMOBILE SERVICE INSPECTION REPORT"
PDF_COMPANY  = "AutoService Pro  |  Vehicle Damage Assessment & Repair Guidance"
PDF_FOOTER   = "This report is generated from AI-assisted video inspection analysis."
MARGIN       = 50    # points (72pt = 1 inch)

# ── Colour Constants ──────────────────────────────────────────────────────────
_DARK_BLUE   = "#1a3a5c"
_MID_BLUE    = "#2d6a9f"
_LIGHT_BLUE  = "#b0c8e8"
_DARK_GREY   = "#333333"
_MID_GREY    = "#666666"
_LIGHT_GREY  = "#f8fafc"
_RULE_GREY   = "#cccccc"


def generate_pdf(report_content: str, video_name: str, output_path: str | Path) -> Path:
    """
    Build and save the PDF service report.

    Args:
        report_content: Formatted report text from the Groq agent.
        video_name:     Original video filename (for metadata section).
        output_path:    Where to write the PDF file.

    Returns:
        Path to the written PDF.
    """
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.colors import HexColor
    from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
    from reportlab.platypus import (
        SimpleDocTemplate, Paragraph, Spacer,
        HRFlowable, Table, TableStyle,
    )

    output_path = Path(output_path)

    # ── Colours ──
    dark_blue  = HexColor(_DARK_BLUE)
    mid_blue   = HexColor(_MID_BLUE)
    light_blue = HexColor(_LIGHT_BLUE)
    dark_grey  = HexColor(_DARK_GREY)
    mid_grey   = HexColor(_MID_GREY)
    white      = HexColor("#ffffff")

    # ── Document ──
    doc = SimpleDocTemplate(
        str(output_path),
        pagesize=A4,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=MARGIN,
        bottomMargin=MARGIN + 20,
    )

    # ── Paragraph Styles ──
    title_style = ParagraphStyle(
        "ReportTitle", fontSize=18, fontName="Helvetica-Bold",
        textColor=white, alignment=TA_CENTER, spaceAfter=3, leading=22,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle", fontSize=10, fontName="Helvetica",
        textColor=HexColor(_LIGHT_BLUE), alignment=TA_CENTER, spaceAfter=0, leading=12,
    )
    meta_label_style = ParagraphStyle(
        "MetaLabel", fontSize=11, fontName="Helvetica-Bold",
        textColor=dark_grey, spaceAfter=0, leading=13,
    )
    meta_value_style = ParagraphStyle(
        "MetaValue", fontSize=11, fontName="Helvetica",
        textColor=mid_grey, spaceAfter=8, leading=13,
    )
    section_style = ParagraphStyle(
        "Section", fontSize=13, fontName="Helvetica-Bold",
        textColor=mid_blue, spaceBefore=10, spaceAfter=8, leading=16,
    )
    body_style = ParagraphStyle(
        "Body", fontSize=10, fontName="Helvetica",
        textColor=dark_grey, spaceAfter=6, leading=16,
        alignment=TA_JUSTIFY, rightIndent=6,
    )
    bullet_style = ParagraphStyle(
        "Bullet", fontSize=10, fontName="Helvetica",
        textColor=dark_grey, leftIndent=18, spaceAfter=5, leading=14,
    )
    kv_style = ParagraphStyle(
        "KV", fontSize=10, fontName="Helvetica",
        textColor=dark_grey, leftIndent=0, spaceAfter=4, leading=14,
    )
    footer_style = ParagraphStyle(
        "Footer", fontSize=8, fontName="Helvetica-Oblique",
        textColor=HexColor("#999999"), alignment=TA_CENTER, spaceAfter=2,
    )

    today = datetime.now().strftime("%B %d, %Y")
    story = []

    # ── HEADER BANNER (constant layout) ──────────────────────────────────────
    header_data = [
        [Paragraph(PDF_TITLE, title_style)],
        [Paragraph(PDF_COMPANY, subtitle_style)],
    ]
    header_table = Table(header_data, colWidths=[doc.width])
    header_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), dark_blue),
        ("TOPPADDING",    (0, 0), (-1, 0), 20),
        ("BOTTOMPADDING", (0, -1), (-1, -1), 18),
        ("LEFTPADDING",   (0, 0), (-1, -1), 20),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 20),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ]))
    story.append(header_table)
    story.append(Spacer(1, 16))

    # ── REPORT METADATA (dynamic: date + video source) ────────────────────────
    meta_data = [
        [
            Paragraph("<b>Date:</b>", meta_label_style),
            Paragraph(today, meta_value_style),
        ],
        [
            Paragraph("<b>Video Source:</b>", meta_label_style),
            Paragraph(video_name, meta_value_style),
        ],
    ]
    meta_table = Table(meta_data, colWidths=[120, doc.width - 120])
    meta_table.setStyle(TableStyle([
        ("VALIGN",  (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING",    (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("LEFTPADDING",   (0, 0), (-1, -1), 0),
        ("RIGHTPADDING",  (0, 1), (-1, -1), 0),
        ("LINEBELOW", (0, -1), (-1, -1), 2, mid_blue),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 12))

    # ── REPORT CONTENT (dynamic) ──────────────────────────────────────────────
    para_buffer: list[str] = []
    lines = report_content.split("\n")
    i = 0

    def flush_para():
        text = " ".join(para_buffer).strip()
        if text:
            story.append(Paragraph(text, body_style))
            story.append(Spacer(1, 4))
        para_buffer.clear()

    def detect_table(lines: list, start_idx: int) -> tuple[bool, int]:
        """Detect if starting at start_idx is a table (has pipe separators)."""
        if start_idx >= len(lines):
            return False, start_idx
        
        line = lines[start_idx].strip()
        # Table indicators: pipe separator and dashes, or pipe in header
        is_table_line = "|" in line
        return is_table_line, start_idx

    def parse_and_build_table(table_lines: list[str]) -> Table | None:
        """Parse pipe-delimited table and build ReportLab Table."""
        if not table_lines:
            return None
        
        rows = []
        for line in table_lines:
            if "|" not in line:
                continue
            
            # Split by pipe and clean
            cells = [cell.strip() for cell in line.split("|")]
            cells = [c for c in cells if c]  # Remove empty cells
            
            if cells:
                rows.append(cells)
        
        if len(rows) < 2:
            return None
        
        # Header (first row) + body
        header_row = rows[0]
        num_cols = len(header_row)
        
        # Pad all rows to same column count
        padded_rows = []
        for row in rows:
            while len(row) < num_cols:
                row.append("")
            padded_rows.append(row[:num_cols])
        
        # Build table with header styling
        table_data = []
        for idx, row in enumerate(padded_rows):
            if idx == 0:
                # Header row
                table_data.append([Paragraph(f"<b>{cell}</b>", kv_style) for cell in row])
            else:
                table_data.append([Paragraph(cell, body_style) for cell in row])
        
        col_widths = [doc.width / num_cols] * num_cols
        tbl = Table(table_data, colWidths=col_widths)
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), light_blue),
            ("TEXTCOLOR", (0, 0), (-1, 0), dark_blue),
            ("ALIGN", (0, 0), (-1, -1), "LEFT"),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("BOTTOMPADDING", (0, 0), (-1, 0), 8),
            ("TOPPADDING", (0, 0), (-1, 0), 8),
            ("GRID", (0, 0), (-1, -1), 1, HexColor(_RULE_GREY)),
        ]))
        
        return tbl

    while i < len(lines):
        raw_line = lines[i]
        line = raw_line.rstrip()
        stripped = line.strip()
        i += 1

        # Blank line → flush buffered paragraph
        if not stripped:
            flush_para()
            story.append(Spacer(1, 6))
            continue

        # Section heading: ALL CAPS line, or "N. HEADING" pattern
        is_section = (
            stripped.replace(" ", "").replace("-", "").replace("=", "").isupper()
            and len(stripped) > 3
        ) or (
            len(stripped) > 4
            and stripped[0].isdigit()
            and stripped[1] in ".)"
            and stripped[3:].strip().isupper()
        )

        if is_section:
            flush_para()
            story.append(Spacer(1, 8))
            story.append(Paragraph(stripped, section_style))
            story.append(Spacer(1, 6))
            continue

        # Table detection: line with pipes
        is_table, _ = detect_table(lines, i - 1)
        if is_table:
            flush_para()
            # Collect consecutive table lines
            table_lines = [stripped]
            while i < len(lines):
                next_line = lines[i].strip()
                if not next_line or "|" not in next_line:
                    break
                table_lines.append(next_line)
                i += 1
            
            # Try to build and add table
            tbl = parse_and_build_table(table_lines)
            if tbl:
                story.append(tbl)
                story.append(Spacer(1, 10))
            continue

        # Bullet / numbered list items
        is_bullet = stripped.startswith(("-", "*", "•", "◦"))
        is_numbered = (
            len(stripped) > 2
            and stripped[0].isdigit()
            and stripped[1] in ".)"
        )

        if is_bullet:
            flush_para()
            story.append(Spacer(1, 2))
            story.append(Paragraph("• " + stripped.lstrip("-*•◦ "), bullet_style))
            continue

        if is_numbered:
            flush_para()
            story.append(Spacer(1, 2))
            story.append(Paragraph(stripped, bullet_style))
            continue

        # Key: Value pairs (colon within first 30 chars)
        colon_pos = stripped.find(":")
        if 0 < colon_pos < 30:
            flush_para()
            key = stripped[:colon_pos].strip()
            val = stripped[colon_pos + 1:].strip()
            story.append(Spacer(1, 2))
            story.append(Paragraph(f"<b>{key}:</b> {val}", kv_style))
            continue

        # Regular text — buffer for paragraph flow
        para_buffer.append(stripped)

    flush_para()

    # ── FOOTER (constant) ─────────────────────────────────────────────────────
    story.append(Spacer(1, 28))
    story.append(HRFlowable(width="100%", thickness=0.8, color=HexColor(_RULE_GREY), spaceAfter=10))
    story.append(Paragraph(PDF_FOOTER, footer_style))
    story.append(Paragraph(f"Generated on {today}  |  {PDF_COMPANY}", footer_style))

    doc.build(story)
    logger.info(f"PDF written: {output_path}  ({output_path.stat().st_size // 1024} KB)")
    return output_path
