from __future__ import annotations

from flask import Blueprint, jsonify

import db
from celery_app import celery
from utils.auth import current_user_id

tasks_bp = Blueprint("tasks", __name__)

GENERIC_FAILURE = "Processing failed. Please try again."


@tasks_bp.route("/task/<task_id>", methods=["GET"])
def task_status(task_id: str):
    # SEC-05: only the user who started a task may read its state/result.
    task = db.get_task(task_id)
    if task is None or task["user_id"] != current_user_id():
        return jsonify({"error": "not_found", "message": "Task not found"}), 404

    result = celery.AsyncResult(task_id)
    state = result.state
    if state == "SUCCESS":
        return jsonify({"state": "success", "result": result.result})
    if state == "FAILURE":
        # SEC-09: never return raw exception text. Ingestion failures carry a
        # user-safe message on the session row (set by the task).
        message = GENERIC_FAILURE
        if task["session_id"]:
            session = db.get_session(task["session_id"])
            if session and session.get("error"):
                message = session["error"]
        return jsonify({"state": "failure", "error": message})
    return jsonify({"state": state.lower()})
