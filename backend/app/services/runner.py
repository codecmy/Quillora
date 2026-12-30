"""Background job execution, PostgreSQL persistence, and SSE event log."""
from __future__ import annotations

import asyncio
import json
import logging
import uuid
from collections.abc import AsyncGenerator
from datetime import date
from typing import Any, Callable

from langsmith import traceable
from sqlalchemy.orm import Session

from app.agent.graph import app as graph_app
from app.db import SessionLocal
from app.models import Blog, Job, JobEvent, utcnow
from app.observability import configure_tracing

logger = logging.getLogger(__name__)

_BACKGROUND_TASKS: set[asyncio.Task] = set()
TERMINAL_STATUSES = {"completed", "failed"}


def recover_interrupted_jobs() -> None:
    """Fail jobs left queued/running by a backend restart so SSE streams terminate."""
    db: Session = SessionLocal()
    try:
        stale = db.query(Job).filter(Job.status.in_(("queued", "running"))).all()
        for job in stale:
            job.status = "failed"
            job.error = "Interrupted by backend restart"
            job.finished_at = utcnow()
            db.add(
                JobEvent(
                    job_id=job.id,
                    node="runner",
                    status="error",
                    message=job.error,
                )
            )
        if stale:
            db.commit()
    except Exception:
        logger.exception("Failed to recover interrupted jobs")
        db.rollback()
    finally:
        db.close()


def _record_event(
    job_id: str,
    node: str,
    status: str,
    message: str,
    payload: dict[str, Any] | None = None,
) -> None:
    db: Session = SessionLocal()
    try:
        db.add(
            JobEvent(
                job_id=job_id,
                node=node,
                status=status,
                message=message,
                payload=payload,
            )
        )
        db.commit()
    except Exception:
        logger.exception("Failed to persist job event for %s", job_id)
        db.rollback()
    finally:
        db.close()


def make_emitter(job_id: str) -> Callable[..., None]:
    def emit(node: str, status: str, message: str, payload: dict[str, Any] | None = None) -> None:
        _record_event(job_id, node, status, message, payload)

    return emit


def _json_safe(value: Any) -> Any:
    """Convert Pydantic models / tuples into JSON-serializable structures for Postgres JSONB."""
    if hasattr(value, "model_dump"):
        return value.model_dump()
    if isinstance(value, (list, tuple)):
        return [_json_safe(v) for v in value]
    if isinstance(value, dict):
        return {str(k): _json_safe(v) for k, v in value.items()}
    return value


def create_job(db: Session, owner_user_id: str, topic: str, as_of: str | None, recency_days: int) -> Job:
    job = Job(
        id=str(uuid.uuid4()),
        owner_user_id=owner_user_id,
        topic=topic.strip(),
        as_of=as_of or date.today().isoformat(),
        recency_days=recency_days,
        status="queued",
    )
    db.add(job)
    db.add(
        JobEvent(
            job_id=job.id,
            node="runner",
            status="queued",
            message="Job queued for the blog-writing agent.",
            payload={"topic": job.topic, "as_of": job.as_of, "recency_days": job.recency_days},
        )
    )
    db.commit()
    db.refresh(job)

    configure_tracing()
    task = asyncio.create_task(
        run_job(
            job.id,
            langsmith_extra={
                "run_id": uuid.UUID(job.id),
                "metadata": {
                    "job_id": job.id,
                    "owner_user_id": owner_user_id,
                    "topic": job.topic,
                    "as_of": job.as_of,
                    "recency_days": job.recency_days,
                },
                "tags": ["blog-writing-agent"],
            },
        )
    )
    _BACKGROUND_TASKS.add(task)
    task.add_done_callback(_BACKGROUND_TASKS.discard)
    return job


@traceable(name="blog_writing_job", run_type="chain")
async def run_job(job_id: str) -> None:
    emit = make_emitter(job_id)
    emit("runner", "running", "Starting LangGraph workflow...")

    db: Session = SessionLocal()
    try:
        job = db.get(Job, job_id)
        if job is None:
            logger.error("Job %s not found", job_id)
            return
        topic = job.topic
        owner_user_id = job.owner_user_id
        as_of = job.as_of
        recency_days = job.recency_days
        job.status = "running"
        job.started_at = utcnow()
        db.commit()
    except Exception:
        logger.exception("Failed to initialize job %s", job_id)
        db.rollback()
        emit("runner", "error", "Failed to initialize job.")
        return
    finally:
        db.close()

    initial_state: dict[str, Any] = {
        "topic": topic,
        "mode": "",
        "needs_research": False,
        "queries": [],
        "evidence": [],
        "plan": None,
        "as_of": as_of,
        "recency_days": recency_days,
        "sections": [],
        "merged_md": "",
        "final": "",
    }
    # Bound parallel section workers so fanout does not burst past Groq's
    # on-demand tokens-per-minute limit; ChatGroq also retries 429s.
    # Metadata/tags flow into every nested LangGraph and LLM trace in LangSmith.
    config = {
        "configurable": {"thread_id": job_id, "emit": emit},
        "max_concurrency": 2,
        "run_name": "blog_writing_graph",
        "metadata": {"job_id": job_id, "owner_user_id": owner_user_id, "topic": topic},
        "tags": ["blog-writing-agent"],
    }

    try:
        final_state = await graph_app.ainvoke(initial_state, config=config)

        plan = final_state.get("plan")
        final_md = final_state.get("final") or final_state.get("merged_md") or ""
        sections = _json_safe(final_state.get("sections", []))
        title = plan.blog_title if plan and hasattr(plan, "blog_title") else topic

        db = SessionLocal()
        try:
            job = db.get(Job, job_id)
            if job is not None:
                job.mode = final_state.get("mode", "")
                job.needs_research = bool(final_state.get("needs_research", False))
                job.queries = _json_safe(final_state.get("queries", []))
                job.evidence = _json_safe(final_state.get("evidence", []))
                job.plan = _json_safe(plan) if plan is not None else None
                job.sections = sections
                job.merged_md = final_md

                blog = Blog(
                    id=str(uuid.uuid4()),
                    job_id=job_id,
                    owner_user_id=job.owner_user_id,
                    title=title,
                    markdown=final_md,
                    section_count=len(sections),
                    word_count=len(final_md.split()),
                )
                db.add(blog)
                job.status = "completed"
                job.finished_at = utcnow()
                db.commit()
        except Exception:
            logger.exception("Failed to persist results for job %s", job_id)
            db.rollback()
            raise
        finally:
            db.close()

        emit(
            "runner",
            "done",
            f"Blog completed: {title}",
            {"title": title, "section_count": len(sections), "word_count": len(final_md.split())},
        )
    except Exception as exc:
        logger.exception("Job %s failed", job_id)
        db = SessionLocal()
        try:
            job = db.get(Job, job_id)
            if job is not None:
                job.status = "failed"
                job.error = str(exc)
                job.finished_at = utcnow()
                db.commit()
        finally:
            db.close()
        emit("runner", "error", f"Workflow failed: {exc}", {"error": str(exc)})


def _sse_event(ev: JobEvent) -> str:
    payload = {
        "id": ev.id,
        "job_id": ev.job_id,
        "node": ev.node,
        "status": ev.status,
        "message": ev.message,
        "payload": ev.payload,
        "created_at": ev.created_at.isoformat(),
    }
    return f"id: {ev.id}\nevent: node\ndata: {json.dumps(payload)}\n\n"


async def stream_job_events(
    job_id: str,
    after: int = 0,
    poll_interval: float = 0.4,
) -> AsyncGenerator[str, None]:
    """SSE generator reading durable events from PostgreSQL (safe across reconnects/workers)."""
    cursor = after
    idle_polls = 0

    while True:
        db: Session = SessionLocal()
        try:
            job = db.get(Job, job_id)
            if job is None:
                yield f"event: error\ndata: {json.dumps({'detail': 'Job not found'})}\n\n"
                return
            events = (
                db.query(JobEvent)
                .filter(JobEvent.job_id == job_id, JobEvent.id > cursor)
                .order_by(JobEvent.id)
                .all()
            )
            status_value = job.status
        finally:
            db.close()

        for ev in events:
            cursor = ev.id
            yield _sse_event(ev)
            idle_polls = 0

        if status_value in TERMINAL_STATUSES:
            # The runner commits terminal status before emitting its final
            # event; drain any events written after the query above.
            db = SessionLocal()
            try:
                tail = (
                    db.query(JobEvent)
                    .filter(JobEvent.job_id == job_id, JobEvent.id > cursor)
                    .order_by(JobEvent.id)
                    .all()
                )
            finally:
                db.close()
            for ev in tail:
                yield _sse_event(ev)
            yield f"event: done\ndata: {json.dumps({'status': status_value})}\n\n"
            return

        idle_polls += 1
        if idle_polls >= 25:  # ~10s heartbeat
            yield ": keepalive\n\n"
            idle_polls = 0
        await asyncio.sleep(poll_interval)
