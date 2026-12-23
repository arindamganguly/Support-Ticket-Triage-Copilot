# Support Ticket Triage Copilot

An AI-assisted support operations MVP built with **Next.js (App Router + TypeScript + Tailwind CSS)** and **FastAPI (Python + Pydantic + SQLAlchemy + PostgreSQL)**. Support agents register and verify their email address with a six-digit OTP, sign in securely, classify incoming customer support tickets into a structured taxonomy, assign urgency and priority scores (`1`–`4`), review grounded reasoning and human-review warnings, draft editable first replies, persist private ticket history in PostgreSQL, and evaluate predictions against 30 synthetic labeled tickets.

> **Important MVP Guardrail:** This application assists human support agents. It does not send replies automatically, issue refunds, or claim that a human has reviewed a ticket.

---

## Features

- **User Authentication & Email OTP Verification (`/register`, `/verify-email`, `/login`)**:
  - Registration creates an unverified account (`is_verified = false`) with **Argon2id** password hashing and emails a cryptographically secure 6-digit OTP (`secrets.randbelow`).
  - OTPs are stored only as keyed **HMAC-SHA256** digests (`OTP_HASH_SECRET`), expire after **10 minutes**, allow at most **5 failed attempts**, and are **single-use** (resending invalidates prior active codes, with a **60-second cooldown** and **5/hour** account limit).
  - Unverified accounts are blocked from signing in (`403 EMAIL_NOT_VERIFIED`) and blocked by backend dependencies from accessing ticket or evaluation APIs.
  - Sign-in issues a signed HS256 JWT stored in an `HttpOnly` cookie (`SameSite=lax`, `Secure` configurable via `COOKIE_SECURE`) with CSRF protection (`Origin` validation + double-submit `X-CSRF-Token`) and login brute-force rate limiting.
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
│   ├── alembic/              # Alembic migrations (0001..0003_add_email_verification_otps)
│   ├── alembic.ini
│   ├── app/
│   │   ├── api/routes/       # health, auth, triage, tickets (samples + history), evaluation
│   │   ├── core/config.py    # environment configuration (DB, AUTH_SECRET, SMTP, OTP)
│   │   ├── core/security.py  # Argon2id, JWT cookies, CSRF, rate limiters, get_current_user
│   │   ├── data/             # 30 synthetic sample & evaluation tickets (JSON)
│   │   ├── db/               # SQLAlchemy declarative base & session management
│   │   ├── models/           # User, Ticket, EmailVerificationOTP
│   │   ├── schemas/          # Pydantic request/response schemas & enums
│   │   ├── services/         # prompt builder, LLM provider, email, OTP, auth, triage, history, evaluation
│   │   └── main.py           # FastAPI app, credentialed CORS, error handlers
│   ├── tests/                # pytest suite
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── app/                  # Next.js App Router pages (/, /login, /register, /verify-email, /history, /evaluation)
│   ├── components/           # UI & auth components (AuthProvider, ProtectedRoute, LoginForm, RegisterForm, VerifyEmailForm)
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
- **SMTP inbox** (for testing real emails locally, e.g. Mailpit on `localhost:1025`, or a provider sandbox SMTP account)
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

Generate separate strong secrets for `AUTH_SECRET` and `OTP_HASH_SECRET` and update `backend/.env`:

```bash
python3 -c "import secrets; print('AUTH_SECRET=' + secrets.token_hex(32)); print('OTP_HASH_SECRET=' + secrets.token_hex(32))"
```

Configure `DATABASE_URL`, `AUTH_SECRET`, `OTP_HASH_SECRET`, and your SMTP settings (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USERNAME`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL`, `SMTP_USE_TLS`) in `backend/.env` (for example using Mailpit locally on `SMTP_HOST=localhost`, `SMTP_PORT=1025`, `SMTP_USE_TLS=false`). Then run migrations and start the server:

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
| `POST` | `/api/v1/auth/register` | Public | Create an unverified account and email a 6-digit OTP (`201 Created`) |
| `POST` | `/api/v1/auth/verify-email` | Public | Verify a 6-digit OTP and mark email verified (`200 OK`, `400`, or `429`) |
| `POST` | `/api/v1/auth/resend-verification-otp` | Public | Re-issue and email a new OTP with 60s cooldown & hourly caps (generic `200 OK`) |
| `POST` | `/api/v1/auth/login` | Public | Authenticate a verified user and set `HttpOnly` session cookie (`403 EMAIL_NOT_VERIFIED` if unverified) |
| `POST` | `/api/v1/auth/logout` | Cookie + CSRF | Clear authentication and CSRF cookies |
| `GET` | `/api/v1/auth/me` | Required (Active & Verified) | Return the current authenticated, verified user (`role` and `is_active` included) |
| `POST` | `/api/v1/triage` | Required (Active & Verified) | Analyze a ticket, save it for the current user, and return `ticket_id` + `created_at` |
| `GET` | `/api/v1/tickets?page=1&page_size=10` | Required (Active & Verified) | List saved tickets owned by the current user, with optional `status` filter |
| `GET` | `/api/v1/tickets/status-counts` | Required (Active & Verified) | Return scoped ticket counts across `open`, `in_progress`, `waiting_for_customer`, `resolved`, and `closed` |
| `GET` | `/api/v1/tickets/{ticket_id}` | Required (Authorized) | Retrieve a saved ticket (`Admin`, assigned `Agent`, or unassigned creator; `403` otherwise) |
| `GET` | `/api/v1/tickets/{ticket_id}/status-history` | Required (Authorized) | Return chronological `ticket_status_history` timeline and permitted next statuses |
| `PATCH` | `/api/v1/tickets/{ticket_id}/status` | Required (Admin or Assigned Agent) | Validate transition (`open`, `in_progress`, `waiting_for_customer`, `resolved`, `closed`) and persist atomic history |
| `GET` | `/api/v1/tickets/samples` | Required (Active & Verified) | Return the 30 synthetic sample tickets and expected labels |
| `GET` | `/api/v1/evaluation/results` | Required (Active & Verified) | Return the latest evaluation summary or compute on request |
| `POST` | `/api/v1/evaluation/run` | Required (Active & Verified) | Run evaluation against the 30 labeled synthetic tickets |
| `GET` | `/api/v1/admin/overview` | Required (Admin) | Return platform user role/status counts and total triaged ticket count |
| `GET` | `/api/v1/admin/users?page=1&page_size=10` | Required (Admin) | List registered accounts with role, verification, and status (`password_hash` omitted) |
| `PATCH` | `/api/v1/admin/users/{user_id}/role` | Required (Admin + CSRF) | Promote/demote user role (`admin` \| `agent`); blocks demoting the last active Admin |
| `PATCH` | `/api/v1/admin/users/{user_id}/status` | Required (Admin + CSRF) | Activate/disable a user; blocks self-disable and disabling the last active Admin |
| `GET` | `/api/v1/admin/tickets?page=1&page_size=10` | Required (Admin) | List tickets across users with `assignment=all\|assigned\|unassigned`, `status`, `urgency`, `assigned_to_id`, and `search` filters |
| `POST` | `/api/v1/admin/tickets/{ticket_id}/assign` | Required (Admin + CSRF) | Atomically assign or reassign an eligible ticket to an active verified Agent and record `ticket_assignment_history` |
| `POST` | `/api/v1/admin/tickets/{ticket_id}/reassign` | Required (Admin + CSRF) | Reassign an open ticket to another active verified Agent (`409 Conflict` if stale concurrency or terminal status) |
| `GET` | `/api/v1/admin/tickets/{ticket_id}/assignments` | Required (Admin) | List assignment history transitions (`from_agent`, `to_agent`, `changed_by`, `changed_at`) |
| `GET` | `/api/v1/admin/agents/workload` | Required (Admin) | Return active verified Agents with SQL-aggregated active workload counts (excluding `resolved`/`closed`) |
| `GET` | `/api/v1/agent/tickets?page=1&page_size=10` | Required (Active & Verified) | List tickets assigned to the signed-in user with `status`, `urgency`, and `search` filters |
| `GET` | `/api/v1/agent/workload` | Required (Active & Verified) | Return the signed-in user's assigned workload counts |

---

## Environment Variables

### Backend (`backend/.env`)

| Variable | Default | Description |
|---|---|---|
| `LLM_PROVIDER` | `gemini` | Configured LLM provider (`gemini`) |
| `GEMINI_API_KEY` | *(empty)* | Gemini API key. Leave placeholder/empty to use Demo Fallback Mode |
| `LLM_MODEL` | `gemini-2.5-flash` | Gemini model identifier |
| `FRONTEND_ORIGIN` | `http://localhost:3000` | Exact allowed CORS origin for credentialed requests |
| `FRONTEND_URL` | `http://localhost:3000` | Frontend base URL |
| `LLM_TIMEOUT_SECONDS` | `20` | Request timeout in seconds for LLM calls |
| `DATABASE_URL` | `postgresql+psycopg://postgres:postgres@localhost:5432/support_triage` | PostgreSQL connection string used by FastAPI and Alembic |
| `AUTH_SECRET` | *(required)* | Strong random secret (16+ chars) for signing session JWTs |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `1440` | Session cookie/JWT lifetime in minutes |
| `COOKIE_SECURE` | `false` | Set to `true` over HTTPS in production |
| `COOKIE_SAMESITE` | `lax` | SameSite cookie policy (`lax`, `strict`, or `none`) |
| `SMTP_HOST` | *(empty)* | SMTP server hostname (e.g., `localhost` for Mailpit or provider host) |
| `SMTP_PORT` | `587` | SMTP port (`587` for STARTTLS, `465` for SSL, `1025` for local Mailpit) |
| `SMTP_USERNAME` | *(empty)* | SMTP login username |
| `SMTP_PASSWORD` | *(empty)* | SMTP login password |
| `SMTP_FROM_EMAIL` | `no-reply@example.com` | Verified sender email address |
| `SMTP_FROM_NAME` | `Support Ticket Triage Copilot` | Sender display name |
| `SMTP_USE_TLS` | `true` | Enable STARTTLS/TLS when connecting to SMTP |
| `OTP_HASH_SECRET` | *(required)* | Separate strong random server secret (16+ chars) for HMAC-SHA256 OTP hashing |
| `OTP_EXPIRY_MINUTES` | `10` | Minutes before an issued OTP expires |
| `OTP_RESEND_COOLDOWN_SECONDS` | `60` | Minimum wait between OTP resend requests |
| `OTP_MAX_ATTEMPTS` | `5` | Maximum failed OTP attempts before invalidation |
| `OTP_MAX_SENDS_PER_HOUR` | `5` | Maximum OTPs issued per account per hour |
| `OTP_RESEND_IP_LIMIT_PER_HOUR` | `20` | Maximum resend requests per client IP per hour |
| `ADMIN_NAME` | *(optional)* | Full name used only by `python -m app.cli.provision_admin --from-env` |
| `ADMIN_EMAIL` | *(optional)* | Email used only by `python -m app.cli.provision_admin --from-env` |
| `ADMIN_PASSWORD` | *(optional)* | Password (8+ chars) used only by `python -m app.cli.provision_admin --from-env` |
| `SLA_CHECKER_ENABLED` | `true` | Enable the FastAPI lifespan background SLA checker loop (`false` disables it) |
| `SLA_CHECKER_INTERVAL_SECONDS` | `60` | Interval in seconds between background SLA escalation scans (5 to 86400) |

### Frontend (`frontend/.env.local`)

| Variable | Default | Description |
|---|---|---|
| `NEXT_PUBLIC_API_BASE_URL` | `http://localhost:8000` | Base URL of the FastAPI backend |

---

## Demonstrating Email OTP Verification & Authentication

1. Open `http://localhost:3000` — unauthenticated visitors are redirected to `/login`.
2. Click **Create an account** (`/register`), enter a full name, email, and password (8+ chars), and submit.
3. The app redirects to `/verify-email` showing your masked email and a 60-second resend countdown.
4. Enter the 6-digit code from your configured sandbox SMTP inbox (or test wrong codes to see validation errors) and submit.
5. After verification succeeds, sign in on `/login`, submit a ticket in the Triage Workspace (`/`), refresh the browser (session persists), and open **Ticket History** (`/history`) to view your saved ticket.
6. Register a second unverified account and attempt to sign in before verifying — confirm `EMAIL_NOT_VERIFIED` blocks access and links to `/verify-email`.

---

## Role-Based Access Control (Admin & Agent Roles)

- **Default Role:** Public registration always assigns `role = "agent"` and `is_active = true` (any client-supplied role or status fields are ignored), and email OTP verification remains mandatory before signing in.
- **Initial Admin Provisioning (CLI Only):** There is no public Admin signup endpoint. After running `alembic upgrade head` (which includes `0004_add_user_role_and_status`), provision or promote the first Admin idempotently from `backend/`:

```bash
cd backend
# Option A: Promote an existing verified active user to Admin
.venv/bin/python -m app.cli.provision_admin --email your-verified-user@example.com

# Option B: Create the initial verified Admin using ADMIN_NAME, ADMIN_EMAIL, ADMIN_PASSWORD
.venv/bin/python -m app.cli.provision_admin --from-env
```

- **Role-Based Routes & Isolation:**
  - **Agents** sign in to `/` (also aliased at `/dashboard`), can view only their own `/history` tickets, and receive `403 Forbidden` on `/api/v1/admin/*` and cross-user `/api/v1/tickets/{ticket_id}` requests.
  - **Admins** sign in to `/admin` (Admin Dashboard), can manage roles and `is_active` status at `/admin/users` (protected against self-disable and demoting/disabling the last active Admin), and can inspect all organization tickets at `/admin/tickets`.
  - **Disabled accounts** (`is_active = false`) are blocked with `403 ACCOUNT_DISABLED` on login and on existing authenticated sessions.

---

## SLA Tracking, Escalations & In-App Notifications (Version 1)

- **Seeded Default SLA Policies (Alembic migration `0007_sla_tracking_notifications`):**
  - `critical`: 15 min first response / 240 min (4h) resolution, 20% warning threshold
  - `high`: 60 min (1h) first response / 480 min (8h) resolution, 20% warning threshold
  - `medium`: 240 min (4h) first response / 1440 min (24h) resolution, 20% warning threshold
  - `low`: 480 min (8h) first response / 4320 min (72h) resolution, 20% warning threshold
- **Policy Scope:** Admins can edit policies at `/admin/sla-settings` (`GET /api/v1/sla/policies`, `PUT /api/v1/sla/policies/{urgency}`). Policy updates apply to **newly created tickets only**; existing tickets retain the deadlines computed at ticket creation.
- **Version 1 Clock Rules:**
  - All SLA deadlines and states (`on_track`, `at_risk`, `met`, `breached`) are calculated on the backend using continuous UTC elapsed time (`waiting_for_customer` does **not** pause SLA clocks in Version 1, and business-hours calendars are not applied).
  - Assigned agents or admins record a first response idempotently via `POST /api/v1/tickets/{ticket_id}/first-response`.
  - Transitioning to `resolved` records `resolved_at` and stops the resolution clock; reopening a `resolved` ticket clears `resolved_at` while retaining the original `resolution_due_at` and preserving prior SLA audit events. `closed` tickets are excluded from active escalations.
- **Notifications & Admin Summary:**
  - Escalation events (`FIRST_RESPONSE_AT_RISK`, `FIRST_RESPONSE_BREACHED`, `RESOLUTION_AT_RISK`, `RESOLUTION_BREACHED`) emit deduplicated in-app alerts via `/api/v1/notifications` (`NotificationBell` in the header + `/notifications` page). Assigned tickets notify active Admins and the assigned active verified Agent; unassigned tickets notify active Admins only.
  - Real database-backed SLA summary counts are exposed via `GET /api/v1/admin/sla/summary` on the Admin Dashboard, and admins can trigger a manual scan via `POST /api/v1/admin/sla/check`.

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

## Multilingual AI Support & Translation (Day 10)

- **Configured Languages ([languages.py](file:///Users/arindamganguly/Desktop/Support-Ticket-Triage-Copilot/backend/app/core/languages.py)):** English (`en`), Hindi (`hi`), Bengali (`bn`), Spanish (`es`), French (`fr`), and German (`de`).
- **Database Migration (`0010_multilingual_ticket_fields`):** Adds `detected_language_code`, `detected_language_name`, and `language_detected_at` to `tickets` without modifying `ticket_text`. On-demand agent translations are returned dynamically without overwriting or duplicating the original customer message.
- **API Endpoints (`/api/v1`):**
  - `GET /api/v1/languages` — lists supported languages and whether a live translation provider (`GEMINI_API_KEY`) is configured.
  - `POST /api/v1/tickets/{ticket_id}/detect-language` — detects/refreshes language metadata with explicit `uncertain` / `supported` indicators (never fabricates confidence).
  - `POST /api/v1/tickets/{ticket_id}/translate` — translates ticket text on demand (`{"target_language": "en"}`) preserving names, IDs, URLs, dates, and monetary values (`503` if no `GEMINI_API_KEY` is configured).
  - `POST /api/v1/tickets/{ticket_id}/ai/knowledge-assist` & `POST /api/v1/triage` — accept optional `reply_language` (defaulting to detected customer language) and `use_knowledge_base`, keeping Day 9 RAG source citations and insufficient-context abstention.
- **Multilingual & Cross-Language RAG Limitations:** Full translation requires `GEMINI_API_KEY` (`LLM_MODEL`). In local fallback mode (`local_lexical_fallback` + no LLM key), Devanagari/Bengali/Latin script detection and localized safe reply acknowledgements work offline, but live translation (`503`) and cross-language lexical KB matching between non-English tickets and English documents require an active LLM/embedding provider key.

---

## Customer Feedback & AI Quality Evaluation (Day 11)

- **Strictly Separated Feedback Channels:**
  - **Customer Satisfaction (CSAT):** One-time public links (`secrets.token_urlsafe(32)`, stored only as keyed HMAC-SHA256 `token_hash` in `ticket_feedback_tokens`) can be generated/regenerated/revoked by Admins or assigned Agents for `resolved` or `closed` tickets (`FEEDBACK_TOKEN_EXPIRY_DAYS=30`). Public `/feedback/{token}` accepts 1–5 star ratings and optional bounded comments (`FEEDBACK_COMMENT_MAX_LENGTH=1000`) without exposing ticket/customer/staff data and is automatically invalidated if the ticket is reopened.
  - **Internal AI Quality Evaluation:** Immutable versioned AI snapshots (`ai_outputs`: `triage_analysis` and `reply_draft`) remain unchanged even when agents edit replies. Staff record `agent_usage` (`used_as_generated`, `edited`, `rejected` + optional 1–5 usefulness), `triage_review` (`category_correct` / `urgency_correct`: `yes`/`no`/`unsure`), and Admin-only 5-dimension `human_quality_review` (`PASS`/`NEEDS_IMPROVEMENT`/`FAIL`) in `ai_output_reviews`.
- **Database Migration (`0011_feedback_ai_quality`):** Creates `ai_outputs`, `ticket_feedback_tokens`, `customer_ticket_feedback`, `ai_output_reviews`, and `ticket_audit_events`, and safely backfills existing `tickets` rows into initial immutable `ai_outputs` snapshots.
- **API Endpoints (`/api/v1`):**
  - `POST /tickets/{ticket_id}/feedback-link`, `GET /tickets/{ticket_id}/feedback`, `DELETE /tickets/{ticket_id}/feedback-link`
  - `GET /public/feedback/{token}`, `POST /public/feedback/{token}` (rate-limited public endpoints)
  - `GET /tickets/{ticket_id}/ai-outputs`, `POST /tickets/{ticket_id}/ai-outputs/{output_id}/usage-review`, `POST /tickets/{ticket_id}/ai-outputs/{output_id}/triage-review`, `POST /tickets/{ticket_id}/ai-outputs/{output_id}/quality-review`, `GET /tickets/{ticket_id}/ai-outputs/{output_id}/reviews`
  - `GET /admin/analytics/feedback-quality`, `GET /agent/analytics/feedback-quality`
- **Documented Metric Formulas & Denominators:**
  - `response_rate` = `responded_opportunity_count / eligible_opportunity_count` (distinct tickets with a generated feedback token in scope that received submitted customer feedback).
  - `acceptance_rate` = `used_as_generated_count / total_reviewed_drafts`; `edit_rate` = `edited_count / total_reviewed_drafts`; `rejection_rate` = `rejected_count / total_reviewed_drafts`.
  - `category_accuracy_rate` = `category_yes_count / (category_yes_count + category_no_count)` and `urgency_accuracy_rate` = `urgency_yes_count / (urgency_yes_count + urgency_no_count)` (excluding `unsure` / missing from accuracy denominator while reporting all counts separately).
  - Targeted Day 11 tests: `cd backend && .venv/bin/pytest tests/test_feedback_ai_quality.py tests/test_feedback_analytics.py -v`

---

## AI Audit Trail, Explainability & Governance (Day 12)

- **Database Migration (`0012_ai_audit_governance`):** Adds `ai_generations` (tracking `STARTED`/`SUCCEEDED`/`FAILED`/`CANCELLED`, real latency `duration_ms`, provider/model/template identifiers, language/RAG flags, safe error codes, and linked `ai_output_id`) and `ai_generation_sources` (recording retrieved `knowledge_document_id`, `document_version`, SHA-256 `content_fingerprint`, `chunk_id`, `retrieval_rank`, and `retrieval_score`), backfilling existing `ai_outputs` rows safely.
- **API Endpoints (`/api/v1`):**
  - `GET /tickets/{ticket_id}/activity` — unified, deduplicated, paginated ticket timeline filterable by `all`, `lifecycle`, `assignment`, `ai`, `sla`, and `feedback`.
  - `GET /tickets/{ticket_id}/ai-generations`, `GET /ai-generations/{generation_id}`, `GET /ai-generations/{generation_id}/sources` — safe evidence DTOs and KB source traceability with ticket-level RBAC and unavailable-source protection after document updates/deletes.
  - `GET /admin/analytics/ai-governance`, `GET /admin/analytics/ai-governance/export`, `GET /agent/analytics/ai-governance` — operational governance aggregates & safe CSV export (no prompts, customer text, replies, secrets, or raw feedback comments).
- **Documented Governance Formulas:**
  - `success_rate` = `succeeded_count / completed_attempts` (`completed_attempts = succeeded_count + failed_count`; `STARTED` and `CANCELLED` excluded from denominator and displayed separately).
  - `failure_rate` = `failed_count / completed_attempts`.
  - `latency` (`average_ms`, `min_ms`, `p50_ms`, `p95_ms`, `max_ms`) — computed across `SUCCEEDED` records with valid recorded `duration_ms`.
  - `rag_usage_share` = `rag_enabled_count / rag_eligible_count` (generations where `rag_enabled` applicability was recorded).
- **Targeted Day 12 tests:** `cd backend && .venv/bin/pytest tests/test_ai_audit_trail.py tests/test_ai_governance.py -v`

---

## Known Limitations

- **Email OTP Scope:** Email OTP confirms access to an email inbox; it does not prove legal identity and is not multi-factor authentication (2FA).
- **SMTP Configuration Required for Live Delivery:** Real email sending requires valid `SMTP_*` settings in `backend/.env` (for example a local Mailpit sandbox or a transactional SMTP provider). Automated backend tests mock the email provider.
- **Synthetic Evaluation Dataset:** The included 30 tickets are synthetic and intended only for MVP demonstration and sanity checking; they are not large or diverse enough to establish production-level accuracy.
- **Estimated Time Saved:** Time-saved calculations rely on user-editable assumptions (`manual_minutes_per_ticket` vs `assisted_minutes_per_ticket`), not empirical time-motion measurements.
- **In-Memory Rate Limiter:** Login and resend IP rate limiters use process-local memory and are intended for single-instance local/MVP deployments.
- **In-Process SLA Checker (Single-Instance Assumption):** The background SLA checker runs inside the FastAPI lifespan loop (controlled by `SLA_CHECKER_ENABLED` and `SLA_CHECKER_INTERVAL_SECONDS`). Multi-worker deployments should run `evaluate_and_escalate_tickets` from a dedicated scheduler or disable duplicate loops, relying on `dedupe_key` unique constraints to prevent duplicate notifications.
- **SLA Notification Channel Scope:** Version 1 delivers deduplicated in-app notifications only (no external email/SMS/webhook SLA alerts) and tracks continuous UTC time without SLA pause during `waiting_for_customer` or business-hours calendars.
