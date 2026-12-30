"""API contract & auth tests using SQLite and a mocked LangGraph runner."""
from __future__ import annotations

import os
import tempfile
import time
from unittest.mock import patch

# Configure SQLite before importing app modules.
_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp_db.name}"
os.environ["DEV_AUTH_BYPASS"] = "true"
os.environ["CLERK_PUBLISHABLE_KEY"] = "pk_test_replace_me"
os.environ["VITE_CLERK_PUBLISHABLE_KEY"] = "pk_test_replace_me"
os.environ["CLERK_SECRET_KEY"] = "sk_test_replace_me"

from fastapi.testclient import TestClient  # noqa: E402

from app.agent.schemas import EvidenceItem, Plan, Task  # noqa: E402
from app.config import Settings, get_settings  # noqa: E402
from app.db import init_db  # noqa: E402
from app.main import app  # noqa: E402

get_settings.cache_clear()
init_db()


def _mock_ainvoke_result():
    plan = Plan(
        blog_title="Test Blog Post",
        audience="Developers",
        tone="concise",
        blog_kind="explainer",
        constraints=[],
        tasks=[
            Task(
                id=1,
                title="Intro",
                goal="Introduce the topic.",
                bullets=["Point A", "Point B", "Point C"],
                target_words=150,
            )
        ],
    )
    return {
        "mode": "hybrid",
        "needs_research": True,
        "queries": ["test query"],
        "evidence": [EvidenceItem(title="Ref", url="https://example.com/ref")],
        "plan": plan,
        "sections": [(1, "## Intro\n\nHello world.")],
        "merged_md": "# Test Blog Post\n\n## Intro\n\nHello world.\n",
        "final": "# Test Blog Post\n\n## Intro\n\nHello world.\n",
    }


def test_health_endpoint():
    with TestClient(app) as client:
        res = client.get("/api/health")
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "ok"
        assert body["database"] == "ok"
        assert body["auth_mode"] == "dev"


def test_job_lifecycle_ownership_and_blog_download():
    async def fake_ainvoke(_state, config=None):
        emit = (config or {}).get("configurable", {}).get("emit")
        if emit:
            emit("router", "done", "Mode: hybrid", {"mode": "hybrid", "needs_research": True})
            emit("reducer", "done", "Merged 1 section.", {"word_count": 6})
        return _mock_ainvoke_result()

    with (
        patch("app.services.runner.graph_app.ainvoke", side_effect=fake_ainvoke),
        TestClient(app) as client,
    ):
        created = client.post(
            "/api/jobs",
            json={"topic": "FastAPI with LangGraph", "recency_days": 7},
            headers={"X-Dev-User": "alice"},
        )
        assert created.status_code == 201
        job_id = created.json()["id"]

        # Wait briefly for background task to complete
        detail = None
        for _ in range(30):
            res = client.get(f"/api/jobs/{job_id}", headers={"X-Dev-User": "alice"})
            assert res.status_code == 200
            detail = res.json()
            if detail["status"] in ("completed", "failed"):
                break
            time.sleep(0.05)

        assert detail is not None
        assert detail["status"] == "completed"
        assert detail["mode"] == "hybrid"
        assert detail["plan"]["blog_title"] == "Test Blog Post"

        # Ownership isolation: bob cannot see alice's job or blog
        assert client.get(f"/api/jobs/{job_id}", headers={"X-Dev-User": "bob"}).status_code == 404
        assert client.get(f"/api/blogs/{job_id}", headers={"X-Dev-User": "bob"}).status_code == 404

        # Blog retrieval & download
        blog_res = client.get(f"/api/blogs/{job_id}", headers={"X-Dev-User": "alice"})
        assert blog_res.status_code == 200
        assert blog_res.json()["title"] == "Test Blog Post"

        dl = client.get(f"/api/blogs/{job_id}/download", headers={"X-Dev-User": "alice"})
        assert dl.status_code == 200
        assert "text/markdown" in dl.headers["content-type"]
        assert "# Test Blog Post" in dl.text

        # SSE stream replays persisted events and closes with done
        with client.stream(
            "GET", f"/api/jobs/{job_id}/events?after=0", headers={"X-Dev-User": "alice"}
        ) as stream:
            payload = "".join(stream.iter_text())
        assert "event: node" in payload
        assert "event: done" in payload

        # Delete
        assert client.delete(f"/api/jobs/{job_id}", headers={"X-Dev-User": "alice"}).status_code == 204
        assert client.get(f"/api/jobs/{job_id}", headers={"X-Dev-User": "alice"}).status_code == 404


def test_clerk_jwks_derivation_and_auth_flags():
    import base64

    domain = "example-instance.clerk.accounts.dev$"
    encoded = base64.urlsafe_b64encode(domain.encode()).decode().rstrip("=")
    pk = f"pk_test_{encoded}"

    s = Settings(
        _env_file=None,
        vite_clerk_publishable_key=pk,
        clerk_publishable_key="",
        clerk_secret_key="",
        clerk_jwks_url="",
        dev_auth_bypass=False,
    )
    assert s.has_real_clerk_keys is True
    assert s.auth_enforced is True
    assert s.resolved_jwks_url() == "https://example-instance.clerk.accounts.dev/.well-known/jwks.json"

    s_placeholder = Settings(
        _env_file=None,
        vite_clerk_publishable_key="pk_test_replace_me",
        clerk_publishable_key="",
        clerk_secret_key="sk_test_replace_me",
        clerk_jwks_url="",
        dev_auth_bypass=False,
    )
    assert s_placeholder.has_real_clerk_keys is False
    assert s_placeholder.auth_enforced is False
