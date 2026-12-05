# Development phases — checkpoints

Each phase lists the command to run and what you should see before moving on.

---

## Phase 1 — Initialisation & environment

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate  |  macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -c "from app import create_app; app=create_app(); print('app ok')"
```

Expected: `app ok`, a SQLite database under `backend/instance/`, and `uploads/` created.

---

## Phase 2 — Gemini + first ADK agent

1. Create a key at <https://aistudio.google.com/apikey>.
2. Put `GOOGLE_API_KEY=...` and `GEMINI_MODEL=gemini-2.5-flash` in `backend/.env`.
3. Verify the engine:

```bash
curl http://127.0.0.1:5000/api/health
# {"status":"ok",...,"agents":"gemini+adk"}
```

4. Optional ADK playground:

```bash
adk web app/agents/career_team
```

If `agents` stays `"deterministic"`, check `ADK_ENABLED=1`, the key, and that `google-adk` installed. Every feature still works without the key.

---

## Phase 3 — Resume parsing + Resume Analyst

```bash
python -m scripts.seed_demo
python -m flask --app app.main run --debug --port 5000
```

Upload a PDF/DOCX in **Resume Analyzer**. Expected: SSE progress, profile, score, missing sections, suggestions, skills synced.

Tests: `pytest tests/test_resume.py -q`

---

## Phase 4 — Job Matching

Paste a job description in **Job Matching**. Expected: overall score, four component bars, matched/missing skills, explanation, save button.

Tests: `pytest tests/test_matching.py -q`

---

## Phase 5 — Skill Gap

Choose a role and plan length. Expected: readiness ring, coverage doughnut, weekly tasks with curated links, checkbox persistence.

Tests: `pytest tests/test_skills.py -q`

---

## Phase 6 — Interview Preparation

Start a 5-question technical interview, answer one. Expected: per-criterion scores, feedback, model outline, history row.

Tests: `pytest tests/test_interview.py -q`

---

## Phase 7 — Application Tracking

Add an application → move it through stages. Expected: invalid moves rejected (`422`), Offer/Rejection asks for confirmation (`428` without `?confirm=true`), Kanban updates.

Tests: `pytest tests/test_applications.py -q`

---

## Phase 8 — Coordinator & orchestration

Open **Profile & Settings → Recent agent activity**, or call:

```bash
curl -X POST http://127.0.0.1:5000/api/agents/chat \
  -H "Authorization: Bearer <token>" -H "Content-Type: application/json" \
  -d '{"message":"What should I improve before applying to Python internships?"}'
```

Expected: summary, next steps, agents used, mode.

Tests: `pytest tests/test_agents.py -q`

---

## Phase 9 — Flask + PostgreSQL

```bash
createdb careerpilot
# backend/.env: DATABASE_URL=postgresql+psycopg2://user:pass@localhost:5432/careerpilot
alembic upgrade head
```

Expected: 11 tables + `alembic_version` in PostgreSQL.

---

## Phase 10 — React frontend

```bash
cd frontend
npm install
npm run dev
```

Expected: login → dashboard → all sidebar screens render, responsive at narrow widths.

---

## Phase 11 — Integration & testing

```bash
cd backend && pytest -q          # 43 tests
cd ../frontend && npm run build  # production bundle
```

Manual smoke: register → upload → match → roadmap → interview → tracker → dashboard.

---

## Phase 12 — Deployment & documentation

Follow [DEPLOYMENT.md](DEPLOYMENT.md). Then capture screenshots into `docs/screenshots/` and add them to the README.

---

## Troubleshooting

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| `Cannot reach the server` in UI | Flask not running / proxy target wrong | Start port 5000, check `VITE_PROXY_TARGET` |
| `agents: deterministic` | No key, `ADK_ENABLED=0`, ADK missing | Add key, install `google-adk` |
| 401 immediately after login | `SECRET_KEY` changed between runs | Sign in again |
| 429 on login | Rate limit (15/5 min per IP) | Wait, or raise limits in `.env` |
| Upload returns 415 | File is not a real PDF/DOCX | Re-export the document |
| Resume 422 "No selectable text" | Scanned image PDF | Run OCR or upload DOCX |
| PostgreSQL `relation does not exist` | Migration not applied | `alembic upgrade head` |
| CORS error after deploy | Origin missing | Update `CORS_ORIGINS` and redeploy |
