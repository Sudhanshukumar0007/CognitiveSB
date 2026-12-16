"""Rate limiting (SEC-07).

Keyed by the authenticated user id (set by the auth before_request hook, which is
registered before the limiter), falling back to client IP for unauthenticated
routes. Storage is Redis in production so limits are shared across processes.
"""

from __future__ import annotations

from flask import g
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from config import get_settings


def _rate_key() -> str:
    user_id = getattr(g, "user_id", None)
    return f"user:{user_id}" if user_id else f"ip:{get_remote_address()}"


limiter = Limiter(key_func=_rate_key)


def chat_limit() -> str:
    return get_settings().rate_limit_chat


def generate_limit() -> str:
    return get_settings().rate_limit_generate


def upload_limit() -> str:
    return get_settings().rate_limit_upload
