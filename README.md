# 🤖 Vision RPA — AI Automation Platform

> A cross-platform desktop bot that uses computer vision (template matching) to automate web form filling and data scraping — controlled through a modern web dashboard. **Zero Selenium, zero DOM access.**

---

## 📋 Table of Contents

1. [System Overview](#-1-system-overview)
2. [Prerequisites](#-2-prerequisites)
3. [Installation](#-3-installation)
4. [Getting Started](#-4-getting-started)
5. [Dashboard Guide](#-5-dashboard-guide)
6. [Running an Automation](#-6-running-an-automation---step-by-step)
7. [Demo UI](#-7-demo-ui-portfolio)
8. [Creating New Workflows](#-8-creating-new-workflows)
9. [Creating Template Images](#-9-creating-template-images)
10. [CSV Structure](#-10-csv-structure-inputoutput)
11. [Error Handling & Manual Override](#-11-error-handling--manual-override)
12. [API Reference](#-12-api-reference)
13. [Project Structure](#-13-project-structure)
14. [FAQ](#-14-faq)

---

## 🧠 1. System Overview

### What does it do?

This bot automates actions on **real, installed** web browsers (Chrome, Firefox, Brave, Opera) by:

1. **Capturing the screen** via OS-level APIs.
2. **Finding UI elements** (buttons, inputs, labels) using template matching.
3. **Clicking & Typing** via virtual mouse/keyboard inputs.
4. **Verifying results** by comparing before/after images.
5. **Exporting CSV** containing both input and scraped output data.

### Key Features

- ❌ **NO** Selenium, WebDriver, Playwright, or DOM access.
- ✅ **ONLY** uses: Screen capture + Image recognition + OS Input.
- ✅ Runs natively on **Windows, Linux, and macOS**.
- ✅ Works with **any locally installed browser**.

### Architecture Flow

```
┌─────────────────────────────────────────────────────────────┐
│                    OPERATOR (User)                          │
│                                                             │
│  1. Open Dashboard → Input data (CSV or Manual)             │
│  2. Select Browser + Workflow → Click Start                 │
│  3. Monitor real-time progress → Handle errors manually     │
│  4. Download results CSV                                    │
└─────────────┬───────────────────────────────────────────────┘
              │ REST API + WebSocket
              ▼
┌─────────────────────────────────────────────────────────────┐
│                    BACKEND (Python FastAPI)                 │
│                                                             │
│  ┌──────────┐  ┌───────────┐  ┌──────────┐  ┌───────────┐   │
│  │ Screen   │→ │ OpenCV    │→ │ Action   │→ │ Workflow  │   │
│  │ Capture  │  │ Match     │  │ Engine   │  │ Engine    │   │
│  │ (mss)    │  │ Template  │  │ click,   │  │ step FSM, │   │
│  │          │  │           │  │ type,    │  │ retry,    │   │
│  │          │  │           │  │ verify   │  │ pause     │   │
│  └──────────┘  └───────────┘  └──────────┘  └───────────┘   │
│                                                             │
│  ┌──────────┐  ┌───────────┐  ┌──────────┐                  │
│  │ Browser  │  │ Event     │  │ CSV      │                  │
│  │ Control  │  │ Bus       │  │ Pipeline │                  │
│  │ (open,   │  │ (realtime │  │ (export) │                  │
│  │  focus)  │  │ notify)   │  │          │                  │
│  └──────────┘  └───────────┘  └──────────┘                  │
└─────────────────────────────────────────────────────────────┘
              │
              ▼
┌─────────────────────────────────────────────────────────────┐
│              REAL INSTALLED BROWSER (Chrome/Firefox)        │
│                                                             │
│  Bot sees screen → finds element → clicks → types → verify  │
└─────────────────────────────────────────────────────────────┘
```

---

## 💻 2. Prerequisites

### Required

| Component | Version | Role |
|-----------|---------|------|
| Python | 3.10+ | Backend server |
| Node.js | 18+ | Frontend dashboard |
| npm | 9+ | Package manager |
| Browser | Any | Chrome, Firefox, Brave, Opera |

### Optional (Advanced)

| Component | Used for |
|-----------|----------|
| CUDA GPU | Accelerating YOLO AI detection |
| `xdotool` | Focusing windows on Linux |

---

## 📦 3. Installation

### Step 1: Clone the repository

```bash
git clone <repo-url> Freelance
cd Freelance
```

### Step 2: Set up Backend (Python)

```bash
# Create virtual environment
python -m venv .venv

# Activate (Windows PowerShell)
.\.venv\Scripts\Activate.ps1

# Activate (Linux/Mac)
# source .venv/bin/activate

# Install core dependencies
pip install -r requirements.txt
```

**Advanced AI Installation (optional):**
```bash
pip install -r requirements-ai.txt
```

### Step 3: Set up Frontend (Next.js)

```bash
cd frontend
npm install
cd ..
```

### Step 4: Generate Demo Assets

```bash
python scripts/generate_demo_assets.py
```

This creates 9 template images in `templates/demo-assets/` used for the demo workflow (e.g., `name-label.png`, `submit-button.png`).

---

## 🚀 4. Getting Started

**Open 2 separate terminal windows:**

### Terminal 1 — Backend

```powershell
# Windows
cd Freelance
.\.venv\Scripts\Activate.ps1
python main.py
```

Result:
```
INFO:     Uvicorn running on http://127.0.0.1:8000
```

### Terminal 2 — Frontend

```powershell
cd Freelance/frontend
npm run dev
```

Result:
```
▲ Next.js 16.2.3 (Turbopack)
- Local: http://localhost:3000
```

### Verify Status

| URL | Expected View |
|-----|---------------|
| `http://127.0.0.1:8000` | Backend health check / legacy UI |
| `http://127.0.0.1:8000/demo/form` | Target Demo Form (the bot fills this) |
| `http://localhost:3000` | Main SaaS Dashboard |
| `http://localhost:3000/demo` | Portfolio Demo Animation UI |

---

## 🖥️ 5. Dashboard Guide

Open your browser and navigate to **http://localhost:3000**

### 5.1 Main Interface Overview

```
┌──────┬─────────────────────────────────────────┬──────────────┐
│      │                                         │              │
│  S   │        LIVE SCREEN VIEW                 │   EVENT      │
│  I   │   (Real-time screen stream)             │   TIMELINE   │
│  D   │                                         │              │
│  E   ├────────────────────┬────────────────────┤  (Real-time  │
│  B   │                    │                    │   step       │
│  A   │   METRICS PANEL    │   CONTROL PANEL    │   logs)      │
│  R   │  (Live stats)      │  (Config & Start)  │              │
│      │                    │                    │              │
└──────┴────────────────────┴────────────────────┴──────────────┘
```

### 5.2 Sidebar Navigation

| Icon | Route | Purpose |
|------|-------|---------|
| ⚡ | **Dashboard** | Main control center |
| ▶️ | **Replay** | Review past automation runs |
| 🧪 | **Debug** | Inspect step failures, frames, and AI vision scores |

Under the sidebar:
- 🟢 **Green light** = WebSocket Connected
- 🔴 **Red light** = Backend disconnected

### 5.3 Metrics Panel

| Metric | Meaning |
|--------|---------|
| **Total Inputs** | Total loaded data rows (via CSV or manual entry) |
| **Completed** | Successfully finished runs |
| **Success Rate** | Completion percentage |
| **Failed Steps** | Number of individual steps that failed |
| **Retries** | Auto-retries triggered during the run |
| **Current Step** | The exact action the bot is currently taking |

Status Badges:
- ⚪ **IDLE** — Waiting to start
- 🔵 **RUNNING** — Automation in progress
- 🟢 **DONE** — Finished
- 🟡 **WAIT_MANUAL** — Bot paused, waiting for operator override
- 🔴 **ERROR** — Automation failed

### 5.4 Control Panel

#### A. Configure Run
- **Browser**: Dropdown showing detected local browsers (Chrome, Firefox, etc.)
- **Workflow**: Dropdown listing `.yaml` files from the `workflows/` directory.

#### B. Data Intake
**Option 1: CSV Intake**
- Click "Choose File" → select a `.csv`.
- The CSV must have headers matching the workflow `input_value` bindings.

**Option 2: Manual Input**
- Fill in fields manually (e.g., Name, Email, City) and click "Add Row".

#### C. Actions

| Button | When to use | Action |
|--------|-------------|--------|
| **▶ Start Run** | After loading data | Starts the automation locally |
| **⏸ Pause** | During running | Pauses execution |
| **▶ Resume** | When paused | Resumes execution |
| **⚡ Override** | Error state (`WAIT_MANUAL`) | Instructs the bot to skip to the next step |
| **↓ Download CSV** | After completion | Downloads output report |

### 5.5 Event Timeline

- Provides a live, real-time WebSocket feed of workflow execution events.
- Events are color-coded (🟢 Success, 🔴 Error, 🔵 Active).
- You can click any event block to view the raw JSON payload.

### 5.6 Live Screen View

- Streams the machine's desktop via an MJPEG feed.
- Overlays bounding boxes when the Vision Engine detects elements.

---

## ▶️ 6. Running an Automation - Step-by-Step

### Step 1: Ensure services are running

```
Backend: http://127.0.0.1:8000
Frontend: http://localhost:3000
```

### Step 2: Open Dashboard

Go to `http://localhost:3000`

### Step 3: Setup

- Select **Chrome** (or preferred installed browser).
- Select **`demo_form`** as Workflow.

### Step 4: Load Data

- Under **CSV Intake**, click "Choose File" and select `examples/input/demo_input.csv`.

### Step 5: Start

- Click **"▶ Start Run"**.

### Step 6: Watch the Bot

The bot will strictly perform the following:
1. Open Chrome and navigate to `http://127.0.0.1:8000/demo/form`
2. Search for the `name-label.png` on the screen.
3. Calculate the input box coordinates, move mouse, and click.
4. Type the "Name" value from the CSV via pyAutoGUI.
5. Verify the field visually before moving to "Email" and "City".
6. Locate the `submit-button.png` and click.
7. Verify the `success-badge.png`.
8. Write the scraped result to the output pipeline.
9. Loop.

### Step 7: Handle Errors

If the bot fails to find an element:
- The system state changes to **`WAIT_MANUAL`**.
- The Timeline shows a 🔴 error block.
- **You (the operator)** grab the mouse, complete the action on the browser manully.
- Switch back to the dashboard and press **"⚡ Override"**.
- The bot assumes the step is done and proceeds forward.

### Step 8: Download Result

- Click **"↓ Download CSV"** to get your combined input and scraped output CSV.

---

## 🎬 7. Demo UI (Portfolio)

View at: **http://localhost:3000/demo**

This page is an interactive, animated simulation built to showcase the platform's potential to recruiters or clients.
- It doesn't use the Python backend.
- Highly polished with Framer Motion animations.
- Simulates bot cursor movements, typing delays, and real-time AI logging.

---

## 📝 8. Creating New Workflows

Create a new file in the `workflows/` directory, e.g., `workflows/target_website.yaml`:

```yaml
id: custom_workflow
name: "Custom Website Automation"
description: "Fill a custom SaaS form"
target_url: https://targetwebsite.com/form
output_columns:
  - result_status

steps:
  - id: launch
    action: launch_browser
    timeout: 8

  - id: focus
    action: focus_browser
    timeout: 8

  - id: type_name
    action: type
    template: [custom/name-icon.png]     # Visual anchor to search
    verify_template: [custom/name-filled.png] # Visual check after typing
    input_value: name                    # Maps to CSV column 'name'
    timeout: 8
    threshold: 0.7
    params:
      offset_ratio_x: 1.5                # Clicks to the right of the anchor

  - id: submit
    action: click
    template: [custom/submit.png]
    timeout: 8
```

### Available Actions

| Action | Description | Requires Template? |
|--------|-------------|--------------------|
| `launch_browser` | Opens target_url in local browser | No |
| `focus_browser` | Brings browser window to front | No |
| `wait_for` | Halts execution until image is found | Yes |
| `click` | Locates image and clicks it | Yes |
| `type` | Locates image, clicks nearby, types value | Yes |
| `scroll` | Scrolls the mouse wheel | No |
| `extract_text` | Maps visual badges to text output | Yes |

---

## 📸 9. Creating Template Images

Templates are cropped images the Vision Engine looks for.

1. Zoom to 100% on the target website.
2. Snipping Tool / Screenshot the exact target area (e.g. just the word "Submit").
3. Save as `.png` inside `templates/<workflow-name>/`.

**Best Practices:**
- ✅ Use lossless `.png`.
- ✅ Only crop the unique identifying region (e.g. the icon and text).
- ❌ Do not include the white space around it.
- ❌ Do not capture dynamic animations or hover states.

---

## 📊 10. CSV Structure (Input/Output)

### Input CSV (Operator provides)
```csv
name,email,city
Alice Example,alice@example.com,Bangkok
```
*Headers must match the `input_value` fields in the YAML workflow.*

### Output CSV (Bot generates)
```csv
name,email,city,result_status,error
Alice Example,alice@example.com,Bangkok,success,
```

---

## ⚠️ 11. Error Handling & Manual Override

If an error occurs (e.g., `target_not_found`):

1. The workflow engine will try up to `retry_count`.
2. It captures an error screenshot to `artifacts/`.
3. If failure persists, it enters the **`WAIT_MANUAL`** state.
4. The dashboard is alerted.
5. The operator performs the missing step in the actual browser.
6. The operator clicks **"Override"**.
7. The state changes back to `RUNNING` and execution resumes from the subsequent step.

---

## 🔌 12. API Reference

The FastAPI backend runs on `http://127.0.0.1:8000`.

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/browsers` | List installed browsers |
| GET | `/api/workflows` | List available `.yaml` workflows |
| POST | `/api/upload-csv` | Stream CSV into pipeline |
| POST | `/api/manual-input` | Add manual row to pipeline |
| POST | `/api/start` | Trigger workflow engine |
| POST | `/api/pause` | Pause execution |
| POST | `/api/resume` | Resume execution |
| POST | `/api/manual-override` | Override current error state |
| GET | `/api/output` | Download generated CSV artifacts |
| GET | `/api/metrics` | Fetch real-time run stats |
| WS | `/ws` | Real-time event WebSocket connection |
| GET | `/api/stream` | Multi-part boundary MJPEG stream |

---

## 📂 13. Project Structure

```
Freelance/
├── main.py                    ← Backend entry point
├── requirements.txt           
├── templates/                 ← Reference PNG images for vision matcher
├── workflows/                 ← YAML instructions
├── artifacts/                 ← CSV outputs and error frames
├── traces/                    ← Saved run data for Replay system
├── vision_rpa/                ← Core Python logic
│   ├── vision/                ← OpenCV matching
│   ├── perception/            ← AI providers (YOLO, OCR, Fusion)
│   ├── actions/               ← State machine wrappers (click, type)
│   ├── workflow/              ← Flow orchestrator and retry logic
│   ├── core/                  ← Custom Event Bus and Logger
│   ├── capture/               ← Cross-platform screenshotting / MJPEG
│   └── dashboard/             ← FastAPI App + WebSocket controllers
└── frontend/                  ← Next.js 16 UI
    └── src/app/               ← Pages (Dashboard, Demo)
```

---

## ❓ 14. FAQ

**Q: Do you need a webcam?**  
**A:** No. The system takes screenshots of your computer desktop directly via OS APIs. "Computer Vision" here implies analyzing the pixels on your screen.

**Q: Are there hidden Selenium integrations?**  
**A:** None. The core functionality relies purely on spatial location returned by OpenCV matching and executing Python's OS input APIs (`pyautogui`, `keyboard`) at those exact coordinates.

**Q: Does this work on macOS / Linux?**  
**A:** Yes. The `browser/controller.py` dynamically handles OS-specific focus commands using `osascript` (macOS), `xdotool` (Linux), and `pygetwindow` (Windows). 

**Q: What if the website dramatically redesigns?**  
**A:** The templates will fail. You simply re-crop the buttons into the `templates/` folder. This takes seconds compared to inspecting the DOM to rewrite brittle XPath selectors. Advanced YOLO fallback is also built-in for minor layout shifts.
