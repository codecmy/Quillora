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
- **Deployment:** Dockerfiles for backend & frontend (nginx reverse proxy with SSE buffering disabled), `docker-compose.yml`, `/api/health`, and AWS CDK (Python) stack for ECS + Fargate + RDS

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

## AWS Deployment (Python CDK + ECS Fargate + RDS)

The `infra/aws/` folder contains an **AWS CDK v2 Python app** that provisions the whole cloud environment:

- **VPC** (`10.0.0.0/16`): 2 public, 2 private app, 2 isolated data subnets; 1 NAT Gateway (dev) + VPC endpoints (S3, ECR, Secrets Manager, CloudWatch Logs) and a private Cloud Map namespace.
- **ECS + Fargate**: two services — `backend` (FastAPI/LangGraph, `:8000`, 0.5 vCPU / 1 GiB) and `frontend` (nginx serving the Vite SPA, `:80`, 0.25 vCPU / 512 MiB). Frontend nginx reaches the backend over private DNS (`backend.quillora.internal:8000`).
- **RDS PostgreSQL 16**: `db.t4g.micro`, 20 GiB gp3 (auto-scales to 50 GiB), encrypted, `rds.force_ssl=1`, private isolated subnets, 7-day backups.
- **ALB + CloudFront**: HTTPS at CloudFront's default `*.cloudfront.net` URL, `/api/*` routed to the backend target group (`/api/health` health check), everything else to the frontend. Caching/compression disabled on `/api/*` and `X-Accel-Buffering: no` set; ALB idle timeout 3600s and SSE keepalives every ~10s keep streams alive.
- **Secrets Manager**: CDK generates the RDS password into `quillora-dev/rds-postgres` and creates `quillora-dev/app-api-keys` with placeholders for `GROQ_API_KEY`, `TAVILY_API_KEY`, `CLERK_SECRET_KEY`, `LANGSMITH_API_KEY`. ECS injects them as environment variables at task start — no keys in images, task definitions, or Git.
- **ECR + CloudWatch**: one repo per service (last 10 images kept), log groups `/ecs/quillora-dev/{backend,frontend}`, and CPU / 5XX / low-storage alarms with an optional SNS email subscription.

### Prerequisites
- AWS account + AWS CLI v2 configured (`aws configure`, or an SSO profile)
- Docker Desktop running
- Node.js + CDK CLI (`npm install -g aws-cdk`), Python 3.11+

### Step 1 — Bootstrap CDK (once per account/region)
```powershell
cdk bootstrap aws://<ACCOUNT_ID>/<REGION>
```

### Step 2 — Install CDK dependencies and synthesize
```powershell
cd infra\aws
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
cdk synth
```
On macOS/Linux: `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt && cdk synth`.

### Step 3 — Deploy the AWS stack
```powershell
cdk deploy -c clerk_publishable_key="pk_live_..." -c alert_email="you@example.com"
```
`clerk_publishable_key` lets the backend derive your Clerk JWKS URL (`CLERK_JWKS_URL` can be set instead). Optional context keys (`env_name`, `vpc_cidr`, `langsmith_endpoint`, `langsmith_project`, `langsmith_workspace_id`, `langsmith_agent_id`, `langsmith_agent_environment`, `backend_image_tag`, `frontend_image_tag`) are documented in `infra/aws/README.md`.

Save the outputs: `CloudFrontUrl`, `BackendEcrUri`, `FrontendEcrUri`, `EcsClusterName`, `BackendServiceName`, `FrontendServiceName`, `DatabaseSecretName`, `AppSecretName`.

### Step 4 — Fill in your API keys
RDS credentials are already generated by CDK. Put your real third-party keys into the app secret (preserve all four keys):
```powershell
aws secretsmanager put-secret-value `
  --secret-id quillora-dev/app-api-keys `
  --secret-string '{"GROQ_API_KEY":"gsk_...","TAVILY_API_KEY":"tvly-...","CLERK_SECRET_KEY":"sk_live_...","LANGSMITH_API_KEY":"lsv2_..."}'
```
Until a real `LANGSMITH_API_KEY` is set, LangSmith tracing stays off (`replace_me` placeholder). Use `LANGSMITH_ENDPOINT=https://eu.api.smith.langchain.com` (or other regional URL) via `-c` if your workspace is not US.

### Step 5 — Build, push, and roll out both images
From `infra/aws` (with Docker running):
```powershell
.\deploy.ps1 -ClerkPublishableKey "pk_live_..." -Tag "v1"
```
macOS/Linux: `CLERK_PUBLISHABLE_KEY="pk_live_..." TAG="v1" ./deploy.sh`.

This logs into ECR, builds `backend/` and `frontend/` (with `VITE_API_BASE_URL=/api` and your Clerk publishable key baked into the SPA), pushes both images, registers new ECS task definitions, and rolls out both services. The frontend build arg **must** match the same Clerk instance as `CLERK_SECRET_KEY`.

### Step 6 — Verify
1. Open the `CloudFrontUrl` output (HTTPS) — the SPA should load.
2. Check `<CloudFrontUrl>/api/health`: expect `"status":"ok","database":"ok","auth_mode":"clerk"`, and `"langsmith_enabled":true` once a real LangSmith key is saved.
3. Create a blog job from the UI; watch the SSE pipeline. If events stall, check CloudWatch Logs `/ecs/quillora-dev/backend` and confirm the security group allows outbound 443 through NAT.
4. Inspect LangSmith for the `blog_writing_job` trace (root `trace_id` = job ID).

### Updating and tearing down
- **App changes only:** re-run `.\deploy.ps1 ...` (or `./deploy.sh`).
- **Infrastructure changes:** edit `infra/aws/`, run `cdk synth`, then `cdk deploy`.
- **Delete stack:** `cdk destroy` (ECR repositories are retained; RDS takes a final snapshot). Delete the retained ECR repos manually if you no longer need them.

> **Dev cost / hardening notes:** single NAT Gateway (~$30/mo), `db.t4g.micro` RDS (~$15/mo), two small Fargate tasks (~$15/mo), ALB + CloudFront (~$20–30/mo). The ALB currently accepts HTTP `:80` from the internet so CloudFront can reach it; for production, restrict its security group to CloudFront's `com.amazonaws.global.cloudfront.origin-facing` managed prefix list or terminate TLS on the ALB with ACM. Set `deletion_protection=True` and `multi_az=True` in `components/database.py` for production.

### Cloud deployment diagram (paste into eraser.io)
- **Architecture image:** [`AIBlogArchDiagram.png`](AIBlogArchDiagram.png) (repo root) — the high-level Quillora cloud architecture diagram.
- **Native Eraser DSL:** [`infra/aws/diagrams/quillora-aws.eraser`](infra/aws/diagrams/quillora-aws.eraser) — open [eraser.io](https://app.eraser.io), create a **Cloud Architecture** diagram, and paste the file contents into the DSL/import editor.
- **Mermaid alternative:** [`infra/aws/diagrams/quillora-aws.mmd`](infra/aws/diagrams/quillora-aws.mmd) — rendered below on GitHub and also importable into Eraser via "Import Mermaid".

```mermaid
flowchart TB
    User["User (HTTPS)"]
    subgraph AWS["AWS Cloud - QuilloraStack (Python CDK)"]
        CF["CloudFront HTTPS (default *.cloudfront.net)"]
        subgraph VPC["VPC 10.0.0.0/16"]
            ALB["ALB: /api/* to Backend, default to Frontend (idle 3600s)"]
            NAT["NAT Gateway (dev)"]
            FE["ECS Fargate: Frontend nginx:80"]
            BE["ECS Fargate: Backend FastAPI:8000 (LangGraph)"]
            RDS["RDS PostgreSQL 16 (TLS, encrypted)"]
            VPCE["VPC Endpoints (S3, ECR, Secrets, Logs)"]
        end
        SM["Secrets Manager (DB + API keys)"]
        ECR["ECR (backend + frontend)"]
        CW["CloudWatch Logs, Alarms, SNS"]
    end
    Ext["Groq / Tavily / Clerk / LangSmith"]
    User -->|HTTPS| CF --> ALB
    ALB -->|default| FE
    ALB -->|/api/*| BE
    FE -->|Cloud Map backend.quillora.internal:8000| BE
    BE -->|TLS 5432| RDS
    BE -->|secrets| SM
    BE -->|443 via NAT| Ext
    ECR --> FE
    ECR --> BE
    BE --> CW
    FE --> CW
    ALB --> CW
    RDS --> CW
```

## Deferred Work

- `ImageSpec` / `GlobalImagePlan` schemas and `decide_images` / `generate_and_place_images` subgraph nodes.
- Real-key end-to-end verification against live Groq, Tavily, Clerk, and Postgres/RDS instances.
