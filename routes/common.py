"""Shared helpers for routes that start background generation jobs."""

from __future__ import annotations

from flask import jsonify

from utils.auth import current_user_id
from utils.task_runner import enqueue


def require_ready(session: dict):
    if session.get("status") != "ready":
        return jsonify({"error": "not_ready", "message": "This document is still being processed"}), 409
    return None


def start_generation(task, session: dict, kind: str, **task_kwargs):
    """Queue `task` for the session; 202 + task_id, or 200 + result when run inline (dev)."""
    not_ready = require_ready(session)
    if not_ready:
        return not_ready
    task_id, result = enqueue(
        task,
        user_id=current_user_id(),
        session_id=session["id"],
        kind=kind,
        kwargs={"session_id": session["id"], **task_kwargs},
    )
    if result is not None:
        return jsonify(result), 200
    return jsonify({"task_id": task_id, "status": "processing"}), 202
