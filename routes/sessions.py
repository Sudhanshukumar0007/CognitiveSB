from __future__ import annotations

import logging

from flask import Blueprint, jsonify

import db
from celery_app import celery
from config import get_settings
from retrieval import vector_store
from utils.auth import current_user_id, owned_session

log = logging.getLogger(__name__)
sessions_bp = Blueprint("sessions", __name__)

# Routes in this set skip authentication (see app.PUBLIC_ENDPOINTS).
PUBLIC = {"sessions.health", "sessions.ready"}


@sessions_bp.route("/sessions", methods=["GET"])
def get_sessions():
    return jsonify({"sessions": db.list_sessions(current_user_id())})


def _purge_session(session_id: str) -> None:
    """DATA-06: remove every artefact of a session (rows, vectors). Upload files are
    already deleted after ingestion (REL-03)."""
    db.delete_session(session_id)
    vector_store.delete_session_index(session_id)


@sessions_bp.route("/sessions/<session_id>", methods=["DELETE"])
@owned_session
def delete_session(session):
    _purge_session(session["id"])
    return jsonify({"deleted": True})


# PRIV-01: let users erase all of their study data in one call.
@sessions_bp.route("/account/data", methods=["DELETE"])
def delete_account_data():
    session_ids = db.list_session_ids_for_user(current_user_id())
    for session_id in session_ids:
        _purge_session(session_id)
    log.info("deleted all data for a user: %s sessions", len(session_ids))
    return jsonify({"deleted_sessions": len(session_ids)})


@sessions_bp.route("/progress/<session_id>", methods=["GET"])
@owned_session
def progress(session):
    return jsonify(db.get_progress(session["id"]))


@sessions_bp.route("/health", methods=["GET"])
def health():
    """Liveness: the process is up."""
    return jsonify({"status": "ok", "version": get_settings().app_version})


@sessions_bp.route("/ready", methods=["GET"])
def ready():
    """REL-07 readiness: dependencies are reachable and the schema is current."""
    checks: dict[str, str] = {}
    try:
        db.ping()
        checks["database"] = "ok" if db.current_version() == db.LATEST_VERSION else "migration_pending"
    except Exception:
        log.exception("readiness: database check failed")
        checks["database"] = "error"
    try:
        with celery.connection_for_write() as conn:
            conn.ensure_connection(max_retries=1, timeout=2)
        checks["broker"] = "ok"
    except Exception:
        checks["broker"] = "error"
    healthy = all(value == "ok" for value in checks.values())
    if not healthy and get_settings().eager_tasks and checks.get("broker") == "error":
        # In dev the inline fallback makes a missing broker non-fatal.
        healthy = checks.get("database") == "ok"
    return jsonify({"status": "ok" if healthy else "degraded", "checks": checks}), 200 if healthy else 503
