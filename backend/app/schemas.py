from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class JobCreate(BaseModel):
    topic: str = Field(..., min_length=3, max_length=1000)
    as_of: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    recency_days: int = Field(default=7, ge=1, le=365)


class JobEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: str
    node: str
    status: str
    message: str
    payload: dict[str, Any] | None = None
    created_at: datetime


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    owner_user_id: str
    topic: str
    as_of: str
    recency_days: int
    status: str
    mode: str | None = None
    needs_research: bool = False
    queries: list[Any] = Field(default_factory=list)
    evidence: list[Any] = Field(default_factory=list)
    plan: dict[str, Any] | None = None
    sections: list[Any] = Field(default_factory=list)
    merged_md: str | None = None
    error: str | None = None
    created_at: datetime
    started_at: datetime | None = None
    finished_at: datetime | None = None


class BlogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    job_id: str
    title: str
    markdown: str
    section_count: int
    word_count: int
    created_at: datetime


class HealthOut(BaseModel):
    status: str
    database: str
    auth_mode: str
    groq_model: str
    langsmith_enabled: bool = False
