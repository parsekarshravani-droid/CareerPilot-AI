# API reference

Base URL: `http://localhost:5000/api`

Authentication: `Authorization: Bearer <token>` (except register/login/health). Errors are JSON:

```json
{ "error": "Human readable message", "details": [{ "field": "email", "message": "..." }] }
```

| Status | Meaning |
| --- | --- |
| 200 / 201 / 202 | Success / created / background job accepted |
| 401 | Missing or expired token, bad credentials |
| 403 | Authenticated but not allowed |
| 404 | Missing **or not owned** (intentionally identical) |
| 409 | Conflict (duplicate email, resume still processing) |
| 413 / 415 | File too large / unsupported type |
| 422 | Validation failed or invalid status transition |
| 428 | Confirmation required |
| 429 | Rate limited (`Retry-After` header) |

---

## Auth

### `POST /auth/register`

```json
{ "email": "priya@example.com", "password": "Password123", "full_name": "Priya Sharma", "target_role": "Python Developer" }
```

`201` → `{ "user": {...}, "token": "..." }`

### `POST /auth/login`

```json
{ "email": "priya@example.com", "password": "Password123" }
```

### `GET /auth/me`

`200` → `{ "user": {...}, "skills": ["Python", "Flask"] }`

### `PATCH /auth/profile`

```json
{ "headline": "Backend developer", "location": "Mumbai", "target_role": "Python Developer", "phone": "+91…" }
```

### `POST /auth/password`

```json
{ "current_password": "old", "new_password": "new-and-long" }
```

### `DELETE /auth/account`

```json
{ "confirm": "DELETE", "password": "Password123" }
```

Deletes the account, resumes, uploads, matches, roadmaps, interviews and applications.

---

## Resumes

### `POST /resume/upload` (multipart)

Field `file`: PDF or DOCX, ≤ 5 MB.

`202` →

```json
{
  "resume": { "id": 3, "status": "pending", "original_filename": "Priya_Resume.docx", "...": "..." },
  "task_id": "b1d0…",
  "events_url": "/api/events/b1d0…"
}
```

### `GET /events/<task_id>?token=<jwt>`

Server-Sent Events:

```
event: progress
data: {"progress": 35, "message": "Resume Analyst extracting profile", "status": "running"}

event: done
data: {"status": "done"}
```

### `GET /resume/analysis`

```json
{
  "resumes": [{ "id": 3, "status": "ready", "resume_score": 88, "...": "..." }],
  "latest": { "id": 3, "analysis": { "technical_skills": ["Python"], "...": "..." } }
}
```

### `POST /resume/<id>/reanalyze` → `202` with a new `task_id`

### `POST /resume/<id>/primary` · `DELETE /resume/<id>`

---

## Jobs

### `POST /jobs/match`

```json
{
  "description": "Job Title: Python Developer Intern\nRequired: Python, Flask, SQL, Docker, AWS…",
  "title": "Python Developer Intern",
  "company": "FinEdge Technologies",
  "location": "Mumbai, India",
  "job_type": "Internship"
}
```

or `{ "job_id": 12 }` to re-match a stored job.

`200` →

```json
{
  "job": { "id": 4, "title": "Python Developer Intern", "match": { "...": "..." } },
  "match": {
    "overall_score": 72.5,
    "breakdown": { "skills": 75.0, "experience": 15.0, "role": 95.0, "location": 100.0 },
    "matched_skills": ["Python", "Flask", "SQL", "REST APIs", "Docker", "Git"],
    "missing_skills": ["AWS", "PostgreSQL"],
    "explanation": "6 of 8 required skills matched. …",
    "recommendations": ["Add or strengthen AWS evidence before applying."]
  },
  "mode": "deterministic"
}
```

### `GET /jobs` · `GET /jobs/recommended?min_score=60`

### `POST /jobs/save` (manual) · `POST /jobs/<id>/save` (bookmark a matched job)

### `POST /jobs/import-url`

```json
{ "url": "https://company.example/careers/123" }
```

`201` → `{ "job": {...}, "notice": "Imported text is user-supplied content; verify details on the original posting." }`

### `GET /jobs/search?q=python&location=mumbai`

Returns `{ "provider": "none", "jobs": [], "notice": "…" }` until Adzuna credentials are configured.

---

## Skills

### `POST /skills/analyze`

```json
{ "target_role": "Python Developer", "weeks": 4, "resume_id": 3 }
```

`201` → roadmap with `weeks[].tasks[]`, `focus_skills`, `progress`.

### `GET /skills/roadmap` · `GET /skills/readiness?role=Frontend Developer`

### `PATCH /skills/tasks/<id>`

```json
{ "completed": true }
```

---

## Interviews

### `POST /interview/start`

```json
{ "role": "Python Developer", "interview_type": "technical", "difficulty": "medium", "question_count": 5 }
```

`201` → session with questions (expected answer points are **never** returned).

### `POST /interview/answer`

```json
{ "question_id": 41, "answer": "A list is mutable…" }
```

`200` →

```json
{
  "question": {
    "id": 41,
    "score": 74.0,
    "feedback": {
      "score": 74.0, "correctness": 75.0, "clarity": 80.0, "relevance": 75.0, "depth": 66.0,
      "feedback": "Strong structure. Add the trade-off…",
      "improved_answer": "Model outline: mutability -> performance -> hashable -> use cases…",
      "follow_up": "Can you go deeper on mutability?"
    }
  },
  "session": { "answered_count": 1, "overall_score": 74.0, "...": "..." }
}
```

### `GET /interview/history` · `GET /interview/<id>`

---

## Applications

### `GET /applications?status=Interview&q=fin`

Includes `stats` (`by_status`, `response_rate`, `interview_rate`, `offer_rate`, `upcoming_interviews`, `follow_ups`, `stale_applications`) and the allowed status list.

### `POST /applications`

```json
{ "company": "FinEdge", "role": "Python Intern", "status": "Applied", "applied_date": "2026-11-20", "notes": "Referred by senior" }
```

### `PATCH /applications/<id>`

```json
{ "status": "Interview", "interview_date": "2026-12-12T10:30:00", "notes": "Round 1 with lead" }
```

Invalid transitions return `422`. Moving to `Offer` or `Rejected` requires `?confirm=true` (otherwise `428`).

### `DELETE /applications/<id>?confirm=true`

### `GET /applications/<id>/transitions`

---

## Dashboard & agents

### `GET /dashboard`

```json
{
  "stats": { "applications": 4, "saved_jobs": 1, "upcoming_interviews": 1, "resume_score": 88, "average_match": 72.5, "skills_tracked": 11, "interview_average": 74.0 },
  "pipeline": { "Saved": 0, "Applied": 1, "Assessment": 1, "Interview": 1, "Offer": 0, "Rejected": 1 },
  "roadmap": { "target_role": "Python Developer", "progress": { "completed": 2, "total": 12, "percent": 17 }, "focus_skills": ["Docker", "AWS"] },
  "recommended_jobs": [], "recent_activity": []
}
```

### `POST /agents/chat`

```json
{ "message": "Which jobs should I apply for and what skills am I missing?" }
```

`200` → `{ "summary", "next_steps", "agents_used", "warnings", "mode", "context" }`

### `GET /agents/logs?limit=20`

### `GET /health`

`{ "status": "ok", "service": "CareerPilot AI", "agents": "deterministic" | "gemini+adk" }`
