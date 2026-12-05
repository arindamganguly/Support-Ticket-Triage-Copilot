# Support Ticket Triage Copilot

An AI-assisted support operations MVP built with **Next.js (App Router + TypeScript + Tailwind CSS)** and **FastAPI (Python + Pydantic + SQLAlchemy + PostgreSQL)**. It classifies incoming customer support tickets into a structured taxonomy, assigns urgency and priority scores (`1`–`4`), explains its reasoning, flags security/privacy or ambiguous tickets for human review, drafts an editable first reply, persists analyzed tickets in PostgreSQL for review in **Ticket History**, and evaluates predictions against 30 synthetic labeled tickets.

> **Important MVP Guardrail:** This application assists human support agents. It does not send replies automatically, issue refunds, or claim that a human has reviewed a ticket.

---

## Features

- **Triage Workspace (`/`)**:
  - Paste or edit a support ticket (up to 10,000 characters) with validation and character count.
  - Load any of **30 synthetic sample tickets** from a searchable drawer (with expected labels hidden on the triage result card).
  - Structured triage output: **Topic**, **Urgency**, **Priority Score (1–4)**, **Confidence estimate**, **Classification Reasoning**, **Suggested Next Step**, plus saved **`ticket_id`** and timestamp.
  - **Human Review Required** warning banner for security/privacy signals or low-confidence/ambiguous tickets.
  - **Editable Draft Reply** panel with **Copy reply** confirmation and no automatic send action.
  - **Transparent Demo Fallback**: If no LLM API key is configured or the provider fails/times out, a deterministic fallback runs and is clearly disclosed in the UI.
- **Ticket History (`/history` & `/history/[ticketId]`)**:
  - Automatically persists every successful `POST /api/v1/triage` analysis in PostgreSQL (`tickets` table).
  - Paginated newest-first list (`GET /api/v1/tickets?page=1&page_size=10`) with compact ticket previews, topic/urgency badges, provider/fallback indicator, and responsive mobile cards.
  - Detail view (`GET /api/v1/tickets/{ticket_id}`) displays the full original ticket, stored AI result, and editable/copyable draft reply without calling the LLM again.
- **Evaluation Dashboard (`/evaluation`)**:
  - Runs predictions across all 30 synthetic labeled tickets (`POST /api/v1/evaluation/run`).
  - Displays **Topic Accuracy**, **Urgency Accuracy**, **Exact-Match Accuracy**, **Fallback Rate**, and **Per-Ticket Comparisons**.
  - Interactive assumption-based **Estimated Time Saved** calculator (default: `4.0` min manual vs `1.5` min assisted = `2.5` min/ticket).

---

## Project Structure

```text
├── backend/
│   ├── alembic/              # Alembic database migrations (0001_create_tickets_table)
│   ├── alembic.ini
│   ├── app/
│   │   ├── api/routes/       # health, triage, tickets (samples + history), evaluation
│   │   ├── core/config.py    # environment-based configuration (incl. DATABASE_URL)
│   │   ├── data/             # 30 synthetic sample & evaluation tickets (JSON)
│   │   ├── db/               # SQLAlchemy declarative base & session management
│   │   ├── models/           # SQLAlchemy ORM models (Ticket)
│   │   ├── schemas/          # Pydantic request/response schemas & enums
│   │   ├── services/         # prompt builder, LLM provider, triage, history & evaluation
│   │   └── main.py           # FastAPI app, CORS, error handlers
│   ├── tests/                # pytest suite
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── app/                  # Next.js App Router pages (/, /history, /history/[ticketId], /evaluation)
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
- **PostgreSQL 14+** (local service or Docker)
- **Gemini API key** (optional — without it, the backend runs in clearly labeled Demo Fallback Mode)

---

## Local Setup & Run Instructions

### 1. Create the PostgreSQL Database

Start PostgreSQL locally and create the database (example using Homebrew PostgreSQL on macOS):

```bash
brew services start postgresql@16
createdb support_triage
```

*(Adjust the username/password/host in `DATABASE_URL` inside `backend/.env` to match your PostgreSQL role. On macOS Homebrew Postgres, your local OS username is typically used with no password: `postgresql+psycopg://<your_username>@localhost:5432/support_triage`.)*

### 2. Start the Backend (FastAPI) & Run Migrations

```bash
cd backend
python3 -m venv .venv

# macOS / Linux
source .venv/bin/activate

# Windows PowerShell
# .venv\Scripts\Activate.ps1

pip install -r requirements.txt
cp .env.example .env
# Edit backend/.env to set DATABASE_URL (and optionally GEMINI_API_KEY)

alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

- Interactive API docs: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/api/v1/health`

### 3. Start the Frontend (Next.js)

In a second terminal:

```bash
cd frontend
npm install
cp .env.example .env.local
npm run dev
```

Open `http://localhost:3000` in your browser.

---

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/api/v1/health` | Check backend health and LLM provider status (never exposes secrets) |
| `POST` | `/api/v1/triage` | Analyze a ticket, save it to PostgreSQL, and return `ticket_id` + `created_at` |
| `GET` | `/api/v1/tickets?page=1&page_size=10` | List saved tickets ordered newest first with pagination |
| `GET` | `/api/v1/tickets/{ticket_id}` | Retrieve one saved ticket and its stored triage result (`404` if missing) |
| `GET` | `/api/v1/tickets/samples` | Return the 30 synthetic sample tickets and expected labels |
| `GET` | `/api/v1/evaluation/results` | Return the latest evaluation summary or compute on request |
| `POST` | `/api/v1/evaluation/run` | Run evaluation against the 30 labeled synthetic tickets |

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
| `DATABASE_URL` | `postgresql+psycopg://postgres:postgres@localhost:5432/support_triage` | PostgreSQL connection string used by FastAPI and Alembic |

### Frontend (`frontend/.env.local`)

| Variable | Default | Description |
|---|---|---|
| `NEXT_PUBLIC_API_BASE_URL` | `http://localhost:8000` | Base URL of the FastAPI backend |

---

## Demonstrating Saved Ticket History

1. Open `http://localhost:3000`, paste a ticket (or click **Load duplicate-charge demo**), and click **Analyze Ticket**.
2. Notice the saved `ID` and **Saved in History** badge in the result card.
3. Submit a second ticket, then open **Ticket History** in the top navigation bar (`/history`).
4. Confirm both tickets appear in newest-first order, refresh the page to confirm persistence, and click **View** on the first ticket to inspect the stored ticket text, classification, and editable reply draft.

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
- **Single-Workspace MVP:** User authentication, roles, ticket assignment, status editing, and help-desk integrations (e.g., Zendesk/Freshdesk) are not yet implemented.
