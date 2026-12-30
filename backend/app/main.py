from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.observability import configure_tracing

# Sync LangSmith settings before LangChain/LangGraph modules initialize tracers.
configure_tracing()

from app.api import blogs, jobs  # noqa: E402
from app.db import engine, get_db, init_db  # noqa: E402
from app.schemas import HealthOut  # noqa: E402
from app.services.runner import recover_interrupted_jobs  # noqa: E402


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure_tracing()
    init_db()
    recover_interrupted_jobs()
    yield
    engine.dispose()


app = FastAPI(
    title="Blog Writing Agent API",
    description="LangGraph-powered technical blog generator (Groq + Tavily + PostgreSQL + Clerk)",
    version="1.0.0",
    lifespan=lifespan,
)

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(jobs.router, prefix="/api")
app.include_router(blogs.router, prefix="/api")


@app.get("/api/health", response_model=HealthOut)
def health(db: Session = Depends(get_db)) -> HealthOut:
    try:
        db.execute(text("SELECT 1"))
        db_status = "ok"
    except Exception:
        db_status = "unavailable"
    return HealthOut(
        status="ok" if db_status == "ok" else "degraded",
        database=db_status,
        auth_mode="clerk" if settings.auth_enforced else "dev",
        groq_model=settings.groq_model,
        langsmith_enabled=settings.langsmith_enabled,
    )
