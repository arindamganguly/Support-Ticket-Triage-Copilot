# Support Ticket Triage Copilot

An AI-assisted support operations MVP built with **Next.js (App Router + TypeScript + Tailwind CSS)** and **FastAPI (Python + Pydantic)**. It classifies incoming customer support tickets into a structured taxonomy, assigns urgency and priority scores (`1`–`4`), explains its reasoning, flags security/privacy or ambiguous tickets for human review, drafts an editable first reply, and evaluates predictions against 30 synthetic labeled tickets.

> **Important MVP Guardrail:** This application assists human support agents. It does not send replies automatically, issue refunds, or claim that a human has reviewed a ticket.

---

## Features

- **Triage Workspace (`/`)**:
  - Paste or edit a support ticket (up to 10,000 characters) with validation and character count.
  - Load any of **30 synthetic sample tickets** from a searchable drawer (with expected labels hidden on the triage result card).
  - Structured triage output: **Topic**, **Urgency**, **Priority Score (1–4)**, **Confidence estimate**, **Classification Reasoning**, and **Suggested Next Step**.
  - **Human Review Required** warning banner for security/privacy signals or low-confidence/ambiguous tickets.
  - **Editable Draft Reply** panel with **Copy reply** confirmation and no automatic send action.
  - **Transparent Demo Fallback**: If no LLM API key is configured or the provider fails/times out, a deterministic fallback runs and is clearly disclosed in the UI.
- **Evaluation Dashboard (`/evaluation`)**:
  - Runs predictions across all 30 synthetic labeled tickets (`POST /api/v1/evaluation/run`).
  - Displays **Topic Accuracy**, **Urgency Accuracy**, **Exact-Match Accuracy**, **Fallback Rate**, and **Per-Ticket Comparisons**.
  - Interactive assumption-based **Estimated Time Saved** calculator (default: `4.0` min manual vs `1.5` min assisted = `2.5` min/ticket).

---

## Project Structure

```text
├── backend/
│   ├── app/
│   │   ├── api/routes/       # health, triage, tickets, evaluation endpoints
│   │   ├── core/config.py    # environment-based configuration
│   │   ├── data/             # 30 synthetic sample & evaluation tickets (JSON)
│   │   ├── schemas/          # Pydantic request/response schemas & enums
│   │   ├── services/         # prompt builder, LLM provider, triage & evaluation
│   │   └── main.py           # FastAPI app, CORS, error handlers
│   ├── tests/                # pytest suite
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── app/                  # Next.js App Router pages (/ and /evaluation)
│   ├── components/           # reusable UI components
│   ├── lib/                  # API client and shared TypeScript types
│   ├── package.json
│   └── .env.example
└── README.md
```

---

## Prerequisites

- **Python 3.11+**
- **Node.js LTS** and **npm**
- **Gemini API key** (optional — without it, the backend runs in clearly labeled Demo Fallback Mode)

---

## Local Setup & Run Instructions

### 1. Start the Backend (FastAPI)

```bash
cd backend
python3 -m venv .venv

# macOS / Linux
source .venv/bin/activate

# Windows PowerShell
# .venv\Scripts\Activate.ps1

pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

- Interactive API docs: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/api/v1/health`

### 2. Start the Frontend (Next.js)

In a second terminal:

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

Open `http://localhost:3000` in your browser.

---

## Environment Variables

### Backend (`backend/.env`)

| Variable | Default | Description |
|---|---|---|
| `LLM_PROVIDER` | `gemini` | Configured LLM provider (`gemini`) |
| `GEMINI_API_KEY` | *(empty)* | Gemini API key. Leave placeholder/empty to use Demo Fallback Mode |
| `LLM_MODEL` | `gemini-2.5-flash` | Gemini model identifier |
| `FRONTEND_ORIGIN` | `http://localhost:3000` | Allowed CORS origin for the frontend |
| `LLM_TIMEOUT_SECONDS` | `20` | Request timeout in seconds for LLM calls |

### Frontend (`frontend/.env.local`)

| Variable | Default | Description |
|---|---|---|
| `NEXT_PUBLIC_API_BASE_URL` | `http://localhost:8000` | Base URL of the FastAPI backend |

---

## Running Checks & Tests

### Backend Tests

```bash
cd backend
.venv/bin/pytest -v
```

### Frontend Lint, Typecheck & Production Build

```bash
cd frontend
npm run lint
npm run typecheck
npm run build
```

---

## Known Limitations

- **Synthetic Evaluation Dataset:** The included 30 tickets are synthetic and intended only for MVP demonstration and sanity checking; they are not large or diverse enough to establish production-level accuracy.
- **Estimated Time Saved:** Time-saved calculations rely on user-editable assumptions (`manual_minutes_per_ticket` vs `assisted_minutes_per_ticket`), not empirical time-motion measurements.
- **No Persistence or Integrations:** Triage results and evaluation runs are not persisted to a database, and there is no authentication or help-desk integration (e.g., Zendesk/Freshdesk) in this MVP.
