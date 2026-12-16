from __future__ import annotations

import logging

from flask import Blueprint, jsonify, request

import db
from agents.prompts import grading_prompt
from agents.schemas import Grade
from llm.generator import Generator, LLMOutputError
from routes.common import start_generation
from utils.auth import load_owned_session, owned_session
from utils.limiter import generate_limit, limiter

log = logging.getLogger(__name__)
quiz_bp = Blueprint("quiz", __name__)

DIFFICULTIES = {"easy", "medium", "hard"}
MAX_QUESTIONS = 20
MAX_ANSWER_CHARS = 3000


@quiz_bp.route("/quiz/<session_id>", methods=["GET"])
@owned_session
def get_quiz(session):
    return jsonify(session.get("quiz") or {"mcq": [], "short_answer": []})


@quiz_bp.route("/quiz/generate/<session_id>", methods=["POST"])
@limiter.limit(generate_limit)
@owned_session
def generate_quiz(session):
    from tasks import generate_quiz_task

    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return jsonify({"error": "bad_request", "message": "Expected a JSON object"}), 400
    # SEC-07: whitelist / clamp everything that reaches the prompt or drives cost.
    difficulty = str(data.get("difficulty", "medium")).lower()
    if difficulty not in DIFFICULTIES:
        return jsonify({"error": "bad_request", "message": "difficulty must be easy, medium or hard"}), 400
    try:
        count = int(data.get("count", 5))
    except (TypeError, ValueError, OverflowError):
        return jsonify({"error": "bad_request", "message": "count must be a number"}), 400
    count = max(1, min(MAX_QUESTIONS, count))
    return start_generation(generate_quiz_task, session, "quiz", difficulty=difficulty, count=count)


@quiz_bp.route("/quiz/grade", methods=["POST"])
@limiter.limit(generate_limit)
def grade_answer():
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return jsonify({"error": "bad_request", "message": "Expected a JSON object"}), 400
    session, err = load_owned_session(data.get("session_id"))
    if err:
        return err

    user_answer = data["user_answer"].strip() if isinstance(data.get("user_answer"), str) else ""
    if not user_answer:
        return jsonify({"error": "bad_request", "message": "user_answer is required"}), 400
    if len(user_answer) > MAX_ANSWER_CHARS:
        return jsonify({"error": "bad_request", "message": "Answer is too long"}), 400

    # SEC-08: the question and rubric come from the stored quiz, never from the client.
    question_id = data.get("question_id")
    questions = (session.get("quiz") or {}).get("short_answer", [])
    question = next((q for q in questions if q.get("id") == question_id), None)
    if question is None:
        return jsonify({"error": "not_found", "message": "Question not found"}), 404

    rubric = f"Question: {question['question']}\nSample correct answer: {question['sample_answer']}"
    try:
        grade = Generator(json_mode=True, purpose="grade", max_tokens=800).structured(
            rubric, grading_prompt(user_answer), Grade
        )
    except LLMOutputError:
        log.warning("grading output invalid for session %s", session["id"])
        return jsonify({"error": "grading_failed", "message": "Could not grade this answer. Please try again."}), 502

    db.record_quiz_score(session["id"], grade.score)
    return jsonify(grade.model_dump())
