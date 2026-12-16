"""Background jobs (ingestion and AI generation).

Each job writes only the session keys it owns via db.update_session_fields, which
merges atomically under a write lock (DATA-02). Transient LLM errors are retried
with exponential backoff (REL-04). Failures are raised normally so Celery stores
a well-formed FAILURE state (the old update_state(FAILURE)+raise pattern produced
malformed task metadata).
"""

from __future__ import annotations

import functools
import logging
import os
import random
import uuid

import db
from celery_app import celery
from config import get_settings
from llm.errors import is_transient
from utils.validation import validate_extracted_text

log = logging.getLogger(__name__)

MAX_LLM_RETRIES = 4
LLM_TASK_OPTIONS = dict(bind=True, max_retries=MAX_LLM_RETRIES)


def retry_transient(fn):
    """Retry on rate limits / provider outages from ANY configured provider (Groq,
    Bedrock, ...) with exponential backoff + jitter; fail fast on everything else."""

    @functools.wraps(fn)
    def wrapper(self, *args, **kwargs):
        try:
            return fn(self, *args, **kwargs)
        except Exception as exc:
            if is_transient(exc) and self.request.retries < MAX_LLM_RETRIES:
                countdown = min(120, 5 * 2**self.request.retries) + random.uniform(0, 3)  # noqa: S311
                log.warning(
                    "transient LLM error in %s, retry %s in %.0fs", fn.__name__, self.request.retries + 1, countdown
                )
                raise self.retry(exc=exc, countdown=countdown) from exc
            raise

    return wrapper


def _require_ready_text(session_id: str) -> tuple[dict, str]:
    session = db.get_session(session_id)
    if session is None:
        raise KeyError(f"session {session_id} not found")
    full_text = (session.get("full_text") or "").strip()
    valid, error = validate_extracted_text(full_text)
    if not valid:
        raise ValueError(error)
    return session, full_text


@celery.task(bind=True, max_retries=0)
def process_upload(
    self, session_id: str, file_path: str | None = None, youtube_url: str | None = None, display_name: str | None = None
) -> dict:
    """Extract text, build the session's vector index and mark the session ready."""
    from loaders.loader_manager import load_source
    from processing.chunker import Chunker
    from retrieval import vector_store

    try:
        existing = db.get_session(session_id)
        if existing is None:
            return {"status": "deleted"}
        if existing.get("status") == "ready":
            return {"status": "ready", "session_id": session_id, "chunk_count": existing.get("chunk_count")}
        documents = load_source(file_path=file_path, youtube_url=youtube_url, display_name=display_name)
        chunks = Chunker().split(documents)
        for chunk in chunks:
            chunk.metadata["session_id"] = session_id
        chunk_count = vector_store.build_session_index(session_id, chunks)
        full_text = "\n\n".join(doc.page_content for doc in documents)
        db.update_session_fields(
            session_id, {"chunk_count": chunk_count, "error": None}, text=full_text, status="ready"
        )
        log.info("session %s ingested: %s chunks", session_id, chunk_count)
        return {"status": "ready", "session_id": session_id, "chunk_count": chunk_count}
    except Exception as exc:
        # Loader ValueErrors carry user-facing messages; anything else stays generic.
        message = str(exc) if isinstance(exc, ValueError) else "Processing failed. Please try again."
        log.exception("ingestion failed for session %s", session_id)
        try:
            db.update_session_fields(session_id, {"error": message}, status="failed")
        except KeyError:
            vector_store.delete_session_index(session_id)  # deleted while indexing
        raise
    finally:
        # REL-03: the source file is only needed for ingestion; never keep user uploads around.
        if file_path:
            try:
                os.remove(file_path)
            except FileNotFoundError:
                pass
            except OSError:
                log.warning("could not remove upload %s", file_path, exc_info=True)


@celery.task(**LLM_TASK_OPTIONS)
@retry_transient
def generate_graph_task(self, session_id: str) -> dict:
    from processing.graph_extractor import extract_knowledge_graph

    _, full_text = _require_ready_text(session_id)
    graph = extract_knowledge_graph(full_text)
    db.update_session_fields(session_id, {"graph": graph})
    return graph


@celery.task(**LLM_TASK_OPTIONS)
@retry_transient
def generate_notes_task(self, session_id: str) -> dict:
    from agents.prompts import notes_prompt
    from agents.schemas import Notes
    from llm.generator import Generator
    from processing.context import sample_text

    _, full_text = _require_ready_text(session_id)
    context = sample_text(full_text, get_settings().generation_context_chars)
    notes = Generator(json_mode=True, purpose="notes").structured(context, notes_prompt(), Notes).model_dump()
    db.update_session_fields(session_id, {"notes": notes})
    return notes


@celery.task(**LLM_TASK_OPTIONS)
@retry_transient
def generate_flashcards_task(self, session_id: str) -> dict:
    from agents.prompts import flashcards_prompt
    from agents.schemas import FlashcardDeck
    from llm.generator import Generator
    from processing.context import sample_text

    _, full_text = _require_ready_text(session_id)
    context = sample_text(full_text, get_settings().generation_context_chars)
    deck = Generator(json_mode=True, purpose="flashcards").structured(context, flashcards_prompt(10), FlashcardDeck)

    now = db.utcnow_iso()
    cards = []
    for card in deck.cards:
        # DATA-01: ids are unique, and the schedule is keyed by (session_id, id).
        cards.append({**card.model_dump(), "id": f"c_{uuid.uuid4().hex[:12]}", "mastery": 0, "next_review": now})
    flashcards = {"cards": cards}
    db.update_session_fields(session_id, {"flashcards": flashcards})
    db.replace_card_schedule(session_id, cards)
    db.upsert_flashcard_progress(session_id, len(cards), 0)
    return flashcards


@celery.task(**LLM_TASK_OPTIONS)
@retry_transient
def generate_quiz_task(self, session_id: str, difficulty: str = "medium", count: int = 5) -> dict:
    """ARCH-06: quiz generation runs on the worker like every other generator."""
    from agents.prompts import mcq_prompt, short_answer_prompt
    from agents.schemas import MCQSet, ShortAnswerSet
    from llm.generator import Generator
    from processing.context import sample_text

    _, full_text = _require_ready_text(session_id)
    context = sample_text(full_text, get_settings().generation_context_chars)
    generator = Generator(json_mode=True, purpose="quiz")
    mcq = generator.structured(context, mcq_prompt(count, difficulty), MCQSet)
    short = generator.structured(context, short_answer_prompt(3, difficulty), ShortAnswerSet)
    quiz = {
        "difficulty": difficulty,
        "mcq": [{**q.model_dump(), "id": f"mcq_{i}"} for i, q in enumerate(mcq.mcq)],
        "short_answer": [{**q.model_dump(), "id": f"sa_{i}"} for i, q in enumerate(short.short_answer)],
    }
    db.update_session_fields(session_id, {"quiz": quiz})
    return quiz
