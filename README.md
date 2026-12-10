# BriefReady

**BriefReady** converts unstructured, ambiguous client project requests (received via email, Slack, or chat) into structured, evidence-backed, editable project briefs.

Built for freelancers and small product teams, BriefReady strictly separates **what the client explicitly confirmed** (with verbatim evidence quotations), **what is unclear**, and **what important information is missing** — without ever silently inventing requirements or presenting assumptions as facts.

---

## Core Capabilities

- **Evidence-First Requirement Audit**: Classifies every extracted requirement as `Confirmed` (green), `Unclear` (amber), or `Missing` (red) with rule-based verification ensuring every quote exists in the original request.
- **Ambiguous Phrase & Missing Decision Detection**: Flags vague terms (e.g., *"modern"*, *"quickly"*, *"professional"*, *"secure"*) and unanswered project decisions (page counts, budgets, deadlines, hosting, content ownership).
- **Prioritized Client Questions**: Generates High / Medium / Low clarification questions tied directly to unclear or missing items, with one-click copy.
- **Editable 13-Section Project Brief**: Generates a structured brief grounded only in confirmed facts, marking unresolved areas as `To be confirmed` or `Clarification required`.
- **Confirmed Deliverables Checklist**: Interactive checklist tracking only confirmed client deliverables.
- **Multi-Format Exports**: Download formatted **PDF**, **Microsoft Word DOCX**, and structured **JSON**, or copy the complete brief and client questions.
- **Authentication & History**: Email/password registration (Argon2id hashing + JWT), Google OAuth 2.0 sign-in, per-user record isolation, search/filter, and persistent MySQL storage.

---

## Technology Stack

- **Frontend**: Streamlit (multipage SaaS UI, custom CSS, session state, startup DB check in `frontend/app.py`)
- **Backend**: FastAPI, Pydantic v2, SQLAlchemy 2.x, REST API (`backend/main.py`)
- **Database**: MySQL 8.0 (local or Aiven Cloud with TLS/SSL) + PyMySQL + `schema.sql` + Alembic migrations
- **AI**: OpenAI-compatible Inference Providers configured via `.env` (Groq, OpenRouter, or Hugging Face Router with primary + fallback models)
- **Auth**: Argon2id password hashing, JWT bearer tokens, Google OAuth 2.0
- **Exports**: ReportLab (PDF), `python-docx` (DOCX), JSON

---

## What We Do & How We Do It (Using the Tech Stack)

BriefReady turns vague client messages into grounded, auditable project briefs without fabricating scope:

1. **Client Capture & Session Auth (`Streamlit` + `FastAPI` + `Argon2id` / `JWT` / `Google OAuth 2.0`)**
   - Users sign in via email/password (hashed with Argon2id) or Google OAuth 2.0.
   - `Streamlit` sends bearer-authenticated REST calls to `FastAPI`, while `FastAPI` enforces per-user ownership isolation and sliding-window rate limiting on `POST /api/analyses`.
2. **Structured AI Extraction (`httpx` OpenAI-Compatible Client + `Pydantic v2`)**
   - The raw client text is preserved verbatim and isolated inside `<client_request>...</client_request>` tags to guard against prompt injection.
   - The backend calls the configured OpenAI-compatible provider (Groq, OpenRouter, or Hugging Face) requesting JSON matching `AIAnalysisPayload` (`json_schema` mode with automatic fallback to `json_object` and raw JSON extraction, plus retry/fallback model switching).
   - **PRO Plan Note**: If you use a **PRO plan** API key, BriefReady gets better analysis quality, faster results, and more accurate structured extraction compared to rate-limited free tiers.
3. **Rule-Based Evidence Verification (`Python` Post-LLM Pipeline)**
   - `requirement_service.py` verifies every `confirmed` and `unclear` requirement's `evidence_quote` appears verbatim (or whitespace-normalized) in the original client request; any unsupported claim is downgraded to `unclear` with fabricated quotes stripped.
   - `question_service.py` ranks unanswered gaps into `high`, `medium`, and `low` client questions.
   - `brief_service.py` populates the 13-section brief strictly from confirmed facts, keeping unconfirmed areas marked as `To be confirmed`.
4. **Transactional MySQL Persistence (`SQLAlchemy 2.x` + `PyMySQL` + `schema.sql` + `Alembic`)**
   - On startup, both `frontend/app.py` and `backend/main.py` run `initialize_database_from_schema()` against `schema.sql` (`CREATE DATABASE IF NOT EXISTS` and `CREATE TABLE IF NOT EXISTS` for all 6 tables: `users`, `analyses`, `requirements`, `client_questions`, `deliverables`, `project_briefs`), with automatic TLS/SSL support for Aiven Cloud MySQL.
   - Every analysis, its requirements, questions, deliverables checklist, and editable brief are committed atomically in a single SQLAlchemy transaction.
5. **Interactive Editing & Exports (`ReportLab` + `python-docx` + `JSON`)**
   - Freelancers edit all 13 brief sections, toggle confirmed deliverables, and export formatted PDF, Word DOCX, or structured JSON (`v1.0`).

---

## Example Request to Test

Use this sample request in **New Analysis** (`http://localhost:8501/New_Analysis`) to see `Confirmed`, `Unclear`, and `Missing` items, prioritized questions, and a grounded 13-section brief:

- **Project Title (Optional)**: `Clinic Appointment Booking Application`
- **Original Client Request**:

```text
Hi team, we need a modern and user-friendly Clinic Appointment Booking web application built using Python and MySQL by 15 January. Patients should be able to book doctor appointments online, view doctor availability, and receive email confirmations. We also need an admin dashboard to manage doctors and appointment slots. Let us know what else you need to get started.
```

**What this test verifies:**
- **Confirmed (verbatim evidence)**: `"Clinic Appointment Booking web application"`, `"Python and MySQL"`, `"15 January"`, `"book doctor appointments online"`, `"view doctor availability"`, `"receive email confirmations"`, `"admin dashboard to manage doctors and appointment slots"`.
- **Unclear (flagged ambiguous phrases)**: `"modern"` and `"user-friendly"` (no visual references or UX acceptance criteria).
- **Missing (unanswered decisions)**: project budget, hosting/deployment environment, patient authentication/privacy requirements, email service provider (SMTP/API), and branding/content ownership.

Run the automated test covering this exact example:



---

## Windows Setup & Run Instructions (VS Code / PowerShell)

### 1. Prerequisites
- Python 3.12+
- MySQL Server 8.0 (local on port `3306` or Aiven Cloud MySQL)
- An API key for an OpenAI-compatible AI provider (**Groq**, **OpenRouter**, or **Hugging Face**)

### 2. Create Virtual Environment & Install Dependencies
Open PowerShell in the `BriefReady` folder:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Configure Environment Variables
Copy `.env.example` to `.env` and fill in your values:

```powershell
Copy-Item .env.example .env
```

Keep `.env` in the project root. Both FastAPI and Streamlit resolve this file from the project location, so launching Streamlit from `frontend` does not require a second environment file.

Edit `.env` and set at minimum:
- `DATABASE_URL` (or `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DATABASE`)
- `JWT_SECRET_KEY` (generate via `python -c "import secrets; print(secrets.token_urlsafe(48))"`)
- `GROQ_API_KEY`, `OPENROUTER_API_KEY`, or `HF_API_TOKEN` (along with `HF_API_BASE_URL`, `HF_PRIMARY_MODEL`, and `HF_FALLBACK_MODEL`)
- Optional: `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` for Google OAuth login

### 4. Database Schema Initialization
Both `frontend/app.py` and `backend/main.py` automatically create the target MySQL database (if missing) and apply [`schema.sql`](schema.sql) on startup.

If you prefer manual Alembic migrations instead:

```powershell
alembic upgrade head
```

### 5. Run the Backend & Frontend (Two VS Code Terminals)

**Terminal 1 — FastAPI Backend (port 8000):**
```powershell
.\.venv\Scripts\Activate.ps1
uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

**Terminal 2 — Streamlit Frontend (port 8501):**
```powershell
.\.venv\Scripts\Activate.ps1
streamlit run frontend/app.py --server.port 8501
```

---

## Running Automated Tests

```powershell
.\.venv\Scripts\Activate.ps1
pytest -v
```

---

## License

This project is licensed under the [MIT License](LICENSE).

---

## Known Limitations & Future Improvements

- **In-Memory Rate Limiter & OAuth Exchange Cache**: Suitable for single-instance deployment; multi-worker production setups should back `SlidingWindowRateLimiter` and OAuth exchange JTIs with Redis.
- **Live AI Accuracy**: Evidence validation guarantees quoted text actually exists in the original message, though semantic interpretation depends on the configured AI model.
- **Future Enhancements**: Multi-message email thread ingestion, team workspaces/shared briefs, client-facing shareable approval links, and automated follow-up email drafting.
