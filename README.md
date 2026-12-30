# Quillora — Blog Writing Agent

An AI agent platform which helps you to write blogs. Full-stack technical blog generator built around the exact LangGraph workflow from `campusx-official/blog-writing-agent` (`5_bwa_image.ipynb`):

```
START → router ─┬─ (needs_research=True)  → research (Tavily → EvidencePack) ─► orchestrator
                └─ (needs_research=False) ────────────────────────────────────► orchestrator
orchestrator (Plan: 5–9 tasks) → fanout: Send("worker", ...) → parallel workers → reducer (merge_content → final) → END
```

> **Note:** Image generation stages (`decide_images` / `generate_and_place_images`) are intentionally deferred; `merge_content` produces the final Markdown output directly.

## Stack

- **Backend:** Python 3.11+, FastAPI, Uvicorn, LangChain + LangGraph, Groq (`llama-3.3-70b-versatile`), Tavily (`TavilySearchResults`), SQLAlchemy 2.0 + `psycopg`
- **Frontend:** TypeScript, React 19, Vite, Tailwind CSS, `react-markdown` + GFM + KaTeX + syntax highlighting
- **Auth:** Clerk (`@clerk/clerk-react` + backend RS256 JWKS JWT verification). Placeholder keys automatically enable local dev mode.
- **Observability:** LangSmith tracing (`LANGSMITH_TRACING`, `LANGSMITH_API_KEY`, `LANGSMITH_ENDPOINT`) for full LangGraph run trees
- **Database:** PostgreSQL — local Docker container for dev, AWS RDS-compatible via `DATABASE_URL`
- **Deployment:** Dockerfiles for backend & frontend (nginx reverse proxy with SSE buffering disabled), `docker-compose.yml`, `/api/health`

## Quick Start

### 1. Configure `.env`

```powershell
Copy-Item .env.example .env
```

Fill in:
- `GROQ_API_KEY` — required for generating blogs
- `TAVILY_API_KEY` — required for `hybrid` / `open_book` research modes
- `VITE_CLERK_PUBLISHABLE_KEY` / `CLERK_SECRET_KEY` — leave as placeholders for local dev mode, or paste real Clerk keys to enforce JWT auth
- `DATABASE_URL` — defaults to local Docker Postgres; point to your AWS RDS connection string (e.g. with `?sslmode=require`) in production
- `LANGSMITH_API_KEY` — optional but recommended; with `LANGSMITH_TRACING=true`, each job is traced end-to-end in LangSmith (set `LANGSMITH_ENDPOINT` to your workspace's regional API URL, e.g. `https://eu.api.smith.langchain.com`; `LANGSMITH_AGENT_ID` + `LANGSMITH_AGENT_ENVIRONMENT` can replace `LANGSMITH_PROJECT` for agent-based routing)

### 2. Run everything with Docker Compose

```powershell
docker compose up --build
```

- Frontend: http://localhost:3000
- Backend API: http://localhost:8000
- Health check: http://localhost:8000/api/health
- PostgreSQL: `localhost:5432`

### 3. Run locally without Dockerizing app code

Start PostgreSQL via Docker:

```powershell
docker compose up -d postgres
```

Backend:

```powershell
.venv\Scripts\activate
cd backend
uvicorn app.main:app --reload --port 8000
```

Frontend (in a second terminal):

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173 (proxies `/api` to `http://localhost:8000`).

## Verification & Tests

```powershell
# Backend contract tests (mocked Groq/Tavily + SQLite)
.venv\Scripts\python -m pytest backend\tests -v

# Frontend typecheck & production build
npm --prefix frontend run typecheck
npm --prefix frontend run build
```

## API Surface

- `GET /api/health` — service, DB, auth mode, Groq model, and LangSmith tracing status
- `POST /api/jobs` — `{ topic, as_of?, recency_days? }` → starts LangGraph job
- `GET /api/jobs` — list jobs for current user
- `GET /api/jobs/{job_id}` — full job state (mode, queries, evidence, plan, sections, markdown)
- `GET /api/jobs/{job_id}/events?after=<id>` — fetch-friendly SSE stream backed by PostgreSQL `job_events`
- `DELETE /api/jobs/{job_id}` — delete job & blog
- `GET /api/blogs/{job_id}` — final blog record
- `GET /api/blogs/{job_id}/download` — `text/markdown` attachment

## AWS Deployment Notes

- Swap `DATABASE_URL` to your AWS RDS PostgreSQL endpoint (append `?sslmode=require` if enforcing TLS).
- Run the backend container on ECS/Fargate or App Runner behind an ALB with `/api/health` as the health check.
- Serve the built frontend via S3 + CloudFront or the nginx container; build with `VITE_API_BASE_URL` and `VITE_CLERK_PUBLISHABLE_KEY` build args.
- For SSE behind CloudFront/ALB, ensure idle timeouts and response buffering are configured appropriately (`X-Accel-Buffering: no` is already sent).

## Deferred Work

- `ImageSpec` / `GlobalImagePlan` schemas and `decide_images` / `generate_and_place_images` subgraph nodes.
- Real-key end-to-end verification against live Groq, Tavily, Clerk, and Postgres/RDS instances.
