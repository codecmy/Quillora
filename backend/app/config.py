from __future__ import annotations

import base64
from functools import lru_cache
from typing import List

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"
    groq_temperature: float = 0.2

    # Web search
    tavily_api_key: str = ""

    # Clerk auth
    clerk_publishable_key: str = ""
    vite_clerk_publishable_key: str = ""
    clerk_secret_key: str = ""
    clerk_jwks_url: str = ""
    dev_auth_bypass: bool = False

    # Database (local Docker Postgres in dev, AWS RDS in prod).
    # In ECS/Fargate, set DB_HOST/DB_PORT/DB_NAME/DB_USER/DB_PASSWORD (injected from
    # Secrets Manager) instead of DATABASE_URL so no password appears in task definitions.
    database_url: str = ""
    db_host: str = "localhost"
    db_port: int = 5432
    db_name: str = "blogagent"
    db_user: str = "blogagent"
    db_password: str = ""
    db_sslmode: str = "require"

    # Server
    backend_host: str = "0.0.0.0"
    backend_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://localhost:3000"
    log_level: str = "INFO"

    # LangSmith observability (current LANGSMITH_* variables and regional endpoints)
    langsmith_tracing: bool = True
    langsmith_api_key: str = ""
    langsmith_endpoint: str = "https://api.smith.langchain.com"
    langsmith_workspace_id: str = ""
    langsmith_agent_id: str = ""
    langsmith_agent_environment: str = ""
    langsmith_project: str = "blog-writing-agent"

    @property
    def cors_origin_list(self) -> List[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def effective_publishable_key(self) -> str:
        return (self.clerk_publishable_key or self.vite_clerk_publishable_key).strip()

    @property
    def has_real_clerk_keys(self) -> bool:
        pk = self.effective_publishable_key
        sk = self.clerk_secret_key.strip()
        jwks = self.clerk_jwks_url.strip()

        def _real(value: str, prefixes: tuple[str, ...]) -> bool:
            return bool(value) and value.startswith(prefixes) and "replace_me" not in value and len(value) > 24

        return _real(jwks, ("https://",)) or _real(pk, ("pk_test_", "pk_live_")) or _real(sk, ("sk_test_", "sk_live_"))

    @property
    def auth_enforced(self) -> bool:
        """True when Clerk JWT verification is active; false only in local dev."""
        return self.has_real_clerk_keys and not self.dev_auth_bypass

    @property
    def langsmith_enabled(self) -> bool:
        """True when tracing is on and a real (non-placeholder) API key is configured."""
        key = self.langsmith_api_key.strip().lower()
        placeholder = "your_langsmith_key" in key or "replace_me" in key
        return self.langsmith_tracing and bool(key) and not placeholder

    @property
    def resolved_database_url(self) -> str:
        """Explicit DATABASE_URL wins; otherwise build it from discrete DB_* vars."""
        if self.database_url.strip():
            return self.database_url.strip()
        if not self.db_password:
            return ""
        from urllib.parse import quote_plus

        user = quote_plus(self.db_user)
        password = quote_plus(self.db_password)
        ssl = f"?sslmode={self.db_sslmode}" if self.db_sslmode else ""
        return (
            f"postgresql+psycopg://{user}:{password}"
            f"@{self.db_host}:{self.db_port}/{self.db_name}{ssl}"
        )

    def resolved_jwks_url(self) -> str:
        if self.clerk_jwks_url.strip() and "replace_me" not in self.clerk_jwks_url:
            return self.clerk_jwks_url.strip()
        pk = self.effective_publishable_key
        if pk.startswith(("pk_test_", "pk_live_")) and "replace_me" not in pk:
            encoded = pk.split("_", 2)[-1]
            padded = encoded + "=" * (-len(encoded) % 4)
            try:
                frontend_api = base64.urlsafe_b64decode(padded).decode("utf-8").rstrip("$")
                if frontend_api:
                    return f"https://{frontend_api}/.well-known/jwks.json"
            except Exception:
                pass
        raise RuntimeError(
            "Clerk JWKS URL could not be derived. Set CLERK_JWKS_URL or a valid "
            "CLERK_PUBLISHABLE_KEY (or use DEV_AUTH_BYPASS=true for local development)."
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
