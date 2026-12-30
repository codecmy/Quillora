"""LangSmith observability setup using the current LANGSMITH_* configuration.

LangChain/LangGraph pick up tracing from process environment variables, whereas
this app also reads `.env` via pydantic-settings. ``configure_tracing`` syncs
those settings into ``os.environ`` at startup so traces work both in Docker
(where ``env_file`` injects them) and when running uvicorn/pytest locally.
"""
from __future__ import annotations

import logging
import os

from app.config import get_settings

logger = logging.getLogger(__name__)

# Current LangSmith Cloud API endpoints (values for LANGSMITH_ENDPOINT).
# Avoid deprecated LANGCHAIN_ENDPOINT / legacy /runs endpoints.
LANGSMITH_ENDPOINTS: dict[str, str] = {
    "us": "https://api.smith.langchain.com",
    "eu": "https://eu.api.smith.langchain.com",
    "apac": "https://apac.api.smith.langchain.com",
    "aws-us": "https://aws.api.smith.langchain.com",
    "azure-us": "https://azure.api.smith.langchain.com",
}

LEGACY_LANGSMITH_VARS = (
    "LANGCHAIN_TRACING_V2",
    "LANGCHAIN_ENDPOINT",
    "LANGCHAIN_API_KEY",
    "LANGCHAIN_PROJECT",
    "LANGCHAIN_SESSION",
    "LANGCHAIN_RUNS_ENDPOINTS",
)


def _clear_sdk_env_caches() -> None:
    """LangSmith caches environment lookups; refresh them after syncing settings."""
    from langsmith import utils as ls_utils

    for fn in (ls_utils.get_env_var, ls_utils.get_tracer_project, ls_utils.get_host_url):
        cache_clear = getattr(fn, "cache_clear", None)
        if cache_clear is not None:
            cache_clear()


def _resolve_endpoint(value: str) -> str:
    value = value.strip()
    return LANGSMITH_ENDPOINTS.get(value.lower(), value or LANGSMITH_ENDPOINTS["us"]).rstrip("/")


def configure_tracing() -> bool:
    """Configure process env for LangSmith; return True when tracing is enabled."""
    settings = get_settings()
    for legacy in LEGACY_LANGSMITH_VARS:
        os.environ.pop(legacy, None)

    if not settings.langsmith_enabled:
        os.environ["LANGSMITH_TRACING"] = "false"
        os.environ.pop("LANGSMITH_API_KEY", None)
        _clear_sdk_env_caches()
        return False

    os.environ["LANGSMITH_TRACING"] = "true"
    os.environ["LANGSMITH_API_KEY"] = settings.langsmith_api_key.strip()
    endpoint = _resolve_endpoint(settings.langsmith_endpoint)
    os.environ["LANGSMITH_ENDPOINT"] = endpoint

    workspace_id = settings.langsmith_workspace_id.strip()
    if workspace_id:
        os.environ["LANGSMITH_WORKSPACE_ID"] = workspace_id
    else:
        os.environ.pop("LANGSMITH_WORKSPACE_ID", None)

    # Agent addressing (LANGSMITH_AGENT_ID + LANGSMITH_AGENT_ENVIRONMENT) is the
    # modern destination and must not be combined with a project name.
    agent_id = settings.langsmith_agent_id.strip()
    agent_env = settings.langsmith_agent_environment.strip().lower()
    if agent_id and agent_env:
        os.environ["LANGSMITH_AGENT_ID"] = agent_id
        os.environ["LANGSMITH_AGENT_ENVIRONMENT"] = agent_env
        os.environ.pop("LANGSMITH_PROJECT", None)
    else:
        os.environ.pop("LANGSMITH_AGENT_ID", None)
        os.environ.pop("LANGSMITH_AGENT_ENVIRONMENT", None)
        project = settings.langsmith_project.strip() or "blog-writing-agent"
        os.environ["LANGSMITH_PROJECT"] = project

    _clear_sdk_env_caches()
    logger.info("LangSmith tracing enabled (endpoint=%s)", endpoint)
    return True
