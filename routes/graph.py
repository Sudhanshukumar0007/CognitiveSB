from flask import Blueprint, jsonify

from routes.common import start_generation
from utils.auth import owned_session
from utils.limiter import generate_limit, limiter

graph_bp = Blueprint("graph", __name__)


@graph_bp.route("/graph/<session_id>", methods=["GET"])
@owned_session
def get_graph(session):
    return jsonify(session.get("graph") or {"nodes": [], "links": []})


@graph_bp.route("/graph/generate/<session_id>", methods=["POST"])
@limiter.limit(generate_limit)
@owned_session
def generate_graph(session):
    from tasks import generate_graph_task

    return start_generation(generate_graph_task, session, "graph")
