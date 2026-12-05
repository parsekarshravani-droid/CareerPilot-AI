# CareerPilot AI

**Your Intelligent AI Career & Placement Assistant**

CareerPilot AI is a multi-agent career platform for students and early-career job seekers. It analyses resumes, matches them against job descriptions with **explainable, deterministic scores**, builds weekly skill-gap roadmaps, runs scored mock interviews, and tracks job applications on a Kanban board.

Built with **Google Agent Development Kit (ADK) + Gemini**, Flask, PostgreSQL, React and Tailwind CSS.

---

## Table of contents

1. [What it does](#what-it-does)
2. [Architecture](#architecture)
3. [The agent team](#the-agent-team)
4. [Explainable scoring](#explainable-scoring)
5. [Tech stack](#tech-stack)
6. [Project structure](#project-structure)
7. [Quick start (Windows)](#quick-start-windows)
8. [Quick start (macOS / Linux)](#quick-start-macos--linux)
9. [PostgreSQL setup](#postgresql-setup)
10. [Environment variables](#environment-variables)
11. [Running the app](#running-the-app)
12. [Testing](#testing)
13. [API overview](#api-overview)
14. [Security model](#security-model)
15. [Honest status / limitations](#honest-status--limitations)
16. [Deployment](#deployment)
17. [Development phases](#development-phases)

---

## What it does

| Module | Behaviour |
| --- | --- |
| **Resume Analyzer** | Upload PDF/DOCX (≤5 MB), private storage, text extraction (PyMuPDF / python-docx), structured profile extraction, resume score, missing sections, improvement suggestions. |
| **Job Matching** | Paste a job description or import a public job URL; get a 0–100 compatibility score with a component breakdown, matched skills, missing skills and next steps. |
| **Skill Gap Analysis** | Compare your skills with a curated role taxonomy, visualise coverage, and generate a weekly roadmap with real documentation links and checkable tasks. |
| **Interview Preparation** | Technical / HR / mixed interviews, personalised from your resume and target job, with scores for correctness, clarity, relevance and depth plus model-answer outlines. |
| **Application Tracker** | Saved → Applied → Assessment → Interview → Offer → Rejected, validated transitions, interview dates, follow-up reminders, stats, Kanban board. |
| **Career Dashboard** | Applications, saved jobs, upcoming interviews, resume score, average match, roadmap progress, activity log and recommended opportunities. |
| **Career Coordinator** | A conversational endpoint that delegates to the relevant specialists and combines their validated output. |

---

## Architecture

```mermaid
flowchart TD
    UI[React + Vite + Tailwind dashboard] -->|REST / JSON| API[Flask API]
    API --> AUTH[JWT-style signed tokens<br/>PBKDF2 passwords]
    API --> SERVICES[Service layer<br/>validation · transactions]
    SERVICES --> DB[(PostgreSQL / SQLite dev)]

    SERVICES --> COORD[Career Coordinator<br/>ADK LlmAgent]
    COORD --> RA[Resume Analyst]
    COORD --> JM[Job Matcher]
    COORD --> SG[Skill Gap Analyst]
    COORD --> IC[Interview Coach]
    COORD --> AT[Application Tracker<br/>read-only tools]

    RA & JM & SG & IC --> VAL[Pydantic output validation]
    VAL --> SERVICES

    TOOLS[Deterministic tools<br/>parser · scoring · roadmap · evaluator] --> SERVICES
    SERVICES -->|background job| SSE[Server-Sent Events progress]
    SSE --> UI

    GEMINI[Gemini via Google ADK] -. optional narration .-> COORD
```

**Design rule:** the LLM writes language, Python decides facts, numbers, URLs and database changes. If no Gemini key is configured, every feature still works using the deterministic engine. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

### Background jobs + SSE

Resume analysis runs in a worker thread. `POST /api/resume/upload` returns `202` with a `task_id`; the browser subscribes to `GET /api/events/<task_id>` and receives progress frames until `done`/`failed`.

---

## The agent team

| Agent | File | Responsibility | Guardrail |
| --- | --- | --- | --- |
| **Career Coordinator** | `agents/career_team/coordinator.py` | Routes a request to the right specialists, combines results. | Only delegates relevant work. |
| **Resume Analyst** | `resume_analyst.py` | Extracts a structured `CandidateProfile`. | Output validated by Pydantic; narrative merge only; score recomputed by Python. |
| **Job Matching Agent** | `job_matcher.py` | Explains fit in plain language. | Must copy pre-computed scores; numbers cannot change. |
| **Skill Gap Analyst** | `skill_gap.py` | Builds a weekly roadmap. | Missing skills restricted to the role taxonomy; URLs replaced with curated resources. |
| **Interview Coach** | `interview_coach.py` | Generates questions, evaluates answers. | Scores replaced by deterministic evaluator; feedback text only from the LLM. |
| **Application Tracker** | `application_tracker.py` | Answers pipeline questions. | Read-only, user-scoped tools. Writes require confirmed REST requests. |

Orchestration uses current ADK APIs: `LlmAgent`, `SequentialAgent`, `ParallelAgent`, `sub_agents`, `AgentTool`, `output_schema`, `output_key`, `Runner` + `InMemorySessionService`. See `build_career_pipeline()` for the sequential → parallel → interview workflow.

---

## Explainable scoring

```
overall = 0.55 × skill coverage
        + 0.15 × experience fit
        + 0.20 × role fit
        + 0.10 × location fit
```

- **Skill coverage** — required skills extracted from the job description vs canonical skills in the resume.
- **Experience fit** — documented years vs the stated requirement, with partial credit for projects.
- **Role fit** — overlap with the role's standard skill profile and title/headline alignment.
- **Location fit** — city match, remote-friendly posting, or same country.

The same resume + job description always produce the same score, and the explanation lists every component.

---

## Tech stack

**AI:** Google ADK, Gemini, Pydantic · **Backend:** Flask, SQLAlchemy, Alembic, PyMuPDF, python-docx · **Frontend:** React 18, Vite, Tailwind CSS, Lucide, Chart.js · **Database:** PostgreSQL (SQLite for local dev) · **Tests:** pytest.

---

## Project structure

```text
CareerPilot-AI/
├── backend/
│   ├── app/
│   │   ├── __init__.py            # app factory, CLI, security headers
│   │   ├── main.py                # WSGI entry point
│   │   ├── config.py              # env-driven config
│   │   ├── extensions.py          # db, cors
│   │   ├── agents/career_team/    # coordinator + 5 specialists + ADK entry
│   │   ├── models/                # 11 SQLAlchemy tables
│   │   ├── schemas/               # Pydantic input + agent-output schemas
│   │   ├── routes/                # auth, resume, jobs, skills, interview,
│   │   │                          # applications, insights, events
│   │   ├── services/              # orchestration, resume, job, skill,
│   │   │                          # interview, dashboard, user context
│   │   ├── tools/                 # parser, skill taxonomy, scoring,
│   │   │                          # roadmap, interview bank, job import
│   │   └── utils/                 # auth, errors, rate limit, storage, SSE
│   ├── migrations/                # Alembic env + initial revision
│   ├── scripts/seed_demo.py       # demo account
│   ├── tests/                     # 43 pytest tests
│   ├── requirements.txt
│   ├── alembic.ini
│   ├── pytest.ini
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/            # UI kit, sidebar, chart wrapper
│   │   ├── pages/                 # 9 screens
│   │   ├── layouts/AppLayout.jsx
│   │   ├── hooks/useAsync.js
│   │   ├── services/api.js
│   │   ├── context/AuthContext.jsx
│   │   └── utils/format.js
│   ├── vite.config.js
│   ├── tailwind.config.js
│   ├── netlify.toml
│   └── .env.example
├── docs/
│   ├── ARCHITECTURE.md
│   ├── API.md
│   ├── DEPLOYMENT.md
│   └── PHASES.md
├── render.yaml
└── README.md
```

---

## Quick start (Windows)

Prerequisites: **Python 3.10+**, **Node.js 18+**, VS Code. PostgreSQL is optional for local development (SQLite is used by default).

```bat
:: 1. Backend
cd CareerPilot-AI\backend
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env

:: Optional: add your Gemini key in .env (GOOGLE_API_KEY=...)
:: The app runs without it using the deterministic engine.

:: 2. Database (SQLite default - tables are created automatically)
python -m flask --app app.main seed-demo

:: 3. Run the API
python -m flask --app app.main run --debug --port 5000
```

Open a **second** terminal:

```bat
cd CareerPilot-AI\frontend
npm install
copy .env.example .env
npm run dev
```

Visit **http://localhost:5173** and sign in with:

```text
demo@careerpilot.ai
DemoPass123
```

---

## Quick start (macOS / Linux)

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m flask --app app.main seed-demo
python -m flask --app app.main run --debug --port 5000
```

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

---

## PostgreSQL setup

1. Create the database (local PostgreSQL):

```sql
CREATE USER careerpilot WITH PASSWORD 'your-password';
CREATE DATABASE careerpilot OWNER careerpilot;
```

2. Set `backend/.env`:

```env
DATABASE_URL=postgresql+psycopg2://careerpilot:your-password@localhost:5432/careerpilot
```

3. Apply the migrations:

```bash
cd backend
alembic upgrade head
```

4. Start the API. Tables are **not** auto-created for PostgreSQL — Alembic is the single source of schema truth.

New migration after changing a model:

```bash
alembic revision --autogenerate -m "describe change"
alembic upgrade head
```

---

## Environment variables

### Backend (`backend/.env`)

| Variable | Required | Default | Purpose |
| --- | --- | --- | --- |
| `SECRET_KEY` | Production | dev placeholder | Signs auth tokens. Use 32+ random chars. |
| `DATABASE_URL` | Production | SQLite file | PostgreSQL DSN (`postgresql+psycopg2://…`). |
| `GOOGLE_API_KEY` | Optional | empty | Enables Gemini + ADK agents. Without it the deterministic engine runs. |
| `GEMINI_MODEL` | Optional | `gemini-2.5-flash` | Model id. |
| `ADK_ENABLED` | Optional | `1` | `0` forces deterministic mode. |
| `AUTH_TOKEN_TTL_HOURS` | Optional | `72` | Token lifetime. |
| `MAX_UPLOAD_MB` | Optional | `5` | Resume size limit. |
| `UPLOAD_DIR` | Optional | `backend/uploads` | Private resume storage. |
| `CORS_ORIGINS` | Production | localhost:5173 | Comma-separated allowed origins. |
| `ADZUNA_APP_ID` / `ADZUNA_APP_KEY` | Optional | empty | Permitted live job search provider. |
| `FLASK_ENV` | Production | `development` | `production` disables debug + auto table creation. |

### Frontend (`frontend/.env`)

| Variable | Default | Purpose |
| --- | --- | --- |
| `VITE_API_URL` | `/api` | API base URL. Use `/api` with the dev proxy; absolute URL on Netlify. |
| `VITE_PROXY_TARGET` | `http://127.0.0.1:5000` | Dev-server proxy target. |

Never put `GOOGLE_API_KEY` or any backend secret in frontend code.

---

## Running the app

| Command | Where | What |
| --- | --- | --- |
| `python -m flask --app app.main run --debug --port 5000` | `backend/` | Flask API |
| `npm run dev` | `frontend/` | Vite dev server |
| `python -m scripts.seed_demo` | `backend/` | Demo account (idempotent) |
| `pytest -q` | `backend/` | Test suite |
| `adk web app/agents/career_team` | `backend/` | ADK chat UI (needs key + `google-adk`) |

Health check: `GET http://localhost:5000/api/health` returns `{"status":"ok","agents":"gemini+adk"|"deterministic"}`.

---

## Testing

```bash
cd backend
pytest -q
```

43 tests cover:

- registration/login, duplicate email, wrong password, protected routes, validation errors, password change, account deletion;
- PDF/DOCX extraction, section splitting, heuristic profile extraction, prompt-injection handling;
- deterministic match scoring, monotonicity, API persistence, save/delete;
- application CRUD, invalid transitions, confirmation gates (`428`), stats math;
- roadmap generation, task toggle, cross-user isolation;
- interview generation, deterministic evaluation, full API flow, expected-point leakage check;
- agent fallbacks, invented-skill prevention, coordinator plan, dashboard, health.

The tests run with `ADK_ENABLED=False` and no API key, which is also the offline product mode.

---

## API overview

All routes are under `/api`. Authenticated routes require `Authorization: Bearer <token>`.

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/auth/register` | Create account → token |
| `POST` | `/auth/login` | Sign in → token |
| `POST` | `/auth/logout` | Client-side token discard |
| `GET` | `/auth/me` | Current user + skills |
| `PATCH` | `/auth/profile` | Update profile |
| `POST` | `/auth/password` | Change password |
| `DELETE` | `/auth/account` | Delete account + all data |
| `POST` | `/resume/upload` | Upload resume → `task_id` (SSE progress) |
| `GET` | `/resume/analysis` | List resumes + latest analysis |
| `GET` | `/resume/<id>` | One resume analysis |
| `POST` | `/resume/<id>/reanalyze` | Re-run analysis |
| `POST` | `/resume/<id>/primary` | Set primary resume |
| `DELETE` | `/resume/<id>` | Delete resume + file |
| `POST` | `/jobs/match` | Score a description / saved job |
| `GET` | `/jobs` | Saved + matched jobs |
| `GET` | `/jobs/recommended` | Ranked matches |
| `POST` | `/jobs/save` | Save a job manually |
| `POST` | `/jobs/<id>/save` | Bookmark a matched job |
| `POST` | `/jobs/import-url` | Import a public job URL |
| `GET` | `/jobs/search` | Permitted provider search (Adzuna) |
| `POST` | `/skills/analyze` | Build roadmap |
| `GET` | `/skills/roadmap` | Latest roadmap |
| `GET` | `/skills/readiness` | Role readiness |
| `PATCH` | `/skills/tasks/<id>` | Toggle task |
| `POST` | `/interview/start` | Start session |
| `POST` | `/interview/answer` | Submit answer → feedback |
| `GET` | `/interview/history` | Past sessions |
| `GET` | `/interview/<id>` | Session detail |
| `GET/POST` | `/applications` | List / create |
| `PATCH` | `/applications/<id>` | Update (status needs confirmation for Offer/Rejected) |
| `DELETE` | `/applications/<id>?confirm=true` | Delete with confirmation |
| `GET` | `/applications/stats` | Pipeline stats |
| `GET` | `/dashboard` | Aggregated dashboard |
| `POST` | `/agents/chat` | Career Coordinator |
| `GET` | `/agents/logs` | Agent activity |
| `GET` | `/events/<task_id>` | SSE progress stream |

Full request/response examples: [docs/API.md](docs/API.md).

---

## Security model

- PBKDF2-SHA256 password hashing (600k iterations) with per-user salt; identical error for unknown email and wrong password.
- Signed, expiring auth tokens (`itsdangerous`, HMAC + timestamp); `auth_required` on every private route.
- Ownership checks on every lookup (resumes, jobs, sessions, tasks, applications) — a missing row and someone else's row both return `404`.
- Resume files: extension + declared size + magic-byte validation, stored outside `static` in `uploads/user_<id>/` with `0600` permissions; download only via authenticated routes.
- SSRF protection on URL import: http(s) only, DNS resolved and private/loopback/link-local/reserved ranges rejected, 10 s timeout, 1.5 MB cap.
- ORM-only database access (no string SQL), Pydantic validation, strict extra-field rejection for agent output.
- In-memory sliding-window rate limiting on auth and expensive endpoints.
- Prompt-injection defence: documents are labelled untrusted data; every agent instruction repeats that; resume facts are re-verified against the document text.
- No automatic job applications, emails or messages. Consequential tracker changes need `?confirm=true` from an explicit user action.
- Uniform JSON errors; unexpected exceptions are logged server-side but never leaked to clients.

---

## Honest status / limitations

- **Verified here:** 43 backend tests pass, the initial Alembic migration creates all 11 tables on a clean database, and `npm run build` completes. The deterministic engine (resume analysis, scoring, roadmaps, questions, evaluation, tracker) is fully exercised by the tests.
- **Not executed here:** Gemini/ADK network calls, because this environment has no `GOOGLE_API_KEY`. The agent code is written against the current ADK APIs (`LlmAgent`, `SequentialAgent`, `ParallelAgent`, `AgentTool`, `output_key`, `Runner`, `InMemorySessionService`), but you should run one live Gemini analysis after adding your key and confirm the model name in `GEMINI_MODEL`.
- **Not verified:** PostgreSQL itself (tests use SQLite), a real browser click-through of every screen, and Render/Netlify deployments.
- ADK and Gemini SDKs are range-pinned (`google-adk>=1.0,<3.0`, `google-genai>=1.0`) because they evolve quickly. The deterministic stack is pinned.
- Job URL import fetches only a page you provide. There is no bulk scraping. Live search needs Adzuna credentials.
- Tokens are stateless: logout clears them client-side. To revoke server-side, rotate `SECRET_KEY` or add a token version column.
- The in-memory rate limiter and progress registry are per-process. For multiple Render instances, move them to Redis.
- Screenshots are not included. Run the app and capture the Dashboard, Resume Analyzer and Interview screens into `docs/screenshots/` for your portfolio.

---

## Deployment

Short version — full steps in [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md):

1. **Database:** create PostgreSQL on Render/Neon/Supabase, copy the DSN.
2. **Backend (Render):** root `backend`, build `pip install -r requirements.txt`, start `gunicorn app.main:app --bind 0.0.0.0:$PORT --workers 2 --timeout 120`, env `SECRET_KEY`, `DATABASE_URL`, `GOOGLE_API_KEY`, `CORS_ORIGINS=https://your-site.netlify.app`, `FLASK_ENV=production`. Run `alembic upgrade head` once.
3. **Frontend (Netlify):** base `frontend`, build `npm run build`, publish `dist`, env `VITE_API_URL=https://your-api.onrender.com/api`. `netlify.toml` already adds the SPA redirect.
4. Recheck CORS and the `/api/health` engine indicator.

`render.yaml` is included as a blueprint starting point.

---

## Development phases

| Phase | Status | Notes |
| --- | --- | --- |
| 1. Initialisation & env | ✅ | Monorepo, config, env template, gitignore |
| 2. Gemini + first ADK agent | ✅ code / ⚠️ live key | Lazy ADK layer + deterministic fallback |
| 3. Resume parsing + Analyst | ✅ | PDF/DOCX, heuristics, validated agent output, SSE |
| 4. Job Matching | ✅ | Deterministic scoring, URL import, provider hook |
| 5. Skill Gap | ✅ | Taxonomy, weekly roadmap, curated resources |
| 6. Interview Prep | ✅ | Bank + LLM generation, deterministic scoring |
| 7. Application Tracking | ✅ | Validated transitions, confirmation gates, stats |
| 8. Coordinator & orchestration | ✅ code | `sub_agents`, parallel pipeline, fallback plan |
| 9. Flask + PostgreSQL | ✅ | 11 tables, Alembic migration, auth, tests |
| 10. React frontend | ✅ | 9 screens, charts, Kanban, build passes |
| 11. Integration & testing | ✅ | 43 pytest tests + live smoke check |
| 12. Deployment & docs | ✅ docs / ⚠️ not deployed | Render + Netlify instructions included |

See [docs/PHASES.md](docs/PHASES.md) for what to run at each checkpoint.

---

Built as a portfolio project for AI/ML, agentic AI and full-stack placement interviews.
