import secrets

from fastapi import Header, HTTPException

from app.core.config import settings


async def require_api_key(x_api_key: str = Header(default="")):
    # compare_digest avoids timing attacks (comparison takes constant time)
    if not secrets.compare_digest(x_api_key, settings.api_key):
        raise HTTPException(401, "Invalid or missing API key")