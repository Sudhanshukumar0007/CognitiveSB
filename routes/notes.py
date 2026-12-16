from flask import Blueprint, jsonify

from routes.common import start_generation
from utils.auth import owned_session
from utils.limiter import generate_limit, limiter

notes_bp = Blueprint("notes", __name__)


@notes_bp.route("/notes/<session_id>", methods=["GET"])
@owned_session
def get_notes(session):
    return jsonify(session.get("notes") or {"points": []})


@notes_bp.route("/notes/generate/<session_id>", methods=["POST"])
@limiter.limit(generate_limit)
@owned_session
def generate_notes(session):
    from tasks import generate_notes_task

    return start_generation(generate_notes_task, session, "notes")
