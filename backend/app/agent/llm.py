from __future__ import annotations

from langchain_groq import ChatGroq

from app.config import get_settings


def get_llm() -> ChatGroq:
    """Groq chat model used by every node of the exact LangGraph workflow."""
    settings = get_settings()
    api_key = settings.groq_api_key.strip()
    if not api_key or "your_groq_key" in api_key:
        raise RuntimeError(
            "GROQ_API_KEY is not configured. Copy .env.example to .env and set your Groq key."
        )
    return ChatGroq(
        model=settings.groq_model,
        api_key=api_key,
        temperature=settings.groq_temperature,
        # Groq on-demand tiers enforce a strict TPM limit; retry 429s with
        # backoff instead of failing the whole workflow on a transient burst.
        max_retries=8,
    )
