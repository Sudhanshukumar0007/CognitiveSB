from __future__ import annotations

import logging

from flask import Blueprint, jsonify

import db
from agents.prompts import FACT_PROMPT
from llm.generator import Generator
from processing.context import sample_text
from utils.auth import owned_session
from utils.limiter import generate_limit, limiter

log = logging.getLogger(__name__)
fact_bp = Blueprint("fact", __name__)

DEFAULT_FACT = "Active recall is one of the most effective study methods!"


@fact_bp.route("/fact/<session_id>", methods=["GET"])
@limiter.limit(generate_limit)
@owned_session
def get_fact(session):
    # PERF/cost: generated once per session and cached, instead of an LLM call on every wait screen.
    if session.get("fact"):
        return jsonify({"fact": session["fact"]})
    full_text = session.get("full_text") or ""
    if not full_text:
        return jsonify({"fact": DEFAULT_FACT})
    try:
        fact = Generator(purpose="fact", max_tokens=200).text(sample_text(full_text, 5000), FACT_PROMPT)
        fact = fact.strip().strip('"').strip()
    except Exception:
        log.warning("fact generation failed", exc_info=True)
        return jsonify({"fact": DEFAULT_FACT})
    if fact:
        db.update_session_fields(session["id"], {"fact": fact})
    return jsonify({"fact": fact or DEFAULT_FACT})
