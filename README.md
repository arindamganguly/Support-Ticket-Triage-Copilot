# Support Ticket Triage Copilot

An AI-assisted support operations MVP built with **Next.js (App Router + TypeScript + Tailwind CSS)** and **FastAPI (Python + Pydantic + SQLAlchemy + PostgreSQL)**. Support agents register and sign in securely, classify incoming customer support tickets into a structured taxonomy, assign urgency and priority scores (`1`–`4`), review grounded reasoning and human-review warnings, draft editable first replies, persist private ticket history in PostgreSQL, and evaluate predictions against 30 synthetic labeled tickets.

> **Important MVP Guardrail:** This application assists human support agents. It does not send replies automatically, issue refunds, or claim that a human has reviewed a ticket.

---

## Features

- **User Authentication (`/register`, `/login`, session & logout)**:
  - Registration with full name, normalized email, and password (minimum 8 characters), stored with **Argon2id** password hashes.
  - Sign-in issuing a signed HS256 JWT stored in an `HttpOnly` cookie (`SameSite=lax`, `Secure` configurable via `COOKIE_SECURE`) plus CSRF protection (`Origin` validation + double-submit `X-CSRF-Token`) and login brute-force rate limiting.
  - Protected frontend routes (`/`, `/history`, `/history/[ticketId]`, `/evaluation`) and protected backend endpoints returning `401 Unauthorized` when unauthenticated.
  - Per-user ticket ownership: users can only list and open their own saved tickets (`403 Forbidden` on cross-user access).
- **Triage Workspace (`/`)**:
  - Paste or edit a support ticket (up to 10,000 characters) with validation and character count.
  - Load any of **30 synthetic sample tickets** from a searchable drawer (with expected labels hidden on the triage result card).
  - Structured triage output: **Topic**, **Urgency**, **Priority Score (1–4)**, **Confidence estimate**, **Classification Reasoning**, **Suggested Next Step**, plus saved **`ticket_id`** and timestamp.
  - **Human Review Required** warning banner for security/privacy signals or low-confidence/ambiguous tickets.
  - **Editable Draft Reply** panel with **Copy reply** confirmation and no automatic send action.
  - **Transparent Demo Fallback**: If no LLM API key is configured or the provider fails/times out, a deterministic fallback runs and is clearly disclosed in the UI.
- **Ticket History (`/history` & `/history/[ticketId]`)**:
  - Automatically persists every successful `POST /api/v1/triage` analysis in PostgreSQL (`tickets` table) associated with the authenticated user.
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
│   ├── alembic/              # Alembic migrations (0001_create_tickets, 0002_add_users_and_ticket_owner)
│   ├── alembic.ini
│   ├── app/
│   │   ├── api/routes/       # health, auth, triage, tickets (samples + history), evaluation
│   │   ├── core/config.py    # environment-based configuration (DATABASE_URL, AUTH_SECRET, cookies)
│   │   ├── core/security.py  # Argon2id hashing, JWT cookies, CSRF, rate limiter, get_current_user
│   │   ├── data/             # 30 synthetic sample & evaluation tickets (JSON)
│   │   ├── db/               # SQLAlchemy declarative base & session management
│   │   ├── models/           # SQLAlchemy ORM models (User, Ticket)
│   │   ├── schemas/          # Pydantic request/response schemas & enums
│   │   ├── services/         # prompt builder, LLM provider, auth, triage, history & evaluation
│   │   └── main.py           # FastAPI app, credentialed CORS, error handlers
│   ├── tests/                # pytest suite
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── app/                  # Next.js App Router pages (/, /login, /register, /history, /history/[ticketId], /evaluation)
│   ├── components/           # UI & auth components (AuthProvider, ProtectedRoute, LoginForm, RegisterForm)
│   ├── lib/                  # credentialed API client, auth helpers, and shared TypeScript types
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
```

Generate a strong `AUTH_SECRET` and update `backend/.env`:

```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

Set `DATABASE_URL` and `AUTH_SECRET` (and optionally `GEMINI_API_KEY`) in `backend/.env`, then run migrations and start the server:

```bash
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

Open `http://localhost:3000` in your browser. Unauthenticated visitors are redirected to `/login`.

---

## API Endpoints

| Method | Endpoint | Auth | Purpose |
|---|---|---|---|
| `GET` | `/api/v1/health` | Public | Check backend health and LLM provider status |
| `POST` | `/api/v1/auth/register` | Public | Create a new user account (`201 Created`) |
| `POST` | `/api/v1/auth/login` | Public | Authenticate and set `HttpOnly` session cookie |
| `POST` | `/api/v1/auth/logout` | Cookie + CSRF | Clear authentication and CSRF cookies |
| `GET` | `/api/v1/auth/me` | Required | Return the current authenticated user (`401` if unauthenticated) |
| `POST` | `/api/v1/triage` | Required | Analyze a ticket, save it for the current user, and return `ticket_id` + `created_at` |
| `GET` | `/api/v1/tickets?page=1&page_size=10` | Required | List saved tickets owned by the current user, newest first |
| `GET` | `/api/v1/tickets/{ticket_id}` | Required | Retrieve one saved ticket owned by the current user (`403` if owned by another user, `404` if missing) |
| `GET` | `/api/v1/tickets/samples` | Required | Return the 30 synthetic sample tickets and expected labels |
| `GET` | `/api/v1/evaluation/results` | Required | Return the latest evaluation summary or compute on request |
| `POST` | `/api/v1/evaluation/run` | Required | Run evaluation against the 30 labeled synthetic tickets |

---

## Environment Variables

### Backend (`backend/.env`)

| Variable | Default | Description |
|---|---|---|
| `LLM_PROVIDER` | `gemini` | Configured LLM provider (`gemini`) |
| `GEMINI_API_KEY` | *(empty)* | Gemini API key. Leave placeholder/empty to use Demo Fallback Mode |
| `LLM_MODEL` | `gemini-2.5-flash` | Gemini model identifier |
| `FRONTEND_ORIGIN` | `http://localhost:3000` | Exact allowed CORS origin for credentialed requests |
| `LLM_TIMEOUT_SECONDS` | `20` | Request timeout in seconds for LLM calls |
| `DATABASE_URL` | `postgresql+psycopg://postgres:postgres@localhost:5432/support_triage` | PostgreSQL connection string used by FastAPI and Alembic |
| `AUTH_SECRET` | *(required)* | Strong random secret (16+ chars) for signing session JWTs |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `1440` | Session cookie/JWT lifetime in minutes |
| `COOKIE_SECURE` | `false` | Set to `true` over HTTPS in production |
| `COOKIE_SAMESITE` | `lax` | SameSite cookie policy (`lax`, `strict`, or `none`) |

### Frontend (`frontend/.env.local`)

| Variable | Default | Description |
|---|---|---|
| `NEXT_PUBLIC_API_BASE_URL` | `http://localhost:8000` | Base URL of the FastAPI backend |

---

## Demonstrating Authentication & Saved Ticket History

1. Open `http://localhost:3000` — unauthenticated visitors are redirected to `/login`.
2. Click **Create an account** (`/register`), enter a full name, email, and password (8+ chars), and submit.
3. Sign in on `/login`, then verify the header displays your name and a **Logout** button.
4. Submit a ticket in the Triage Workspace (`/`), refresh the browser (session persists), and open **Ticket History** (`/history`) to view your saved ticket.
5. Click **Logout** and confirm revisiting `/`, `/history`, or `/evaluation` redirects back to `/login`.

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
- **Day 2 Scope:** Email OTP verification, password reset, role-based access control, ticket assignment, status workflows, and help-desk integrations are reserved for later roadmap days.
- **In-Memory Rate Limiter:** Login brute-force rate limiting uses process-local memory and is intended for single-instance local/MVP deployments.
