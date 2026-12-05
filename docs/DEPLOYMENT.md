# Deployment guide

Target setup:

```
Netlify (React static build)  ──HTTPS──▶  Render (Flask + gunicorn)  ──▶  Hosted PostgreSQL
```

---

## 0. Pre-flight

```bash
cd backend && pytest -q
cd ../frontend && npm run build
```

Commit the repository. Never commit `.env`, uploads, databases or secrets.

---

## 1. PostgreSQL

Use Render PostgreSQL, Neon or Supabase. Create a database and copy the connection string. Convert it to the SQLAlchemy driver form if needed:

```
postgresql+psycopg2://USER:PASSWORD@HOST:5432/DBNAME?sslmode=require
```

`psycopg2-binary` is already in `requirements.txt`.

Apply the schema once, from your machine:

```bash
cd backend
DATABASE_URL="postgresql+psycopg2://…" alembic upgrade head
```

If your provider blocks external connections, run the same command in the Render shell after the first deploy.

> Production uses `FLASK_ENV=production` → `AUTO_CREATE_DB=False`; Alembic is the only schema authority.

---

## 2. Backend on Render

**Option A — Blueprint:** `render.yaml` at the repo root defines the service. Set the secret env vars in the dashboard.

**Option B — Manual Web Service:**

| Setting | Value |
| --- | --- |
| Root directory | `backend` |
| Runtime | Python 3 |
| Build command | `pip install -r requirements.txt` |
| Start command | `gunicorn app.main:app --bind 0.0.0.0:$PORT --workers 2 --timeout 120` |
| Health check path | `/api/health` |

Environment variables:

| Key | Value |
| --- | --- |
| `FLASK_ENV` | `production` |
| `SECRET_KEY` | 32+ random characters (`python -c "import secrets;print(secrets.token_hex(32))"`) |
| `DATABASE_URL` | your PostgreSQL DSN |
| `GOOGLE_API_KEY` | Gemini key (optional; without it the deterministic engine runs) |
| `GEMINI_MODEL` | `gemini-2.5-flash` |
| `CORS_ORIGINS` | `https://your-site.netlify.app` |
| `AUTH_TOKEN_TTL_HOURS` | `72` |
| `MAX_UPLOAD_MB` | `5` |

Notes:

- Resume uploads are written to the container filesystem. Render's disk is ephemeral; attach a **persistent disk** mounted at `/opt/render/project/src/backend/uploads` and set `UPLOAD_DIR` to that path if uploads must survive redeploys.
- The in-memory rate limiter and SSE registry are per worker. For multiple workers/instances, move both to Redis.
- After deploying, open `https://<service>.onrender.com/api/health` and confirm `"status":"ok"`.

---

## 3. Frontend on Netlify

| Setting | Value |
| --- | --- |
| Base directory | `frontend` |
| Build command | `npm run build` |
| Publish directory | `frontend/dist` |
| Environment | `VITE_API_URL=https://<service>.onrender.com/api` |

`frontend/netlify.toml` already configures the SPA redirect (`/* → /index.html 200`) and build settings.

After the first deploy:

1. Copy the Netlify URL into Render's `CORS_ORIGINS` and redeploy the backend.
2. Open the site, register or use the demo account, upload a resume and run one match.

---

## 4. Custom domain / CORS checklist

- `CORS_ORIGINS` must list the exact scheme + host (no trailing slash).
- Cookies are not used; the token travels in the `Authorization` header, so `supports_credentials` stays `False`.
- EventSource uses `?token=` because browsers cannot set headers on SSE; the token still expires and is ownership-checked.

---

## 5. Post-deploy verification

```bash
curl https://<api>/api/health
curl -i -X POST https://<api>/api/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"you@example.com","password":"Password123","full_name":"You"}'
```

Then in the browser:

1. Sign in → dashboard loads.
2. Upload a PDF/DOCX → SSE progress → analysis appears.
3. Paste a job description → score + breakdown.
4. Build a roadmap → toggle a task.
5. Run a 3-question interview → submit an answer → feedback.
6. Add an application → move it to Interview → confirm an Offer move.
7. Uploaded file is not reachable at any public URL.

---

## 6. Rollback

- Backend: Render → Deploys → previous deploy → **Redeploy**.
- Database: `alembic downgrade -1` (each revision has a `downgrade`).
- Frontend: Netlify → Deploys → previous deploy → **Publish deploy**.
