"""LangSmith tracing configuration tests (modern LANGSMITH_* variables only)."""
from __future__ import annotations

import os

import pytest

from app.config import Settings, get_settings
from app.observability import LANGSMITH_ENDPOINTS, LEGACY_LANGSMITH_VARS, configure_tracing

_ENV_VARS = (
    "LANGSMITH_TRACING",
    "LANGSMITH_API_KEY",
    "LANGSMITH_ENDPOINT",
    "LANGSMITH_WORKSPACE_ID",
    "LANGSMITH_PROJECT",
    "LANGSMITH_AGENT_ID",
    "LANGSMITH_AGENT_ENVIRONMENT",
) + LEGACY_LANGSMITH_VARS


@pytest.fixture(autouse=True)
def clean_langsmith_env(monkeypatch):
    # Ignore the local .env so tests never pick up real keys.
    monkeypatch.setitem(Settings.model_config, "env_file", ())
    for name in _ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_tracing_disabled_without_real_api_key(monkeypatch):
    monkeypatch.setenv("LANGSMITH_API_KEY", "ls_your_langsmith_key_here")
    monkeypatch.setenv("LANGCHAIN_TRACING_V2", "true")
    monkeypatch.setenv("LANGCHAIN_ENDPOINT", "https://old.smith.langchain.com")
    get_settings.cache_clear()

    assert configure_tracing() is False
    assert os.environ["LANGSMITH_TRACING"] == "false"
    assert "LANGSMITH_API_KEY" not in os.environ
    for legacy in LEGACY_LANGSMITH_VARS:
        assert legacy not in os.environ


def test_tracing_uses_current_endpoint_and_cleans_legacy_vars(monkeypatch):
    monkeypatch.setenv("LANGSMITH_API_KEY", "lsv2_test_key_1234567890")
    monkeypatch.setenv("LANGSMITH_ENDPOINT", "eu")
    monkeypatch.setenv("LANGSMITH_WORKSPACE_ID", "ws-123")
    monkeypatch.setenv("LANGCHAIN_TRACING_V2", "false")
    monkeypatch.setenv("LANGCHAIN_PROJECT", "legacy-project")
    get_settings.cache_clear()

    assert configure_tracing() is True
    assert os.environ["LANGSMITH_TRACING"] == "true"
    assert os.environ["LANGSMITH_API_KEY"] == "lsv2_test_key_1234567890"
    assert os.environ["LANGSMITH_ENDPOINT"] == LANGSMITH_ENDPOINTS["eu"]
    assert os.environ["LANGSMITH_WORKSPACE_ID"] == "ws-123"
    assert os.environ["LANGSMITH_PROJECT"] == "blog-writing-agent"
    for legacy in LEGACY_LANGSMITH_VARS:
        assert legacy not in os.environ


def test_agent_addressing_excludes_project_destination(monkeypatch):
    monkeypatch.setenv("LANGSMITH_API_KEY", "lsv2_test_key_1234567890")
    monkeypatch.setenv("LANGSMITH_AGENT_ID", "blog-writing-agent")
    monkeypatch.setenv("LANGSMITH_AGENT_ENVIRONMENT", "LOCAL")
    get_settings.cache_clear()

    assert configure_tracing() is True
    assert os.environ["LANGSMITH_AGENT_ID"] == "blog-writing-agent"
    assert os.environ["LANGSMITH_AGENT_ENVIRONMENT"] == "local"
    assert "LANGSMITH_PROJECT" not in os.environ
    assert "LANGCHAIN_PROJECT" not in os.environ
