"""
Streamlit Frontend — Automobile Service Report Generator
=========================================================
Upload a vehicle inspection video → monitor progress → download PDF report.
"""
import time
from pathlib import Path

import requests
import streamlit as st

API_URL = "http://127.0.0.1:8000"

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Automobile Service Report",
    page_icon="🚗",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# ── Global CSS ────────────────────────────────────────────────────────────────
st.markdown(
    """
    <style>
    .page-header {
        background: linear-gradient(135deg, #1a3a5c 0%, #2d6a9f 100%);
        color: white;
        padding: 1.6rem 2rem 1.2rem 2rem;
        border-radius: 10px;
        margin-bottom: 1.8rem;
    }
    .page-header h1 { margin: 0; font-size: 1.9rem; }
    .page-header p  { margin: 0.3rem 0 0 0; opacity: 0.85; font-size: 0.95rem; }

    .card {
        background: #f8fafc;
        border: 1px solid #e2e8f0;
        border-radius: 8px;
        padding: 1rem 1.2rem;
        margin-bottom: 0.6rem;
    }
    .status-processing { color: #d97706; font-weight: 600; }
    .status-done       { color: #059669; font-weight: 600; }
    .status-error      { color: #dc2626; font-weight: 600; }

    div[data-testid="stDownloadButton"] button {
        background-color: #1a3a5c;
        color: white;
        width: 100%;
        border-radius: 6px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ── Page header ───────────────────────────────────────────────────────────────
st.markdown(
    """
    <div class="page-header">
        <h1>🚗 Automobile Service Report Generator</h1>
        <p>Upload a vehicle inspection video to generate a professional PDF damage assessment report powered by GPT-4o Vision + Groq AI</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# ── Session state ─────────────────────────────────────────────────────────────
if "report_id"   not in st.session_state: st.session_state.report_id   = None
if "report_name" not in st.session_state: st.session_state.report_name = None

# ── Layout: two equal columns ─────────────────────────────────────────────────
col_upload, col_reports = st.columns([1, 1], gap="large")

# ══════════════════════════════════════════════════════════════════════════════
# LEFT COLUMN — Upload & Status
# ══════════════════════════════════════════════════════════════════════════════
with col_upload:
    st.subheader("📤 Upload Vehicle Inspection Video")

    uploaded = st.file_uploader(
        "Select video file",
        type=["mp4", "mov", "avi", "mkv", "webm"],
        label_visibility="collapsed",
    )

    if uploaded:
        size_mb = len(uploaded.getvalue()) / (1024 * 1024)
        st.info(f"**{uploaded.name}** — {size_mb:.1f} MB")

        if st.button("🔍 Generate Service Report", type="primary", use_container_width=True):
            with st.spinner("Uploading to processing server..."):
                try:
                    resp = requests.post(
                        f"{API_URL}/reports/generate",
                        files={"file": (uploaded.name, uploaded.getvalue(), "video/mp4")},
                        timeout=60,
                    )
                    if resp.status_code in (200, 202):
                        data = resp.json()
                        st.session_state.report_id   = data["report_id"]
                        st.session_state.report_name = data["video_name"]
                        st.success(f"✅ Uploaded successfully! Processing started.")
                        st.rerun()
                    else:
                        st.error(f"Upload failed ({resp.status_code}): {resp.text}")
                except requests.ConnectionError:
                    st.error("❌ Cannot connect to backend. Make sure the API server is running on port 8000.")
                except Exception as exc:
                    st.error(f"Error: {exc}")

    # ── Status tracking ───────────────────────────────────────────────────────
    if st.session_state.report_id:
        st.divider()
        st.subheader("⏳ Processing Status")

        report_id   = st.session_state.report_id
        report_name = st.session_state.report_name

        try:
            r = requests.get(f"{API_URL}/reports/{report_id}/status", timeout=10)

            if r.status_code == 200:
                data    = r.json()
                status  = data.get("status", "unknown")
                message = data.get("message", "")

                if status == "processing":
                    st.warning(f"⏳ **Processing...** — {message}")
                    st.caption("Whisper transcription → GPT-4o frame analysis → Groq report generation → PDF render")

                    col_a, col_b = st.columns(2)
                    with col_a:
                        if st.button("🔄 Refresh", use_container_width=True):
                            st.rerun()
                    with col_b:
                        if st.button("❌ Cancel / New Upload", use_container_width=True):
                            st.session_state.report_id   = None
                            st.session_state.report_name = None
                            st.rerun()

                elif status == "done":
                    st.success("✅ **Report is ready!**")
                    st.caption(f"Generated for: **{report_name}**")

                    dl = requests.get(f"{API_URL}/reports/{report_id}/download", timeout=30)
                    if dl.status_code == 200:
                        safe = report_name.rsplit(".", 1)[0][:40]
                        st.download_button(
                            label="📄 Download Service Report (PDF)",
                            data=dl.content,
                            file_name=f"service_report_{safe}.pdf",
                            mime="application/pdf",
                            type="primary",
                            use_container_width=True,
                        )
                    else:
                        st.error("Could not fetch PDF for download.")

                    if st.button("📤 Upload Another Video", use_container_width=True):
                        st.session_state.report_id   = None
                        st.session_state.report_name = None
                        st.rerun()

                elif status == "error":
                    st.error(f"❌ **Processing failed:** {message}")
                    if st.button("🔄 Try Again", use_container_width=True):
                        st.session_state.report_id   = None
                        st.session_state.report_name = None
                        st.rerun()
            else:
                st.warning(f"Status check failed: HTTP {r.status_code}")

        except requests.ConnectionError:
            st.error("Backend not reachable.")
        except Exception as exc:
            st.error(f"Status error: {exc}")

    # ── Pipeline info ─────────────────────────────────────────────────────────
    st.divider()
    with st.expander("ℹ️ How it works", expanded=False):
        st.markdown(
            """
            **Processing Pipeline:**

            1. 📹 **Video Upload** — saved to backend server
            2. 🔊 **Audio Extraction** → Whisper ASR transcription (OpenAI)
            3. 🖼️ **Frame Extraction** → GPT-4o Vision analysis of all frames
            4. 🤖 **Report Generation** → LangChain + Groq Llama 3.3 70B
            5. 📄 **PDF Render** → Professional service report with fixed styling

            **Typical processing time:** 1–5 minutes depending on video length

            **AI Stack:**
            - Vision analysis: `gpt-4o`
            - Speech-to-text: `whisper-1`
            - Report generation: `llama-3.3-70b-versatile` via Groq
            """
        )


# ══════════════════════════════════════════════════════════════════════════════
# RIGHT COLUMN — Reports List
# ══════════════════════════════════════════════════════════════════════════════
with col_reports:
    header_c1, header_c2 = st.columns([3, 1])
    with header_c1:
        st.subheader("📋 Generated Reports")
    with header_c2:
        if st.button("🔄 Refresh", key="refresh_list", use_container_width=True):
            st.rerun()

    try:
        r = requests.get(f"{API_URL}/reports", timeout=10)

        if r.status_code == 200:
            reports = r.json()

            if not reports:
                st.info("No reports yet. Upload a video to get started.")
            else:
                for report in reports:
                    rid     = report["report_id"]
                    name    = report.get("video_name", "Unknown")[:50]
                    status  = report.get("status", "unknown")
                    message = report.get("message", "")
                    created = report.get("created_at", "")[:10]

                    icon = {"processing": "⏳", "done": "✅", "error": "❌"}.get(status, "❓")

                    with st.expander(f"{icon} {name}  |  {created}"):
                        st.markdown(f"**Status:** `{status}`")
                        if message:
                            st.markdown(f"**Info:** {message}")
                        st.caption(f"ID: `{rid}`")

                        if status == "done":
                            dl_r = requests.get(
                                f"{API_URL}/reports/{rid}/download", timeout=30
                            )
                            if dl_r.status_code == 200:
                                safe = name.rsplit(".", 1)[0][:40]
                                st.download_button(
                                    "📄 Download PDF",
                                    data=dl_r.content,
                                    file_name=f"service_report_{safe}.pdf",
                                    mime="application/pdf",
                                    key=f"dl_{rid}",
                                )

                        elif status == "processing":
                            if st.button(
                                "🔄 Load into status panel",
                                key=f"load_{rid}",
                                use_container_width=True,
                            ):
                                st.session_state.report_id   = rid
                                st.session_state.report_name = name
                                st.rerun()

                        c1, c2 = st.columns(2)
                        with c2:
                            if st.button("🗑️ Delete", key=f"del_{rid}", use_container_width=True):
                                requests.delete(f"{API_URL}/reports/{rid}", timeout=10)
                                if st.session_state.report_id == rid:
                                    st.session_state.report_id   = None
                                    st.session_state.report_name = None
                                st.rerun()
        else:
            st.error(f"Could not load reports (HTTP {r.status_code})")

    except requests.ConnectionError:
        st.warning("⚠️ Backend not running. Start the API server first.")
        st.code("python -m uvicorn api:app --port 8000", language="bash")
    except Exception as exc:
        st.error(f"Error: {exc}")
