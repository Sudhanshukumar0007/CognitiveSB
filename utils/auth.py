"""Authentication and session ownership.

SEC-01: identity comes ONLY from a verified Supabase JWT. The old code fell back
to a client-supplied `X-User-Id` header (and silently did so whenever the secret
was missing or PyJWT failed to import), which let anyone impersonate any user.

Supports both Supabase signing schemes:
* legacy HS256 shared secret  (SUPABASE_JWT_SECRET)
* asymmetric RS256/ES256 keys (SUPABASE_URL -> JWKS endpoint), used by newer projects.
The algorithm list is fixed per key type, so a token cannot choose a weaker path
(no "alg confusion").
"""

from __future__ import annotations

import functools
import logging
import threading
import uuid
from collections.abc import Callable
from typing import Any

import jwt
from flask import g, jsonify, request

import db
from config import get_settings

log = logging.getLogger(__name__)

_ASYMMETRIC_ALGS = {"RS256", "ES256"}
_jwks_client: jwt.PyJWKClient | None = None
_jwks_lock = threading.Lock()


class AuthError(Exception):
    pass


def _jwks() -> jwt.PyJWKClient:
    global _jwks_client
    if _jwks_client is None:
        with _jwks_lock:
            if _jwks_client is None:
                url = f"{get_settings().supabase_url}/auth/v1/.well-known/jwks.json"
                _jwks_client = jwt.PyJWKClient(url, lifespan=600, timeout=5)
    return _jwks_client


def verify_token(token: str) -> str:
    """Return the user id (`sub`) of a valid Supabase access token, else raise AuthError."""
    settings = get_settings()
    options = {"require": ["exp", "sub"]}
    try:
        alg = jwt.get_unverified_header(token).get("alg")
        if alg == "HS256":
            if not settings.supabase_jwt_secret:
                raise AuthError("HS256 tokens are not accepted (no SUPABASE_JWT_SECRET configured)")
            payload = jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                audience=settings.jwt_audience,
                options=options,
                leeway=30,
            )
        elif isinstance(alg, str) and alg in _ASYMMETRIC_ALGS:
            if not settings.supabase_url:
                raise AuthError("asymmetric tokens are not accepted (no SUPABASE_URL configured)")
            key = _jwks().get_signing_key_from_jwt(token).key
            payload = jwt.decode(
                token,
                key,
                algorithms=[alg],
                issuer=f"{settings.supabase_url}/auth/v1",
                audience=settings.jwt_audience,
                options=options,
                leeway=30,
            )
        else:
            raise AuthError(f"unsupported token algorithm {alg!r}")
    except jwt.PyJWTError as exc:
        raise AuthError(str(exc)) from exc
    sub = payload.get("sub")
    if not isinstance(sub, str) or not sub:
        raise AuthError("token has no subject")
    return sub


def _unauthorized():
    return jsonify({"error": "unauthorized", "message": "Authentication required"}), 401


def authenticate_request():
    """before_request hook: sets g.user_id or returns 401."""
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        return _unauthorized()
    try:
        g.user_id = verify_token(header[7:].strip())
    except AuthError as exc:
        log.info("rejected token: %s", exc)
        return _unauthorized()
    return None


def current_user_id() -> str:
    user_id = getattr(g, "user_id", None)
    if not user_id:  # should be impossible behind authenticate_request
        raise AuthError("no authenticated user")
    return user_id


def _not_found():
    # 404 (not 403) for sessions the caller does not own, so ids cannot be probed.
    return jsonify({"error": "not_found", "message": "Session not found"}), 404


def load_owned_session(session_id: Any) -> tuple[dict | None, Any]:
    """Return (session, None) if it exists AND belongs to the caller, else (None, error_response).

    SEC-04: sessions without an owner are never accessible.
    """
    try:
        session_id = str(uuid.UUID(str(session_id)))
    except (ValueError, TypeError):
        return None, _not_found()
    session = db.get_session(session_id)
    if session is None or not session.get("user_id") or session["user_id"] != current_user_id():
        return None, _not_found()
    return session, None


def owned_session(view: Callable) -> Callable:
    """Decorator for routes with a <session_id> URL parameter; passes `session` instead."""

    @functools.wraps(view)
    def wrapper(session_id: str, *args, **kwargs):
        session, err = load_owned_session(session_id)
        if err:
            return err
        return view(session, *args, **kwargs)

    return wrapper
