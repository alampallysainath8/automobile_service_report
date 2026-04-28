# 🚗 Automobile Service Report Generator

**Professional vehicle inspection video → AI-powered damage report (PDF)**

Convert vehicle inspection footage into comprehensive, professionally-formatted damage assessment reports using GPT-4o Vision, OpenAI Whisper, and Groq LLM.

---

## 📋 Table of Contents

1. [Project Overview](#project-overview)
2. [System Architecture](#system-architecture)
3. [Module Breakdown](#module-breakdown)
4. [Installation & Setup](#installation--setup)
5. [API Reference](#api-reference)
6. [Usage Examples](#usage-examples)
7. [Configuration](#configuration)
8. [Troubleshooting](#troubleshooting)

---

## 🎯 Project Overview

### What It Does

1. **Upload** a vehicle inspection video (mp4, mov, avi, mkv, webm)
2. **Extract** frames at 0.5 FPS and audio track separately
3. **Transcribe** audio → text timestamps using OpenAI Whisper
4. **Analyze** each frame for damage using GPT-4o Vision API
5. **Generate** professional service report using Groq (LLaMA 3.3 70B)
6. **Render** PDF with consistent styling, dynamic content

### Tech Stack

| Component | Technology | Purpose |
|-----------|-----------|---------|
| **Video Processing** | FFmpeg + ffprobe | Extract frames & audio |
| **Audio Transcription** | OpenAI Whisper | Speech-to-text with timestamps |
| **Frame Analysis** | GPT-4o Vision API | Damage detection per frame |
| **Report Generation** | Groq LLaMA 3.3 70B | Intelligent damage report writer |
| **PDF Rendering** | ReportLab | Professional document creation |
| **Web Backend** | FastAPI | REST API for processing |
| **Web Frontend** | Streamlit | Upload UI + status monitoring |
| **Agent Framework** | LangChain + LangChain-Groq | LLM orchestration |

---

## 🏗️ System Architecture

### Processing Pipeline Flow

```mermaid
graph TD
    A["📹 User Uploads Video<br/>(mp4/mov/avi/mkv/webm)"] -->|FastAPI POST /reports/generate| B["📁 Save Video<br/>to disk"]
    
    B -->|Background Task| C["🔍 Probe Video Metadata<br/>(ffprobe)"]
    C -->|Duration, FPS, Resolution| D["⚡ Parallel Processing"]
    
    D -->|Thread 1| E["🔊 Extract Audio<br/>(FFmpeg)"]
    D -->|Thread 2| F["🖼️ Extract Frames<br/>(FFmpeg)<br/>0.5 FPS default"]
    
    E -->|WAV 16kHz| G["🎙️ Transcribe Audio<br/>(Whisper API)"]
    F -->|JPEG frames| H["🤖 Analyze Each Frame<br/>(GPT-4o Vision)"]
    
    G -->|Timestamped text| I["📊 Compile Inspection Data<br/>(VideoInspection object)"]
    H -->|Frame descriptions| I
    
    I -->|Structured input| J["🧠 Generate Report<br/>(Groq LLaMA 3.3 70B)"]
    J -->|Report text| K["📄 Render PDF<br/>(ReportLab)"]
    K -->|PDF file| L["✅ Complete<br/>Ready for Download"]
    
    L -->|GET /reports/{id}/download| M["📥 User Downloads PDF"]
```

### Module Dependency Graph

```mermaid
graph LR
    subgraph "Config & Setup"
        CFG["config.py<br/>BaseSettings"]
    end
    
    subgraph "Ingestion Layer"
        VS["ingestion/video_splitter.py<br/>FFmpeg wrapper"]
        VS -->|Uses| FFP["FFmpeg/ffprobe<br/>Binary CLI"]
        VS -->|Uses| FFP2["Pillow<br/>Image handling"]
    end
    
    subgraph "Transcription Layer"
        ASR["transcription/asr.py<br/>Whisper adapter"]
        ASR -->|Uses| WH1["OpenAI Whisper API<br/>or local whisper pkg"]
    end
    
    subgraph "Vision Layer"
        FD["vision/frame_describer.py<br/>GPT-4o Vision client"]
        FD -->|Uses| GPT["OpenAI GPT-4o API<br/>Vision calls"]
    end
    
    subgraph "Report Generation"
        AG["report/agent.py<br/>LangChain agent"]
        PDF["report/pdf_generator.py<br/>ReportLab styling"]
        AG -->|Uses| LC["LangChain +<br/>LangChain-Groq"]
        AG -->|Uses| GRQ["Groq API<br/>LLaMA 3.3 70B"]
        PDF -->|Uses| RL["ReportLab<br/>PDF engine"]
    end
    
    subgraph "Pipeline Orchestrator"
        PL["pipeline/video_pipeline.py<br/>Main workflow"]
        PL -->|Uses| VS
        PL -->|Uses| ASR
        PL -->|Uses| FD
        PL -->|Uses| AG
        PL -->|Uses| PDF
    end
    
    subgraph "API Server"
        API["api.py<br/>FastAPI app"]
        API -->|Uses| PL
    end
    
    subgraph "Frontend"
        UI["frontend/app.py<br/>Streamlit UI"]
        UI -->|Calls| API
    end
    
    CFG -->|Loaded by| VS
    CFG -->|Loaded by| ASR
    CFG -->|Loaded by| FD
    CFG -->|Loaded by| AG
    CFG -->|Loaded by| PDF
    CFG -->|Loaded by| PL
```

---

## 🔧 Module Breakdown

### 1. **config.py** — Configuration Management

**Purpose:** Centralized settings and auto-detection

**Key Features:**
- Pydantic `BaseSettings` with `.env` support
- Auto-detects FFmpeg installation via WinGet path
- Creates data directories on import
- Environment variables override .env defaults

**Modules Used:**
- `pydantic` & `pydantic_settings` — validation & serialization
- `pathlib.Path` — cross-platform path handling
- `os.environ` — FFmpeg PATH injection

**Key Functions:**
```python
settings = Settings()  # Load .env automatically
settings.videos_dir    # Auto-created: ./data/videos
settings.frames_dir    # Auto-created: ./data/frames
settings.audio_dir     # Auto-created: ./data/audio
settings.reports_dir   # Auto-created: ./data/reports
```

**FFmpeg Auto-Detection Logic:**
```
Search: C:\Users\{user}\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_*
Add to os.environ["PATH"]: {found_path}/ffmpeg-8.1-full_build/bin
Result: ffmpeg & ffprobe available in subprocess calls
```

---

### 2. **ingestion/video_splitter.py** — Video Decomposition

**Purpose:** Extract metadata, audio, and frames from video files

**External Binaries:**
- **FFmpeg** — frame extraction, audio conversion
- **ffprobe** — metadata inspection (no conversion)

**Class: VideoMetadata** (Pydantic model)
```
- file_path: str              → Absolute path to input video
- filename: str               → Base filename (e.g., "inspection.mp4")
- duration: float             → Total seconds
- fps: float                  → Frames per second
- width: int, height: int     → Video resolution
- has_audio: bool             → Audio stream present
- audio_sample_rate: int      → Hz (usually 48000)
```

**Key Functions:**

#### `probe_video(path: str | Path) → VideoMetadata`
Uses **ffprobe** (JSON output) to extract:
- Duration from `format.duration`
- FPS from `streams[0].r_frame_rate` (rational parsing)
- Resolution from `streams[0].{width,height}`
- Audio presence & sample rate from stream metadata

**ffprobe Command:**
```bash
ffprobe -v error -print_format json -show_format -show_streams "{video_path}"
```

#### `extract_audio(path, output_path, sample_rate=16000) → str | None`
Uses **FFmpeg** to:
1. Convert video audio to WAV (PCM)
2. Resample to 16 kHz (Whisper requirement)
3. Return path to `.wav` file or `None` if no audio

**FFmpeg Command:**
```bash
ffmpeg -i "{input}" -acodec pcm_s16le -ar 16000 -ac 1 "{output}.wav"
```

**Handles:**
- Missing audio streams (returns `None`)
- Format variations (mp4, mov, avi, mkv, webm)

#### `extract_frames(path, output_dir, fps=0.5, quality=2) → list[str]`
Uses **FFmpeg** to:
1. Extract frames at specified FPS (default 0.5 = 1 frame per 2 seconds)
2. Save as JPEG (quality=2 for small file size)
3. Sort numerically & return list of paths

**FFmpeg Command:**
```bash
ffmpeg -i "{input}" -vf "fps={fps}" -q:v {quality} "{output_dir}/%05d.jpg"
```

**Output:**
- Frame names: `00001.jpg`, `00002.jpg`, etc.
- Timestamp mapping: `frame_number / fps = timestamp_seconds`

---

### 3. **transcription/asr.py** — Audio Transcription

**Purpose:** Convert audio → timestamped text

**Modules Used:**
- `openai.OpenAI` (Whisper API)
- `openai.Audio` (local whisper package)
- Custom deserialization of Whisper output

**Class: TranscriptSegment** (Pydantic model)
```
- start: float        → Segment start (seconds)
- end: float          → Segment end (seconds)
- text: str           → Recognized text
- confidence: float   → 0.0-1.0 (API only)
```

**Class: AudioTranscript**
```
- segments: list[TranscriptSegment]
- .full_text property   → Concatenates all segments
- .timestamped_text property → Formatted: "[0:15] Hello world"
```

**Key Functions:**

#### `_transcribe_api(audio_path, language="en") → AudioTranscript`
Uses **OpenAI Whisper API** with verbose JSON output:

**API Call:**
```python
client.audio.transcriptions.create(
    model="whisper-1",
    file=open(audio_path, "rb"),
    response_format="verbose_json",
    language=language,
)
```

**Deserialization:**
- Parse response JSON
- Extract `segments` array (each has `start`, `end`, `text`)
- Reconstruct `TranscriptSegment` objects
- Calculate confidence (from token probabilities if available)

**Output Example:**
```
Segments:
  [0.0 - 1.5s]   "The front left fender"
  [1.5 - 3.2s]   "shows significant damage"
  [3.2 - 5.1s]   "with paint loss."
```

#### `_transcribe_local(audio_path, model_size="base") → AudioTranscript`
Uses **openai-whisper** package (CPU, offline):

**Model Sizes:** tiny (39M) → base (140M) → small (774M) → medium (1.5G) → large (2.9G)

**Deserialization:**
- Call `whisper.load_model(model_size)` (auto-downloads)
- Run inference on audio file
- Parse result dictionary for segments with timestamps

#### `transcribe(audio_path, model_size=None, language="en") → AudioTranscript`
Smart routing:
- If `WHISPER_MODEL=api` in `.env` → use API
- Otherwise → use local package with specified model size

---

### 4. **vision/frame_describer.py** — Frame Analysis

**Purpose:** Analyze each frame for vehicle damage using GPT-4o

**Modules Used:**
- `openai.OpenAI` with Vision API
- `base64` for image encoding
- `concurrent.futures.ThreadPoolExecutor` for parallelization

**Class: FrameDescription** (Pydantic model)
```
- frame_index: int        → 0-based frame number
- timestamp: float        → Seconds in video
- image_path: str         → Path to original JPEG
- description: str        → GPT-4o's analysis
```

**System Prompt (built into agent):**
```
Role: "You are a certified automobile service reporter and damage assessment specialist"

Task: Analyze the vehicle frame for:
  1. Damage type (dent, crack, scratch, paint loss, rust, etc.)
  2. Location on vehicle (bumper, door, fender, windshield, etc.)
  3. Severity (minor/moderate/severe)
  4. Detailed description (size, extent, affected areas)
  5. Visible paint damage or structural impact

Format: Structured paragraphs, ready for PDF report
```

**Key Functions:**

#### `_describe_one(frame_path: str, model) → str`
Processes single frame:

1. **Image Encoding:**
   ```python
   with open(frame_path, "rb") as f:
       image_data = base64.standard_b64encode(f.read()).decode("utf-8")
   ```

2. **Vision API Call:**
   ```python
   response = client.messages.create(
       model=model,
       max_tokens=1024,
       messages=[
           {
               "role": "user",
               "content": [
                   {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": image_data}},
                   {"type": "text", "text": SYSTEM_PROMPT},
               ],
           }
       ],
       detail="low",  # Fast analysis, reduces token cost
   )
   ```

3. **Extract text** from response

**Image Encoding Detail:**
- `.jpg` → base64 string (no file I/O overhead)
- Detail level: `"low"` (512x512 max) for speed & cost

#### `describe_frames(frame_paths: list[str], fps: float, model=None, max_concurrent=5) → list[FrameDescription]`
Parallel batch processing:

1. **ThreadPoolExecutor Setup:**
   ```python
   with ThreadPoolExecutor(max_workers=5) as executor:
       futures = {executor.submit(_describe_one, path, model): idx for idx, path in enumerate(frame_paths)}
   ```

2. **Parallel Execution:**
   - Up to 5 frames analyzed simultaneously
   - No rate-limit issues (OpenAI allows concurrent requests)

3. **Results Sorting:**
   - Collect all futures as they complete
   - Sort by original `frame_index`
   - Return ordered list

**Timestamp Calculation:**
```python
timestamp = frame_index / fps  # e.g., frame 10 at 0.5 FPS = 20 seconds
```

---

### 5. **models/schemas.py** — Data Models

**Pydantic models for type safety & validation**

**VideoInspection** (composite model)
```
- video_id: str                          → UUID
- video_name: str                        → Original filename
- duration: float                        → Video length (seconds)
- transcript: AudioTranscript            → Timestamped text
- frame_descriptions: list[FrameDescription]  → Damage per frame
- .inspection_text property → Blends all data into readable format
```

**Inspection Text Blending:**
```
Combines:
1. Transcript: "[0:15] Customer reports front fender damage"
2. Frame descriptions: "[Frame 1 @ 2.5s] Visible dent, 8 inches wide"
3. Chronological order: Timestamped = easy reference
```

**ReportStatus** (API response model)
```
- report_id: str       → UUID
- video_name: str      → Input filename
- status: str          → "processing" | "done" | "error"
- message: str         → Status detail or error message
- created_at: datetime → ISO 8601 timestamp
```

---

### 6. **report/agent.py** — Report Generation

**Purpose:** Use Groq LLM to write professional damage reports

**Modules Used:**
- `langchain` & `langchain_groq` — LLM orchestration
- `langchain.schema` — message types

**LangChain Agent Setup:**
```python
chat = ChatGroq(
    model="llama-3.3-70b-versatile",  # Free tier supports this
    api_key=settings.groq_api_key,
    temperature=0.2,                   # Deterministic output
    max_tokens=2500,                   # Report length limit
)
```

**System Prompt:**
```
You are a certified automobile service reporter and damage assessment specialist.

Your role:
- Understand vehicle damage scenarios
- Assess damage severity and repair priority
- Write professional, actionable reports

Report structure (5 sections):
1. Incident Overview        → What happened, when, where
2. Damage Assessment        → Type, location, severity, extent
3. Recommended Repairs      → Prioritized (URGENT/HIGH/MEDIUM/LOW)
4. Additional Observations  → Related issues, preventive measures
5. Inspector's Notes        → Professional summary, signature line

Tone: Professional, technical, confidence-inspiring for customers & insurers
```

**Function: `generate_report(inspection: VideoInspection) → str`**

1. **Data Preparation:**
   ```python
   user_content = inspection.inspection_text  # Blended transcript + frames
   ```

2. **LangChain Message Creation:**
   ```python
   messages = [
       SystemMessage(content=_SYSTEM_PROMPT),
       HumanMessage(content=user_content),
   ]
   ```

3. **LLM Invocation:**
   ```python
   response = chat.invoke(messages)
   report_text = response.content
   ```

4. **Return:** Raw markdown-formatted report text

**Output Example:**
```
AUTOMOBILE SERVICE INSPECTION REPORT

1. INCIDENT OVERVIEW
   Date: 2024-04-28
   Vehicle: [From inspection data]
   Reported Damage: Collision with parking structure

2. DAMAGE ASSESSMENT
   Primary Location: Front left fender and door panel
   Damage Type: Dent with paint loss, crease damage
   Severity: HIGH
   Details: 8-inch lateral dent, visible structural crease...
```

---

### 7. **report/pdf_generator.py** — PDF Rendering

**Purpose:** Convert report text → styled PDF document

**Modules Used:**
- `reportlab.lib.pagesizes` — A4 page setup
- `reportlab.lib.styles.ParagraphStyle` — Text styling
- `reportlab.platypus.SimpleDocTemplate` — Document container
- `reportlab.platypus.Spacer`, `Paragraph` — Layout elements

**Constant PDF Elements:**

| Element | Value | Purpose |
|---------|-------|---------|
| **Header Background** | `#1a3a5c` (dark blue) | Professional branding |
| **PDF_TITLE** | "AUTOMOBILE SERVICE INSPECTION REPORT" | Main heading |
| **PDF_COMPANY** | "AutoService Pro \| Vehicle Damage Assessment & Repair Guidance" | Subtitle |
| **MARGIN** | 50pt (≈17.6mm) | Page margins |
| **Font** | Helvetica | Readable, professional |

**Dynamic PDF Elements:**

| Element | Source | Updates per Report |
|---------|--------|-------------------|
| **Date** | `datetime.now().strftime("%Y-%m-%d")` | Today's date |
| **Video Name** | `video_name` parameter | Input filename |
| **Report Content** | `report_content` parameter | AI-generated text |

**Style Dictionary:**

```python
styles = {
    "title_style": ParagraphStyle(
        name="Title",
        fontName="Helvetica-Bold",
        fontSize=20,
        textColor=colors.whitesmoke,
        alignment=TA_CENTER,
    ),
    "section_style": ParagraphStyle(
        name="Section",
        fontName="Helvetica-Bold",
        fontSize=13,
        textColor=colors.HexColor("#2d6a9f"),  # Mid-blue
    ),
    "body_style": ParagraphStyle(
        name="Body",
        fontName="Helvetica",
        fontSize=11,
        alignment=TA_JUSTIFY,
    ),
    "bullet_style": ParagraphStyle(
        name="Bullet",
        fontName="Helvetica",
        fontSize=11,
        leftIndent=20,
    ),
}
```

**Content Parsing Algorithm:**

```python
def _smart_parse_content(text, styles):
    """
    Auto-format content based on patterns:
    
    ALL CAPS LINE        → section_style (heading)
    - Bullet line        → bullet_style (list item)
    Key: value           → key-value style (structured info)
    Regular text         → body_style (paragraph)
    """
    result = []
    for line in text.split("\n"):
        if line.isupper() and len(line) > 5:
            result.append(Paragraph(line, styles["section_style"]))
        elif line.startswith("- "):
            result.append(Paragraph(line[2:], styles["bullet_style"]))
        elif ": " in line:
            key, val = line.split(": ", 1)
            result.append(Paragraph(f"<b>{key}:</b> {val}", styles["body_style"]))
        else:
            result.append(Paragraph(line, styles["body_style"]))
    return result
```

**PDF Generation Function:**

```python
def generate_pdf(report_content: str, video_name: str, output_path: str | Path) -> Path:
    """
    1. Create SimpleDocTemplate (A4, margins)
    2. Build story (elements list)
    3. Add header with blue banner
    4. Parse & format report content
    5. Add footer
    6. Build PDF (write to disk)
    7. Return Path object
    """
    output = Path(output_path)
    doc = SimpleDocTemplate(
        str(output),
        pagesize=A4,
        topMargin=MARGIN,
        bottomMargin=MARGIN,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
    )
    
    story = [
        # Header banner
        RectShape(0, 750, 495, 50, fillColor=colors.HexColor("#1a3a5c")),
        Paragraph(PDF_TITLE, title_style),
        Paragraph(PDF_COMPANY, subtitle_style),
        Spacer(1, 12),
        
        # Date & video name
        Paragraph(f"<b>Inspection Date:</b> {datetime.now().date()}", body_style),
        Paragraph(f"<b>Video:</b> {video_name}", body_style),
        Spacer(1, 12),
        
        # Parsed report content
        *_smart_parse_content(report_content, styles),
    ]
    
    doc.build(story)
    return output
```

---

### 8. **pipeline/video_pipeline.py** — Orchestrator

**Purpose:** Coordinate all processing steps

**Function: `process_video(video_id: str, video_path: str | Path) → Path`**

**Steps (with parallelization):**

1. **Probe:**
   ```python
   metadata = probe_video(video_path)  # FFprobe
   ```

2. **Parallel Extract (ThreadPoolExecutor, max_workers=2):**
   ```python
   with ThreadPoolExecutor(max_workers=2) as executor:
       audio_future = executor.submit(extract_audio, video_path, audio_path)
       frames_future = executor.submit(extract_frames, video_path, frames_dir)
       audio_file = audio_future.result()
       frame_paths = frames_future.result()
   ```
   - **Thread 1:** Audio extraction (FFmpeg)
   - **Thread 2:** Frame extraction (FFmpeg, parallelized in FFmpeg itself)
   - **Combined benefit:** 2x speedup vs sequential

3. **Transcribe:**
   ```python
   transcript = transcribe(audio_file, language="en")  # Whisper API
   ```

4. **Describe Frames:**
   ```python
   descriptions = describe_frames(frame_paths, fps=metadata.fps)  # GPT-4o, 5-parallel
   ```

5. **Compile Inspection:**
   ```python
   inspection = VideoInspection(
       video_id=video_id,
       video_name=Path(video_path).name,
       duration=metadata.duration,
       transcript=transcript,
       frame_descriptions=descriptions,
   )
   ```

6. **Generate Report:**
   ```python
   report_text = generate_report(inspection)  # Groq LLaMA 3.3 70B
   ```

7. **Render PDF:**
   ```python
   pdf_path = generate_pdf(report_text, inspection.video_name, output_path)
   return pdf_path
   ```

**Parallelization Benefits:**
- FFmpeg audio + frame extraction: 2x speedup
- GPT-4o frame analysis: 5 frames in parallel = ~80% time reduction
- **Total:** 3–5 minute videos processed in 2–3 minutes

---

### 9. **api.py** — FastAPI Server

**Purpose:** HTTP REST API with background task processing

**Key Endpoints:**

| Method | Endpoint | Status | Purpose |
|--------|----------|--------|---------|
| POST | `/reports/generate` | 202 | Upload video, start background task |
| GET | `/reports/{id}/status` | 200 | Poll processing progress |
| GET | `/reports/{id}/download` | 200 | Download PDF |
| GET | `/reports` | 200 | List all reports |
| DELETE | `/reports/{id}` | 204 | Delete report + files |
| GET | `/health` | 200 | Check API connectivity |

**In-Memory State Management:**
```python
_status: dict[str, ReportStatus]  # Tracks all reports
_report_paths: dict[str, Path]    # Maps report_id → PDF path
```

**Background Task:**
```python
def _run_pipeline(report_id: str, video_path: str) -> None:
    try:
        _status[report_id].status = "processing"
        pdf_path = process_video(report_id, video_path)
        _report_paths[report_id] = pdf_path
        _status[report_id].status = "done"
    except Exception as exc:
        _status[report_id].status = "error"
        _status[report_id].message = str(exc)
```

**CORS Configuration:**
- Allow all origins (`*`)
- Allow all methods & headers
- Enables Streamlit frontend to call API

---

### 10. **frontend/app.py** — Streamlit UI

**Purpose:** User-friendly upload & download interface

**Key Features:**

1. **Upload Section (Left Column):**
   - File uploader (mp4, mov, avi, mkv, webm)
   - "Generate Report" button
   - Live status display (⏳ Processing / ✅ Done / ❌ Error)
   - 3-second polling during processing

2. **Reports List (Right Column):**
   - All completed reports sorted newest first
   - Each report card shows:
     - Date created
     - Status badge
     - Download button (if done)
     - Delete button
     - Expand/collapse for details

3. **Session State Tracking:**
   ```python
   st.session_state.report_id    # Currently selected report
   st.session_state.report_name  # For display
   ```

4. **API Integration:**
   ```python
   POST http://127.0.0.1:8000/reports/generate  # Upload
   GET  http://127.0.0.1:8000/reports/{id}/status  # Poll
   GET  http://127.0.0.1:8000/reports/{id}/download  # Download
   GET  http://127.0.0.1:8000/reports  # List all
   DELETE http://127.0.0.1:8000/reports/{id}  # Delete
   ```

---

## 📦 Installation & Setup

### 1. Prerequisites

- **Python 3.10+**
- **uv** (package manager) — [install](https://docs.astral.sh/uv/)
- **FFmpeg** (auto-detected via WinGet, or set `FFMPEG_BIN_DIR` in `.env`)

### 2. Clone / Extract Project

```bash
cd automobile_service_report
```

### 3. Create Virtual Environment

```bash
uv venv --python 3.10
```

### 4. Install Dependencies

```bash
uv sync
```

### 5. Configure API Keys

Copy `.env.example` to `.env`:

```bash
cp .env.example .env
```

Fill in required keys:

```ini
OPENAI_API_KEY=sk-proj-xxxxxxxxxxxx
GROQ_API_KEY=gsk-xxxxxxxxxxxx
```

Get free API keys:
- **OpenAI:** [platform.openai.com](https://platform.openai.com)
- **Groq:** [console.groq.com](https://console.groq.com)

### 6. Run Services

**Terminal 1 — Backend:**
```bash
.\.venv\Scripts\Activate.ps1
uv run uvicorn api:app --port 8000 --reload
```

**Terminal 2 — Frontend:**
```bash
.\.venv\Scripts\Activate.ps1
uv run streamlit run frontend/app.py
```

**Access:**
- Frontend: `http://localhost:8501`
- API: `http://localhost:8000`
- API Docs: `http://localhost:8000/docs` (Swagger)

---

## 📡 API Reference

### 1. POST `/reports/generate`

**Upload video and start processing**

**Request:**
```bash
curl -X POST "http://localhost:8000/reports/generate" \
  -F "file=@inspection.mp4"
```

**Response (202 Accepted):**
```json
{
  "report_id": "abc123def456",
  "video_name": "inspection.mp4",
  "status": "processing",
  "message": "Queued",
  "created_at": "2024-04-28T10:30:00Z"
}
```

---

### 2. GET `/reports/{report_id}/status`

**Poll processing status**

**Request:**
```bash
curl "http://localhost:8000/reports/abc123def456/status"
```

**Response (200 OK):**
```json
{
  "report_id": "abc123def456",
  "video_name": "inspection.mp4",
  "status": "processing",
  "message": "Analyzing frames with GPT-4o (5/42 complete)",
  "created_at": "2024-04-28T10:30:00Z"
}
```

**Status values:**
- `"processing"` — Still running
- `"done"` — Ready to download
- `"error"` — Failed (see `message` field)

---

### 3. GET `/reports/{report_id}/download`

**Download PDF report**

**Request:**
```bash
curl -o report.pdf "http://localhost:8000/reports/abc123def456/download"
```

**Response:** Binary PDF file with `Content-Type: application/pdf`

---

### 4. GET `/reports`

**List all reports (newest first)**

**Response (200 OK):**
```json
[
  {
    "report_id": "abc123def456",
    "video_name": "inspection.mp4",
    "status": "done",
    "message": "Report ready",
    "created_at": "2024-04-28T10:35:00Z"
  },
  {
    "report_id": "xyz789abc123",
    "video_name": "damage_assessment.mov",
    "status": "processing",
    "message": "Generating report via Groq...",
    "created_at": "2024-04-28T10:30:00Z"
  }
]
```

---

### 5. DELETE `/reports/{report_id}`

**Delete report and cleanup files**

**Request:**
```bash
curl -X DELETE "http://localhost:8000/reports/abc123def456"
```

**Response (204 No Content):**
```
Files deleted:
  - video file
  - extracted frames directory
  - extracted audio file
  - PDF report
```

---

### 6. GET `/health`

**Check API connectivity**

**Response (200 OK):**
```json
{
  "openai": "ok",
  "groq": "ok",
  "groq_model": "llama-3.3-70b-versatile",
  "status": "ok"
}
```

---

## 🎮 Usage Examples

### Example 1: Generate Report via Curl

```bash
# 1. Upload video
RESPONSE=$(curl -X POST "http://localhost:8000/reports/generate" \
  -F "file=@vehicle_inspection.mp4" 2>/dev/null)

REPORT_ID=$(echo $RESPONSE | jq -r '.report_id')
echo "Report ID: $REPORT_ID"

# 2. Poll until done (every 5 seconds)
while true; do
  STATUS=$(curl -s "http://localhost:8000/reports/$REPORT_ID/status")
  STATE=$(echo $STATUS | jq -r '.status')
  
  if [ "$STATE" = "done" ]; then
    echo "✅ Report ready!"
    break
  elif [ "$STATE" = "error" ]; then
    echo "❌ Error: $(echo $STATUS | jq -r '.message')"
    break
  fi
  
  echo "⏳ $(echo $STATUS | jq -r '.message')"
  sleep 5
done

# 3. Download PDF
curl -o "service_report_$REPORT_ID.pdf" \
  "http://localhost:8000/reports/$REPORT_ID/download"

echo "📄 Downloaded: service_report_$REPORT_ID.pdf"
```

### Example 2: Streamlit Frontend

1. Open `http://localhost:8501`
2. Click "📤 Upload Vehicle Inspection Video"
3. Select `.mp4` / `.mov` / `.avi` file
4. Click "🔍 Generate Service Report"
5. Watch status update in real-time
6. Click "📄 Download Service Report (PDF)" when done

### Example 3: Python Integration

```python
import requests
import time

API_URL = "http://localhost:8000"

# Upload video
with open("inspection.mp4", "rb") as f:
    response = requests.post(
        f"{API_URL}/reports/generate",
        files={"file": ("inspection.mp4", f)},
    )

report_id = response.json()["report_id"]
print(f"Processing report {report_id}...")

# Poll until done
while True:
    status = requests.get(f"{API_URL}/reports/{report_id}/status").json()
    
    if status["status"] == "done":
        print("✅ Report complete!")
        break
    elif status["status"] == "error":
        print(f"❌ Error: {status['message']}")
        break
    
    print(f"⏳ {status['message']}")
    time.sleep(3)

# Download PDF
pdf_response = requests.get(f"{API_URL}/reports/{report_id}/download")
with open(f"report_{report_id}.pdf", "wb") as f:
    f.write(pdf_response.content)

print("📄 PDF saved")
```

---

## ⚙️ Configuration

### Environment Variables (`.env`)

```ini
# ── Required ──────────────────────────────────────────────────────
OPENAI_API_KEY=sk-proj-...        # OpenAI API key (Whisper + GPT-4o)
GROQ_API_KEY=gsk-...              # Groq API key (LLaMA 3.3 70B)

# ── Optional ──────────────────────────────────────────────────────
WHISPER_MODEL=api                 # "api" (default) or "base"/"small"/"medium"/"large"
VLM_MODEL=gpt-4o                  # Vision model (auto-detected)
GROQ_MODEL=llama-3.3-70b-versatile  # LLaMA variant

FRAMES_PER_SECOND=0.5             # Frame extraction rate (lower = faster)
DATA_DIR=./data                   # Base directory for temp files

FFMPEG_BIN_DIR=                   # Optional: explicit FFmpeg path
```

### Performance Tuning

| Setting | Impact | Trade-off |
|---------|--------|-----------|
| `FRAMES_PER_SECOND=0.5` | 1 frame per 2 sec | Fewer frames = faster, less detail |
| `FRAMES_PER_SECOND=2.0` | 2 frames per sec | More frames = slower, better coverage |
| Max workers (frame analysis) = 5 | Parallel GPT-4o calls | Adjust if rate-limited |
| Whisper model = `"api"` | Higher quality | Costs money (default) |
| Whisper model = `"base"` | Offline, free | CPU-heavy, slower |

---

## 🐛 Troubleshooting

### FFmpeg Not Found

**Error:**
```
FileNotFoundError: ffmpeg command not found
```

**Solutions:**

1. **Auto-detection worked but not in PATH:**
   - Verify WinGet installation: `Get-Command ffmpeg`
   - If not found, manually add to .env:
   ```ini
   FFMPEG_BIN_DIR=C:\Users\{user}\AppData\Local\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-8.1-full_build\bin
   ```

2. **Manual FFmpeg installation:**
   ```bash
   winget install ffmpeg
   ```

3. **Restart shell after install:**
   ```powershell
   $env:Path = [System.Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [System.Environment]::GetEnvironmentVariable("Path","User")
   ffmpeg -version
   ```

### API Key Errors

**Error:**
```
openai.error.AuthenticationError: Invalid API key
```

**Solution:**
- Verify `.env` file exists in project root
- Check `OPENAI_API_KEY` and `GROQ_API_KEY` are not quoted incorrectly
- Get fresh keys from API dashboards

### Whisper Timeout

**Error:**
```
openai.error.APIError: Timeout waiting for whisper transcription
```

**Solution:**
- Audio file > 25 MB? Switch to local whisper:
  ```ini
  WHISPER_MODEL=base  # or small/medium
  ```
- Long video? FFmpeg audio extraction sometimes stalls — increase timeout in `asr.py`

### PDF Generation Fails

**Error:**
```
reportlab.pdfgen.canvas.PDFDocument error: unsupported operand type
```

**Solution:**
- Ensure `report_content` is a string (not bytes)
- Check `video_name` doesn't contain special characters (`<>&"`)
- If issue persists, verify ReportLab version: `pip show reportlab`

### Out of Memory

**Scenario:** Large video (1+ hour) with 0.5 FPS = 1800+ frames

**Solution:**
- Increase `FRAMES_PER_SECOND` (e.g., `0.25` = 1 frame per 4 seconds)
- Process in smaller chunks
- Allocate more RAM to Streamlit: `streamlit run frontend/app.py --client.maxMessageSize=1024`

---

## 📊 Data Flow Diagram

```mermaid
sequenceDiagram
    actor User
    User->>Streamlit: 1. Upload video
    Streamlit->>FastAPI: POST /reports/generate
    FastAPI->>Disk: 2. Save video
    FastAPI->>User: Return report_id (202)
    FastAPI->>Pipeline: 3. Background task
    
    par Pipeline Steps
        Pipeline->>FFprobe: probe_video()
        FFprobe->>Pipeline: metadata
    and
        Pipeline->>FFmpeg: extract_audio()
        FFmpeg->>Disk: save .wav
    and
        Pipeline->>FFmpeg: extract_frames()
        FFmpeg->>Disk: save JPEG frames
    end
    
    Pipeline->>Whisper: transcribe()
    Whisper->>Pipeline: AudioTranscript
    
    par Vision Analysis
        Pipeline->>GPT4o: describe_frames() (5 parallel)
        GPT4o->>Pipeline: FrameDescription[0]
        GPT4o->>Pipeline: FrameDescription[1]
        GPT4o->>Pipeline: FrameDescription[2]
        GPT4o->>Pipeline: FrameDescription[3]
        GPT4o->>Pipeline: FrameDescription[4]
    end
    
    Pipeline->>Groq: generate_report()
    Groq->>Pipeline: report_text
    
    Pipeline->>ReportLab: generate_pdf()
    ReportLab->>Disk: save .pdf
    
    User->>Streamlit: 4. Poll status
    Streamlit->>FastAPI: GET /reports/{id}/status
    FastAPI->>User: status: "done"
    
    User->>Streamlit: 5. Download PDF
    Streamlit->>FastAPI: GET /reports/{id}/download
    FastAPI->>Disk: read PDF
    FastAPI->>User: PDF binary
```

---

## 📚 References

- **FFmpeg:** [ffmpeg.org](https://ffmpeg.org) — Video processing
- **ffprobe:** [ffprobe docs](https://ffmpeg.org/ffprobe.html) — Metadata extraction
- **OpenAI Whisper:** [openai.com/whisper](https://platform.openai.com/docs/guides/speech-to-text) — Speech-to-text
- **OpenAI Vision API:** [platform.openai.com/vision](https://platform.openai.com/docs/guides/vision) — Image analysis
- **Groq:** [groq.com](https://console.groq.com) — Fast LLM inference
- **LangChain:** [langchain.com](https://python.langchain.com/) — LLM orchestration
- **ReportLab:** [reportlab.com](https://www.reportlab.com/) — PDF generation
- **FastAPI:** [fastapi.tiangolo.com](https://fastapi.tiangolo.com/) — Web framework
- **Streamlit:** [streamlit.io](https://streamlit.io/) — Frontend framework
- **Pydantic:** [docs.pydantic.dev](https://docs.pydantic.dev/) — Data validation

---

## 📞 Support

For issues:
1. Check **Troubleshooting** section above
2. Review **FFmpeg auto-detection** in `config.py`
3. Verify API keys in `.env`
4. Check API health: `http://localhost:8000/health`
5. Review logs in terminal for detailed error messages

---

**Happy inspecting! 🚗**
