"""Flask application factory.

Run locally:      python app.py            (or: flask --app app run)
Run in production: gunicorn -c gunicorn.conf.py "app:create_app()"
"""

from __future__ import annotations

import logging
import re
import uuid

from flask import Flask, g, jsonify, request
from flask_cors import CORS
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix

import db
from config import get_settings
from utils.auth import authenticate_request
from utils.limiter import limiter
from utils.observability import configure_logging, init_sentry, request_id_var
from utils.task_runner import QueueUnavailable

log = logging.getLogger(__name__)

# Endpoints reachable without a token. Everything else under /api requires auth (SEC-04).
PUBLIC_ENDPOINTS = {"sessions.health", "sessions.ready"}
_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def _register_blueprints(app: Flask) -> None:
    from routes.chat import chat_bp
    from routes.fact import fact_bp
    from routes.flashcards import flashcards_bp
    from routes.graph import graph_bp
    from routes.notes import notes_bp
    from routes.quiz import quiz_bp
    from routes.sessions import sessions_bp
    from routes.task_status import tasks_bp
    from routes.upload import upload_bp

    for blueprint in (upload_bp, chat_bp, graph_bp, flashcards_bp, quiz_bp, notes_bp, sessions_bp, fact_bp, tasks_bp):
        app.register_blueprint(blueprint, url_prefix="/api")


def _register_error_handlers(app: Flask) -> None:
    # REL-01: HTTP errors keep their real status code (404 stays 404, 413 stays 413).
    @app.errorhandler(HTTPException)
    def http_error(exc: HTTPException):
        code = exc.code or 500
        name = (exc.name or "error").lower().replace(" ", "_")
        message = exc.description if code < 500 else "Internal server error"
        if code == 413:
            message = f"File too large (max {get_settings().max_upload_bytes / 1048576:g} MB)"
        return jsonify({"error": name, "message": message, "request_id": request_id_var.get()}), code

    @app.errorhandler(QueueUnavailable)
    def queue_unavailable(exc: QueueUnavailable):
        return jsonify({"error": "service_unavailable", "message": str(exc), "request_id": request_id_var.get()}), 503

    # SEC-09: unexpected errors are logged with a request id; clients get no internals.
    @app.errorhandler(Exception)
    def unhandled(exc: Exception):
        log.exception("unhandled error on %s %s", request.method, request.path)
        return jsonify(
            {"error": "server_error", "message": "Internal server error", "request_id": request_id_var.get()}
        ), 500


def _register_request_hooks(app: Flask) -> None:
    @app.before_request
    def assign_request_id():
        incoming = request.headers.get("X-Request-Id", "")
        rid = incoming if _REQUEST_ID.match(incoming) else uuid.uuid4().hex
        g.request_id = rid
        request_id_var.set(rid)

    # Registered BEFORE limiter.init_app so rate-limit keys can use g.user_id.
    @app.before_request
    def require_auth():
        if request.method == "OPTIONS" or not request.path.startswith("/api/"):
            return None
        if request.endpoint in PUBLIC_ENDPOINTS:
            return None
        return authenticate_request()

    @app.after_request
    def security_headers(response):
        # SEC-14: the API only serves JSON / SSE, so lock it down completely.
        response.headers["X-Request-Id"] = getattr(g, "request_id", "-")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
        if request.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        if get_settings().is_production:
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return response


def create_app() -> Flask:
    settings = get_settings()
    settings.validate()  # CFG-02: refuse to boot with missing/unsafe configuration
    configure_logging(settings.log_level, settings.log_json)
    init_sentry(settings.sentry_dsn, settings.app_env, settings.app_version)

    if not settings.is_production:
        db.migrate()  # production runs `python -m db migrate` as a release step (DEP-07)

    app = Flask(__name__)
    # SEC-06: Werkzeug rejects oversized bodies with 413 before reading them.
    app.config["MAX_CONTENT_LENGTH"] = settings.max_upload_bytes + 1024 * 1024  # + multipart overhead
    app.config["RATELIMIT_STORAGE_URI"] = settings.rate_limit_storage_uri
    app.config["RATELIMIT_DEFAULT"] = settings.rate_limit_default
    app.config["RATELIMIT_HEADERS_ENABLED"] = True

    if settings.trusted_proxy_hops:
        # Correct client IP / scheme behind nginx (rate limiting, HSTS, logs).
        hops = settings.trusted_proxy_hops
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=hops, x_proto=hops, x_host=hops)

    # SEC-10: origins come from config; no blanket "*" on any response.
    CORS(
        app,
        resources={r"/api/*": {"origins": settings.cors_origins}},
        allow_headers=["Authorization", "Content-Type", "X-Request-Id"],
        expose_headers=["X-Request-Id", "Retry-After"],
        max_age=600,
    )

    _register_request_hooks(app)
    limiter.init_app(app)
    _register_blueprints(app)
    for endpoint in PUBLIC_ENDPOINTS:
        limiter.exempt(app.view_functions[endpoint])
    _register_error_handlers(app)
    log.info("ShadowByte API started (env=%s, version=%s)", settings.app_env, settings.app_version)
    return app


if __name__ == "__main__":
    create_app().run(host="127.0.0.1", port=5000, debug=get_settings().debug, threaded=True)
