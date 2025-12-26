from __future__ import annotations

from slowapi import Limiter
from slowapi.util import get_remote_address
from jose import jwt, JWTError

from app.settings import settings

def user_or_ip_key_func(request):
    """
    Rate limit key:
    - If Authorization Bearer token exists and is valid -> key = "user:<sub>"
    - Else fallback -> "ip:<remote_address>"
    """
    auth = request.headers.get("authorization") or request.headers.get("Authorization")
    if auth and auth.lower().startswith("bearer "):
        token = auth.split(" ", 1)[1].strip()
        try:
            payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.JWT_ALGORITHM])
            sub = payload.get("sub")
            if sub:
                return f"user:{sub}"
        except JWTError:
            pass

    return f"ip:{get_remote_address(request)}"

limiter = Limiter(
    key_func=user_or_ip_key_func,
    default_limits=[settings.RATE_LIMIT_DEFAULT],
    storage_uri=settings.RATE_LIMIT_STORAGE_URL,
)
