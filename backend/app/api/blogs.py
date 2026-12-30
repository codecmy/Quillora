from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.auth import get_current_user_id
from app.db import get_db
from app.models import Blog
from app.schemas import BlogOut

router = APIRouter(prefix="/blogs", tags=["blogs"])


def _get_owned_blog(db: Session, job_id: str, user_id: str) -> Blog:
    blog = db.query(Blog).filter(Blog.job_id == job_id, Blog.owner_user_id == user_id).first()
    if blog is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Blog not found")
    return blog


@router.get("/{job_id}", response_model=BlogOut)
def get_blog(
    job_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> Blog:
    return _get_owned_blog(db, job_id, user_id)


@router.get("/{job_id}/download")
def download_blog(
    job_id: str,
    user_id: str = Depends(get_current_user_id),
    db: Session = Depends(get_db),
) -> Response:
    blog = _get_owned_blog(db, job_id, user_id)
    safe_name = "".join(c if c.isalnum() or c in ("-", "_") else "-" for c in blog.title)[:80] or "blog"
    return Response(
        content=blog.markdown,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}.md"'},
    )
