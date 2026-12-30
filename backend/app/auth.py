from __future__ import annotations

import logging
from functools import lru_cache

import jwt
from fastapi import Header, HTTPException, Request, status

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)


@lru_cache(maxsize=4)
def _jwks_client(jwks_url: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(jwks_url, cache_keys=True, lifespan=3600)


def verify_clerk_token(token: str, settings: Settings) -> str:
    """Verify a Clerk-issued session JWT and return its subject (Clerk user ID)."""
    jwks_url = settings.resolved_jwks_url()
    try:
        signing_key = _jwks_client(jwks_url).get_signing_key_from_jwt(token)
        claims = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            options={"verify_aud": False},
        )
    except Exception as exc:
        logger.warning("Clerk token verification failed: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired Clerk session token",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user_id = claims.get("sub")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token missing subject")
    return str(user_id)


def get_current_user_id(
    request: Request,
    authorization: str | None = Header(default=None),
    x_dev_user: str | None = Header(default=None),
) -> str:
    settings = get_settings()

    if not settings.auth_enforced:
        if not getattr(request.state, "dev_auth_warned", False):
            logger.warning(
                "Clerk auth is not configured (placeholders or DEV_AUTH_BYPASS=true); "
                "using local dev user. Set real Clerk keys to enforce JWT verification."
            )
            request.state.dev_auth_warned = True
        return (x_dev_user or "dev-user").strip()[:255]

    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Bearer token",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return verify_clerk_token(authorization.split(" ", 1)[1].strip(), settings)
