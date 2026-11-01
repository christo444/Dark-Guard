# 🛡️ Dark-Guard: Multimodal Real-Time Dark Pattern Detection System

[![FastAPI](https://img.shields.io/badge/Backend-FastAPI-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Manifest V3](https://img.shields.io/badge/Extension-Chrome%20MV3-4285F4?logo=googlechrome&logoColor=white)](https://developer.chrome.com/docs/extensions/mv3/intro/)
[![PyTorch](https://img.shields.io/badge/ML-PyTorch%20%7C%20Transformers-EE4C2C?logo=pytorch&logoColor=white)](https://pytorch.org/)
[![EasyOCR](https://img.shields.io/badge/CV-EasyOCR-blue)](https://github.com/JaidedAI/EasyOCR)
[![SQLite](https://img.shields.io/badge/Database-SQLite-003B57?logo=sqlite&logoColor=white)](https://www.sqlite.org/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

**Dark-Guard** is an end-to-end multimodal artificial intelligence system designed to detect, classify, and visually neutralize deceptive user interface tactics (**dark patterns**) across modern e-commerce platforms in real time.

Combining a **Manifest V3 browser extension**, a fine-tuned **RoBERTa-large transformer**, an **EasyOCR computer vision pipeline**, and a **temporal behavioral verifier**, Dark-Guard audits DOM text, promotional image banners, and artificial countdown timers with sub-150ms streaming latency.

---

## 📑 Table of Contents
- [Key Features](#-key-features)
- [System Architecture](#-system-architecture)
- [Dark Pattern Taxonomy](#-dark-pattern-taxonomy)
- [Repository Structure](#-repository-structure)
- [Installation & Setup](#-installation--setup)
- [Usage & Workflow](#-usage--workflow)
- [Testing & Quality Assurance](#-testing--quality-assurance)
- [API Reference](#-api-reference)
- [Human-in-the-Loop & Active Learning](#-human-in-the-loop--active-learning)

---

## ✨ Key Features

* **🧠 Deep Semantic Understanding (RoBERTa-large)**: Fine-tuned 8-class transformer architecture achieving **97.65% cross-validation accuracy** and **97.54% F1-score**, resolving subtle contextual nuances like confirmshaming, sneak-into-basket add-ons, and hidden cancellation policies.
* **🖼️ Multimodal Banner OCR (EasyOCR)**: Inspects graphical ribbons, promotional popups, and coupon overlays using computer vision to extract embedded deceptive text and map bounding box warning highlights.
* **⏱️ Behavioral Countdown Verifier**: Mathematically verifies countdown clocks against real wall-clock elapsed time, detecting artificial resetting on reload, looping scripts, and phantom urgency timers.
* **⚡ Progressive Top-to-Bottom Streaming**: Micro-batch priority queue (`MICRO_BATCH_SIZE = 6`) sorts items by vertical scroll offset, streaming visual highlights to the user in ~120ms without UI freezing or lag.
* **🛡️ Two-Tier Heuristic Safety Net**: Hybrid client-side pre-filtering and server-side semantic overrides eliminate false positives on standard navigation bars, menu buttons, and legitimate stock indicators (`"In stock and ready to ship"`).
* **📊 Human-in-the-Loop Audit Dashboard**: Interactive web dashboard at `/dashboard` featuring live audit logs, one-click false positive flagging, and instant dataset export for continuous retraining.

---

## 🏛️ System Architecture

Dark-Guard operates across four decoupled layers:

```
┌────────────────────────────────────────────────────────────────────────┐
│                        TARGET E-COMMERCE WEBPAGE                       │
│             (Live DOM Text • Image Banners • Countdown Timers)          │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│                   CHROME EXTENSION (MANIFEST V3)                       │
│  ├── content.js: Viewport IntersectionObserver & Micro-Batch Queue    │
│  ├── Trivial Nav & Single-Word Filter (drops ~70% noise in 0.01ms)     │
│  ├── Smart Banner CV Filter (aspect ratio & promo keywords)            │
│  ├── background.js: Service Worker CORS proxy & badge state manager   │
│  └── popup.js / popup.html: Trust score meter & category feed          │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ HTTP POST (JSON / Base64)
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│             BACKEND INFERENCE ORCHESTRATOR (FastAPI :8000)             │
│  ├── /predict: Batched RoBERTa semantic text inference                 │
│  ├── /predict-images: EasyOCR text extraction & bounding box mapping  │
│  ├── /verify-countdown: Temporal drift & reload verification engine    │
│  ├── /dashboard: Interactive human review & audit portal               │
│  └── /database/*: SQLite persistent logging & training dataset export  │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│                 IN-PAGE VISUAL HIGHLIGHTING & WARNINGS                 │
│   • Pulsing text highlights with confidence tooltips                   │
│   • Bounding-box banner warning badges                                 │
│   • Fake countdown warning overlays                                    │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 🏷️ Dark Pattern Taxonomy

Dark-Guard classifies interfaces into an **8-class taxonomy**:

| Category | Description | Real-World Example |
| :--- | :--- | :--- |
| **Urgency** | Fabricating temporal pressure to force hasty purchases. | *"Sale ends in 05:00 minutes! Don't miss out!"* |
| **Scarcity** | False claims of limited inventory or high demand. | *"Only 2 items left in stock — order now!"* |
| **Social Proof** | Fabricated or simulated peer activities and popularity cues. | *"54 people bought this in the last hour."* |
| **Misdirection** | Visual asymmetry, confusing wording, or confirmshaming. | *"No thanks, I prefer paying full price."* |
| **Sneaking** | Adding hidden fees or unrequested cart items without consent. | Automatic $4.99 shipping protection pre-selected. |
| **Forced Action** | Mandating personal disclosures or subscriptions to complete tasks. | Requiring account creation just to check price. |
| **Obstruction** | Making cancellation or opt-out deliberately convoluted. | Hiding cancellation under multi-step hidden menus. |
| **Not Dark Pattern** | Legitimate, transparent e-commerce information. | *"Free standard shipping on orders over $50."* |

---

## 📁 Repository Structure

```
Dark-Guard/
├── Extension/                      # Chrome Extension (Manifest V3)
│   ├── manifest.json               # Extension configuration & permissions
│   ├── background.js               # Service worker (API gateway & badge counter)
│   ├── content.js                  # DOM scraper, streaming queue & highlighter
│   ├── styles.css                  # Warning badges, glows, and tooltip styles
│   ├── popup.html                  # Extension popup user interface
│   ├── popup.css                   # Dark-mode dashboard styling
│   └── popup.js                    # Tab communication & trust score logic
│
├── backend/                        # FastAPI Inference Microservice
│   ├── main.py                     # App routing, REST endpoints & HTML dashboard
│   ├── requirements.txt            # Python dependencies (torch, transformers, etc.)
│   ├── models/
│   │   ├── bert_model.py           # Fine-tuned RoBERTa transformer wrapper
│   │   ├── dummy_model.py          # Fallback stub for lightweight unit tests
│   │   └── schemas.py              # Pydantic request/response models
│   └── services/
│       ├── predictor.py            # Inference orchestrator & cache layer
│       ├── ocr_service.py          # EasyOCR image text & coordinate extractor
│       ├── countdown_service.py    # Behavioral temporal countdown analyzer
│       └── db_service.py           # SQLite audit persistence & dataset exporter
│
├── test/                           # Validation Testbeds & Verification Suites
│   ├── mock-store/                 # Vite + React e-commerce testbed (8 categories)
│   ├── demo_site/                  # Static HTML simulated shopping test site
│   ├── test_final_model.py         # 18-assertion benchmark suite for RoBERTa
│   ├── test_database.py            # Unit tests for SQLite persistence & export
│   ├── test_image_pipeline.py      # EasyOCR integration pipeline tests
│   ├── test_ocr_and_timer.py       # Multimodal end-to-end verification script
│   ├── verify_demo_live.py         # Headless browser connectivity verifier
│   └── print_database.py           # Terminal table viewer for detection history
│
├── .gitignore                      # Git exclusion rules (weights, DB, caches)
└── README.md                       # Master project documentation
```

---

## 🚀 Installation & Setup

### Prerequisites
* **Python 3.9+** (Tested on Python 3.10 – 3.12)
* **Node.js 18+** (Optional, for running the mock store testbed)
* **Google Chrome** (or Chromium-based browser)

---

### Step 1: Clone the Repository
```bash
git clone https://github.com/christo444/Dark-Guard.git
cd Dark-Guard
```

---

### Step 2: Set Up the Backend
1. Create and activate a Python virtual environment:
   ```bash
   # Windows (PowerShell)
   python -m venv venv
   .\venv\Scripts\Activate.ps1

   # Linux / macOS
   python3 -m venv venv
   source venv/bin/activate
   ```

2. Install Python dependencies:
   ```bash
   pip install -r backend/requirements.txt
   ```

3. Ensure model weights are located in:
   ```
   backend/model_weights/darkguard-bert-final/
   ```
   *(Note: Model weight files are excluded from git tracking due to file size limits. Ensure weights and tokenizer config are placed in this folder).*

4. Start the FastAPI backend:
   ```bash
   cd backend
   uvicorn main:app --reload --port 8000
   ```
   The API will be live at `http://localhost:8000` with interactive Swagger docs at `http://localhost:8000/docs`.

---

### Step 3: Install the Chrome Extension
1. Open Google Chrome and navigate to `chrome://extensions/`.
2. Toggle **Developer mode** (top right switch).
3. Click **Load unpacked** (top left).
4. Select the `Extension/` folder from this repository.
5. The **Dark-Guard** shield icon will appear in your Chrome toolbar.

---

### Step 4: (Optional) Run the Test Store
To test detections against controlled, pre-configured dark patterns:
```bash
cd test/mock-store
npm install
npm run dev
```
Open `http://localhost:5173` in Chrome to observe live in-page detections across e-commerce, subscription, and booking views.

---

## 💻 Usage & Workflow

1. **Browse Any Shopping Site**: Visit any shopping website (e.g., Temu, Amazon, or the local test store).
2. **Instant Visual Alerts**:
   * Deceptive text snippets are outlined with red pulsing highlights. Hovering over a highlight displays a tooltip detailing the tactic and confidence score.
   * Manipulative image banners display a floating red warning badge (`⚠️ Warning: Social Proof in image`).
   * Fake countdown clocks display a floating timer warning (`⚠️ Fake Countdown`).
3. **Popup Overview**: Click the Dark-Guard extension icon in the toolbar to inspect:
   * **Page Status**: Clean vs. Threats Detected.
   * **Category Breakdown**: Quantity of Scarcity, Urgency, Misdirection, etc.
   * **Highlight Toggle**: Switch highlights on or off without reloading the page.
   * **Re-Scan Trigger**: Manually initiate an instant re-scan.

---

## 🧪 Testing & Quality Assurance

Dark-Guard includes automated test suites covering all architectural layers:

### 1. Transformer Benchmark Test
Verifies that the RoBERTa model correctly identifies dark patterns and distinguishes them from benign shopping phrases:
```bash
python test/test_final_model.py
```

### 2. SQLite Database & Persistence Test
Tests table creation, audit insertion, review status updates, and dataset exports:
```bash
python test/test_database.py
```

### 3. Pipeline Integration Test
Verifies end-to-end FastAPI endpoint responses, EasyOCR banner parsing, and coordinate mapping:
```bash
python test/test_image_pipeline.py
```

### 4. Terminal Database Inspector
Prints a clean, formatted table of recent live detections stored in the database:
```bash
python test/print_database.py
```
*(Add `--all` to print the entire history: `python test/print_database.py --all`)*

---

## 📡 API Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/predict` | Evaluates a batch of contextual text snippets for dark patterns. |
| `POST` | `/predict-image` | Runs EasyOCR on a single image and classifies extracted text snippets. |
| `POST` | `/predict-images` | Batch processes multiple promotional image banners concurrently. |
| `POST` | `/verify-countdown` | Verifies whether a countdown timer's behavior exhibits artificial manipulation. |
| `GET` | `/dashboard` | Interactive HTML audit dashboard for human-in-the-loop review. |
| `GET` | `/database/stats` | JSON summary statistics of detections by category, source, and review status. |
| `GET` | `/database/export-dataset` | Exports confirmed/corrected records into standard training JSON format. |
| `POST` | `/database/log` | Records positive detections from client extensions into SQLite. |
| `POST` | `/database/detections/{id}/review` | Updates review status (`confirmed` or `false_positive`). |

---

## 🔁 Human-in-the-Loop & Active Learning

Dark-Guard incorporates a self-improving active learning loop:

1. **Automatic Logging**: Every positive detection on live websites is recorded into `backend/darkguard.db` with source context, domain, and timestamp.
2. **Review Dashboard**: Evaluators visit `http://localhost:8000/dashboard` to review real-world findings.
3. **One-Click Audit**:
   * Click **✓ Confirm** to mark genuine dark patterns.
   * Click **❌ Flag FP** to tag false positives with corrected labels.
4. **Export for Retraining**: Calling `GET /database/export-dataset` produces a curated JSON dataset, enabling seamless model fine-tuning cycles on newly discovered real-world deceptive techniques.

---

## 📄 License

This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.

