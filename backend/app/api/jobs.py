from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response, StreamingResponse
from sqlalchemy.orm import Session

from app.auth import get_current_user_id
from app.db import get_db
from app.models import Job
from app.schemas import JobCreate, JobOut
from app.services.runner import create_job, stream_job_events

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _get_owned_job(db: Session, job_id: str, user_id: str) -> Job:
    job = db.query(Job).filter(Job.id == job_id, Job.owner_user_id == user_id).first()
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    return job


@router.post("", response_model=JobOut, status_code=status.HTTP_201_CREATED)
async def create_blog_job(
    body: JobCreate,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> Job:
    return create_job(db, user_id, body.topic, body.as_of, body.recency_days)


@router.get("", response_model=list[JobOut])
def list_blog_jobs(
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
    limit: int = Query(default=50, ge=1, le=200),
) -> list[Job]:
    return (
        db.query(Job)
        .filter(Job.owner_user_id == user_id)
        .order_by(Job.created_at.desc())
        .limit(limit)
        .all()
    )


@router.get("/{job_id}", response_model=JobOut)
def get_blog_job(
    job_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> Job:
    return _get_owned_job(db, job_id, user_id)


@router.get("/{job_id}/events")
async def get_job_events(
    job_id: str,
    after: int = Query(default=0, ge=0),
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> StreamingResponse:
    _get_owned_job(db, job_id, user_id)
    return StreamingResponse(
        stream_job_events(job_id, after=after),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT, response_class=Response)
def delete_blog_job(
    job_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> Response:
    job = _get_owned_job(db, job_id, user_id)
    db.delete(job)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
