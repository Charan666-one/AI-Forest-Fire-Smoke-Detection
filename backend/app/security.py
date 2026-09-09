"""Optional API-key authentication for inference endpoints."""

import secrets

from fastapi import Header, HTTPException, Request, status


async def require_api_key(
    request: Request,
    x_api_key: str | None = Header(default=None),
) -> None:
    """Enforce the shared-secret API key when one is configured.

    When ``API_KEY`` is unset (the development default) this is a no-op, so
    local usage stays frictionless. In production, set ``API_KEY`` and the
    inference endpoints require a matching ``X-API-Key`` header.
    """
    settings = request.app.state.settings
    if not settings.api_key:
        return
    # Constant-time comparison to avoid timing side channels.
    if not x_api_key or not secrets.compare_digest(x_api_key, settings.api_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
            headers={"WWW-Authenticate": "API-Key"},
        )
