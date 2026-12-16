from __future__ import annotations

from datetime import UTC, datetime, timedelta

from flask import Blueprint, jsonify, request

import db
from routes.common import start_generation
from utils.auth import load_owned_session, owned_session
from utils.limiter import generate_limit, limiter

flashcards_bp = Blueprint("flashcards", __name__)


@flashcards_bp.route("/flashcards/<session_id>", methods=["GET"])
@owned_session
def get_flashcards(session):
    flashcards = session.get("flashcards")
    if not flashcards:
        return jsonify({"cards": []})
    cards = flashcards.get("cards", [])
    due_ids = db.get_due_card_ids(session["id"])
    if due_ids:
        order = {card_id: idx for idx, card_id in enumerate(due_ids)}
        cards = sorted(cards, key=lambda card: order.get(card.get("id"), len(order)))
    return jsonify({**flashcards, "cards": cards})


@flashcards_bp.route("/flashcards/generate/<session_id>", methods=["POST"])
@limiter.limit(generate_limit)
@owned_session
def generate_flashcards(session):
    from tasks import generate_flashcards_task

    return start_generation(generate_flashcards_task, session, "flashcards")


def sm2(easiness: float, interval: int, repetitions: int, quality: int) -> tuple[float, int, int, str]:
    """SuperMemo-2 scheduling. quality is 0..5."""
    if quality < 3:
        repetitions = 0
        interval = 1
    else:
        if repetitions == 0:
            interval = 1
        elif repetitions == 1:
            interval = 6
        else:
            interval = round(interval * easiness)
        repetitions += 1
    easiness = max(1.3, easiness + 0.1 - (5 - quality) * (0.08 + (5 - quality) * 0.02))
    next_review = (datetime.now(UTC) + timedelta(days=interval)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return easiness, interval, repetitions, next_review


def _int_in_range(value, low: int, high: int) -> int | None:
    try:
        number = int(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if low <= number <= high else None


@flashcards_bp.route("/flashcards/rate", methods=["POST"])
def rate_flashcard():
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return jsonify({"error": "bad_request", "message": "Expected a JSON object"}), 400
    card_id = data.get("card_id")
    mastery = _int_in_range(data.get("mastery", 1), 0, 5)
    quality = _int_in_range(data.get("quality", mastery), 0, 5)
    if not isinstance(card_id, str) or mastery is None or quality is None:
        return jsonify({"error": "bad_request", "message": "card_id and mastery (0-5) are required"}), 400

    session, err = load_owned_session(data.get("session_id"))
    if err:
        return err
    session_id = session["id"]

    cards = (session.get("flashcards") or {}).get("cards", [])
    card = next((c for c in cards if c.get("id") == card_id), None)
    if card is None:
        return jsonify({"error": "card_not_found"}), 404

    # Schedule rows are keyed by (session_id, card_id): no cross-session collisions (DATA-01).
    db.ensure_card_schedule(session_id, card_id, card.get("front", ""))
    schedule = db.get_card_schedule(session_id, card_id)
    easiness, interval, repetitions, next_review = sm2(
        schedule["easiness"], schedule["interval"], schedule["repetitions"], quality
    )
    db.update_card_schedule(session_id, card_id, easiness, interval, repetitions, next_review)

    def update_card(state: dict):
        cards = (state.get("flashcards") or {}).get("cards", [])
        for c in cards:
            if c.get("id") == card_id:
                c["mastery"] = mastery
                c["next_review"] = next_review
        return len(cards), sum(1 for c in cards if (c.get("mastery") or 0) >= 3)

    total, mastered = db.mutate_session_data(session_id, update_card)
    db.upsert_flashcard_progress(session_id, total, mastered)
    return jsonify({"card_id": card_id, "next_review": next_review, "interval_days": interval})
