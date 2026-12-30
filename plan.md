# Blog Writing Agent — Full-Stack Application Plan

Inspired by `campusx-official/blog-writing-agent` (`5_bwa_image.ipynb`).
**Exact agent workflow preserved** (router → research → orchestrator → parallel workers → reducer), with the image-generation stages deferred per user request.

## ✅ Decisions (confirmed with user)

| Area | Decision |
| --- | --- |
| LLM | Groq (`llama-3.3-70b-versatile`, override via `GROQ_MODEL`) via `langchain-groq` |
| Web search | Tavily (`TavilySearchResults`, max 6 results/query) |
| Orchestration | LangChain + LangGraph (`StateGraph`, `Send`, `with_structured_output`) |
| Images | **Skipped** — `decide_images` / `generate_and_place_images` deferred; `merge_content` produces `final` markdown |
| Auth | Clerk (frontend `ClerkProvider` + backend JWT/JWKS verification); placeholders in `.env` for now |
| Database | PostgreSQL — local Docker Postgres for dev, AWS RDS-compatible via `DATABASE_URL` (SQLAlchemy + psycopg) |
| Deployment | AWS-compatible: Dockerfiles, docker-compose, env-driven config, healthchecks |
| Secrets | User fills `.env` locally from `.env.example` — no real keys in repo/chat |
| Backend | Python 3.11+, FastAPI, Uvicorn, SQLAlchemy 2.0 |
| Frontend | TypeScript, React, Vite, Tailwind CSS |

## Exact workflow carried over from the notebook

```
START
  └─► router (RouterDecision: needs_research, mode, 3–10 queries)
        ├─ needs_research=True  ─► research (Tavily → EvidencePack, dedup by URL) ─► orchestrator
        └─ needs_research=False ──────────────────────────────────────────────────► orchestrator
orchestrator (Plan: 5–9 tasks, goal, 3–6 bullets, 120–550 words, flags)
  └─► fanout: Send("worker", ...) per task  (parallel)
        └─► worker (one Markdown section per task; sections reducer = operator.add)
              └─► reducer (merge_content: sort by task.id → "# Title" + body → final) ─► END
```

- Schemas copied verbatim: `Task`, `Plan`, `EvidenceItem`, `RouterDecision`, `EvidencePack` (`ImageSpec`, `GlobalImagePlan` deferred).
- System prompts copied verbatim: `ROUTER_SYSTEM`, `RESEARCH_SYSTEM`, `ORCH_SYSTEM`, `WORKER_SYSTEM`.
- Grounding rules preserved: `closed_book` / `hybrid` / `open_book`, citation URL whitelist, `news_roundup` scope guard.
- Only adaptation: nodes emit progress events via optional `config` callback, and markdown persistence is done by the job runner (not inside the graph).

## Architecture

```
frontend/ (React + TS + Vite + Clerk)
   │  REST + SSE (Bearer Clerk JWT)
   ▼
backend/ (FastAPI + LangGraph)
   ├── app/agent/        exact LangGraph workflow (schemas, prompts, state, nodes, graph)
   ├── app/api/          /api/jobs, /api/blogs, /api/health
   ├── app/services/     async job runner, SSE event log writer
   ├── app/db.py, models.py, auth.py, config.py
   └── PostgreSQL (local Docker dev → AWS RDS prod)
```

### API surface
- `GET /api/health` — service + DB check
- `POST /api/jobs` — `{ topic, as_of?, recency_days? }` → creates job, launches graph in background
- `GET /api/jobs` — list jobs for the authenticated user
- `GET /api/jobs/{job_id}` — full job state (mode, queries, evidence, plan, sections, status, error)
- `GET /api/jobs/{job_id}/events?after=<id>` — SSE stream of persisted node events (reconnect-safe, RDS-friendly)
- `DELETE /api/jobs/{job_id}` — delete job + blog
- `GET /api/blogs/{job_id}` — `{ title, markdown, created_at }`
- `GET /api/blogs/{job_id}/download` — `text/markdown` attachment

### Frontend screens / components
- `ComposeForm` — topic, optional `as_of` / `recency_days`, quick example topics
- `PipelineTracker` — live visual of exact graph nodes + current status
- `PlanPanel` / `EvidencePanel` — inspect router decision, queries, evidence URLs, generated section plan
- `ArticleView` — rendered Markdown (GFM, LaTeX/KaTeX, syntax-highlighted code), copy & download
- `JobHistory` — previous blogs, status badges, delete
- Clerk sign-in/user button; dev-mode banner when keys are placeholders

## Phases (tick = finished)

- [x] **Phase 0 — Analysis & spec:** read reference notebook, extract exact schemas/prompts/graph, confirm stack decisions
- [x] **Phase 1 — Scaffold & infra:** `.env.example`, `.gitignore`, `docker-compose.yml`, Dockerfiles, backend/frontend project files
- [x] **Phase 2 — Backend exact LangGraph port:** schemas, prompts, state, Groq LLM factory, Tavily research, all nodes, compiled graph
- [x] **Phase 3 — Backend API & persistence:** SQLAlchemy models (Postgres), Clerk auth, job runner with SSE event log, REST endpoints
- [x] **Phase 4 — Frontend TypeScript app:** Clerk integration, API/SSE clients, compose form, pipeline visualizer, markdown article view, history
- [x] **Phase 5 — Tests & docs:** pytest graph contract tests (mocked Groq/Tavily), API tests, `tsc --noEmit`, frontend build, README
- [ ] **Phase 6 — End-to-end verification:** run with user-supplied `.env` (Groq, Tavily, Clerk, Postgres) and verify generated article

## Handover policy

When context/work limits are near, write `handover.md` in the project root containing:
1. What is completed (tick-marked phases + file inventory),
2. Exact commands to run and verify,
3. Remaining job to be done (phase-by-phase checklist),
4. Known caveats / decisions to revisit (image stage, Clerk keys, AWS deployment).
