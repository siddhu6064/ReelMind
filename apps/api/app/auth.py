"""
Clerk JWT verification for FastAPI.
Every protected route calls get_current_user() as a dependency.
"""
import time
from typing import Any

import httpx
import jwt
import structlog
from fastapi import HTTPException, Request, status
from jwt import PyJWKClient

from app.config import settings

logger = structlog.get_logger(__name__)

# Clerk JWKS endpoint — fetches public keys to verify JWTs
_CLERK_JWKS_URL = f"https://api.clerk.dev/v1/jwks"
_jwks_client: PyJWKClient | None = None


def _get_jwks_client() -> PyJWKClient:
    global _jwks_client
    if _jwks_client is None:
        _jwks_client = PyJWKClient(_CLERK_JWKS_URL, cache_keys=True)
    return _jwks_client


def _extract_bearer_token(request: Request) -> str:
    """Extract and validate Bearer token from Authorization header."""
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing or invalid Authorization header",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return auth_header.removeprefix("Bearer ").strip()


def verify_jwt(token: str) -> dict[str, Any]:
    """
    Verify a Clerk-issued JWT.
    Returns the decoded payload containing 'sub' (Clerk user ID).
    Raises HTTP 401 on any verification failure.
    """
    try:
        jwks_client = _get_jwks_client()
        signing_key = jwks_client.get_signing_key_from_jwt(token)

        payload = jwt.decode(
            token,
            signing_key.key,
            algorithms=["RS256"],
            options={"verify_exp": True},
        )

        # Reject if token is expired (belt + suspenders on top of jwt lib)
        if payload.get("exp", 0) < time.time():
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Token expired",
            )

        return payload

    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token expired",
        )
    except jwt.InvalidTokenError as e:
        logger.warning("invalid_jwt", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token",
        )
    except Exception as e:
        logger.error("jwt_verification_failed", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication failed",
        )


async def get_clerk_user_id(request: Request) -> str:
    """
    FastAPI dependency: returns the Clerk user ID from a verified JWT.
    Use as: clerk_id: str = Depends(get_clerk_user_id)
    """
    token = _extract_bearer_token(request)
    payload = verify_jwt(token)
    clerk_id: str = payload.get("sub", "")
    if not clerk_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token: missing subject",
        )
    return clerk_id
