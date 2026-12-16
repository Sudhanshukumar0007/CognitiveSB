from __future__ import annotations

import json
import logging
import threading

from flask import Blueprint, Response, jsonify, request, stream_with_context

import db
from utils.auth import load_owned_session, owned_session
from utils.limiter import chat_limit, limiter

log = logging.getLogger(__name__)
chat_bp = Blueprint("chat", __name__)

MAX_MESSAGE_CHARS = 4000

_workflow = None
_workflow_lock = threading.Lock()


def get_rag_workflow():
    global _workflow
    if _workflow is None:
        with _workflow_lock:
            if _workflow is None:
                from agents.rag_workflow import RagWorkflow

                _workflow = RagWorkflow()
    return _workflow


def _sse(data: dict, event: str | None = None) -> str:
    prefix = f"event: {event}\n" if event else ""
    return f"{prefix}data: {json.dumps(data)}\n\n"


# SEC-13: POST with a JSON body. The message no longer travels in the URL (where it
# was logged by proxies and broke above Gunicorn's 4 KB request-line limit).
@chat_bp.route("/chat", methods=["POST"])
@limiter.limit(chat_limit)
def chat():
    payload = request.get_json(silent=True) or {}
    if not isinstance(payload, dict) or not isinstance(payload.get("message"), str):
        return jsonify({"error": "bad_request", "message": "A text message is required"}), 400
    message = payload["message"].strip()
    mode = str(payload.get("mode") or "simple")

    if not message:
        return jsonify({"error": "bad_request", "message": "Message is required"}), 400
    if len(message) > MAX_MESSAGE_CHARS:
        return jsonify(
            {"error": "bad_request", "message": f"Message is longer than {MAX_MESSAGE_CHARS} characters"}
        ), 400

    # SEC-02: chat is always scoped to a session the caller owns. There is no
    # "global" search across every user's documents anymore.
    session, err = load_owned_session(payload.get("session_id"))
    if err:
        return err
    if session["status"] != "ready":
        return jsonify({"error": "not_ready", "message": "This document is still being processed"}), 409

    def generate():
        try:
            for event in get_rag_workflow().run(message, session, mode):
                if event.get("type") == "citations":
                    yield _sse(event.get("data", []), event="citations")
                else:
                    yield _sse({"token": event.get("data", ""), "done": False})
            yield _sse({"token": "", "done": True})
        except Exception:
            log.exception("chat stream failed for session %s", session["id"])
            yield _sse({"error": "The assistant could not answer right now. Please try again.", "done": True})

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# FE-01: chat history was persisted but never exposed, so the UI started empty on reload.
@chat_bp.route("/sessions/<session_id>/messages", methods=["GET"])
@owned_session
def messages(session):
    return jsonify({"messages": db.get_messages(session["id"])})
