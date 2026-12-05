# Architecture

## 1. Layers

```
Browser (React)
   │  fetch /api/*  +  EventSource /api/events/:id
   ▼
Flask blueprints         thin HTTP layer: parse → validate → call service → serialise
   ▼
Services                transactions, ownership, orchestration, background workers
   ├── agent_service     deterministic result → optional Gemini narration → validation
   ├── resume_service    storage, extraction, skill sync, SSE worker
   ├── job_service       job rows + match persistence
   ├── skill_service     roadmap persistence + task toggles
   ├── interview_service sessions, scoring, aggregation
   └── dashboard_service aggregates
   ▼
Tools (pure Python)     parser · skill taxonomy · match calculator · roadmap builder
                        interview bank · job import · app rules
   ▼
SQLAlchemy models → PostgreSQL (SQLite in dev)
```

The LLM sits **beside** this pipeline, never inside the data path.

## 2. Request lifecycle: resume upload

1. `POST /api/resume/upload` (multipart, authenticated, rate-limited).
2. `validate_resume_upload` checks extension, declared size and magic bytes (`%PDF`, `PK\x03\x04`).
3. File saved to `uploads/user_<id>/<uuid>.<ext>` with `0600`; text extracted synchronously so corrupt files fail fast.
4. `Resume` row created (`status=pending`); `202` returned with `task_id` + `events_url`.
5. Worker thread opens its own app context, publishes SSE progress, runs `analyze_resume_record`.
6. Deterministic profile extraction → optional ADK agent → Pydantic validation → narrative merge → score recomputation → persisted; `status=ready`, skills upserted.
7. Browser receives `done` and refreshes `/api/resume/analysis`.

Failure at any step sets `status=failed` with a safe message and emits a `failed` SSE frame.

## 3. The honesty boundary

| Concern | Authority | LLM role |
| --- | --- | --- |
| Which skills exist in the resume | `extract_skills` over raw text | may propose extras, dropped unless literally present |
| Education / experience / projects | heuristics on resume sections | none (facts not accepted from model) |
| Resume score | `calculate_resume_score` | none |
| Job compatibility % | `calculate_match` | copy only; numbers overridden |
| Missing skills | role taxonomy + JD extraction | subset only |
| Roadmap URLs | curated `LEARNING_RESOURCES` | replaced if unknown |
| Interview score | `evaluate_answer` | feedback text only |
| Application mutations | validated REST endpoints | cannot write |

Every LLM response is parsed with `model_validate` on a `extra="forbid"` Pydantic model. Any failure logs an `AgentLog` with `status=fallback` and returns the deterministic result.

## 4. ADK orchestration

```python
# coordinator.py (verified against current ADK docs)
coordinator = LlmAgent(
    name="career_coordinator",
    model="gemini-2.5-flash",
    instruction=COORDINATOR_INSTRUCTION,
    sub_agents=[resume_analyst, job_matcher, skill_gap, interview_coach, application_tracker],
)

# pipeline for batch/offline runs
SequentialAgent(sub_agents=[
    resume_analyst,
    ParallelAgent(sub_agents=[job_matcher, skill_gap]),
    interview_coach,
])
```

- Specialists declare `output_schema` + `output_key`, so their results land in session state as validated objects.
- `AgentTool` is available for the parent-stays-in-control pattern; the coordinator uses `sub_agents` for delegation.
- The tracker agent receives read-only tools closed over `(app, user_id)`; the user id is never an LLM argument.
- `Runner` + `InMemorySessionService` are created per call in `common.run_agent`, with async execution handled safely from Flask threads.

## 5. Data model

```
users 1─┬─* resumes 1─* job_matches *─1 jobs
        ├─* skills
        ├─* learning_roadmaps 1─* learning_tasks
        ├─* interview_sessions 1─* interview_questions
        ├─* applications *─1 jobs
        └─* agent_logs
```

- All child tables use `ON DELETE CASCADE`; deleting an account removes every private row and file.
- `CHECK` constraints enforce application status, resume status and interview type.
- `UNIQUE(user_id, canonical_name)` prevents duplicate skills.
- JSON columns hold validated analysis, matched/missing skills, feedback and state snapshots.
- Timestamps (`created_at`, `updated_at`) are timezone-aware UTC.

## 6. Scoring

```
skill      = matched_required / total_required × 100
experience = f(candidate_years, required_years, project_count)
role       = 0.8 × role-profile overlap + title alignment bonus
location   = 100 city | 100 remote | 75 same country | 40 mismatch | 65–70 unknown
overall    = 0.55·skill + 0.15·experience + 0.20·role + 0.10·location
```

Interview answers:

```
overall = 0.40·correctness + 0.20·clarity + 0.20·relevance + 0.20·depth
```

All components are deterministic and returned to the UI so the user can audit them.

## 7. Threat model highlights

- **Prompt injection in resumes/JDs** — documents are fenced as untrusted data; agent instructions repeat the rule; extracted facts are re-verified against text; scores are not model-controlled.
- **IDOR** — every query filters by `user_id`; cross-user access returns `404`.
- **SSRF** — URL import validates scheme, resolves DNS, and rejects private/loopback/link-local/reserved IPs.
- **Malicious uploads** — extension + size + magic-byte checks, private storage, forced permissions.
- **Enumeration** — identical login error message; no public user lookup.
- **Secret leakage** — env only, no keys in frontend, errors sanitised, logs omit resume text.
- **Abuse** — per-user/IP sliding-window limits on auth, upload, match, interview and URL import.
