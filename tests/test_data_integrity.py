"""Regression tests for correctness findings (DATA-*, REL-*, AI-*, ARCH-*)."""

from __future__ import annotations

import json
import os
import sqlite3
import uuid

import pytest

import db
from tests.conftest import FakeChatModel, auth, upload_text

ALICE = "11111111-1111-1111-1111-111111111111"


# DATA-01 ------------------------------------------------------------------ #


def test_flashcard_schedules_are_isolated_per_session(client):
    s1 = upload_text(client, ALICE)
    s2 = upload_text(client, ALICE)
    deck1 = client.post(f"/api/flashcards/generate/{s1}", headers=auth(ALICE)).get_json()["cards"]
    deck2 = client.post(f"/api/flashcards/generate/{s2}", headers=auth(ALICE)).get_json()["cards"]
    assert {c["id"] for c in deck1}.isdisjoint({c["id"] for c in deck2})
    assert len(db.get_due_card_ids(s1)) == len(deck1)
    assert len(db.get_due_card_ids(s2)) == len(deck2)

    card = deck2[0]["id"]
    rated = client.post(
        "/api/flashcards/rate", headers=auth(ALICE), json={"card_id": card, "session_id": s2, "mastery": 5}
    )
    assert rated.status_code == 200
    assert db.get_card_schedule(s2, card)["repetitions"] == 1
    # Session 1's schedule untouched
    assert all(db.get_card_schedule(s1, c["id"])["repetitions"] == 0 for c in deck1)
    # A card id from another session is not accepted
    cross = client.post(
        "/api/flashcards/rate", headers=auth(ALICE), json={"card_id": card, "session_id": s1, "mastery": 5}
    )
    assert cross.status_code == 404


def test_rate_validates_mastery(client):
    s1 = upload_text(client, ALICE)
    deck = client.post(f"/api/flashcards/generate/{s1}", headers=auth(ALICE)).get_json()["cards"]
    bad = client.post(
        "/api/flashcards/rate", headers=auth(ALICE), json={"card_id": deck[0]["id"], "session_id": s1, "mastery": 99}
    )
    assert bad.status_code == 400


# DATA-02 ------------------------------------------------------------------ #


def test_session_field_updates_do_not_overwrite_each_other(app):
    session_id = str(uuid.uuid4())
    db.create_session(session_id, ALICE, "t", "t.txt", "file")
    # Two jobs that each loaded the session earlier write different keys.
    db.update_session_fields(session_id, {"notes": {"points": [1]}})
    db.update_session_fields(session_id, {"flashcards": {"cards": [2]}})
    session = db.get_session(session_id)
    assert session["notes"] == {"points": [1]}
    assert session["flashcards"] == {"cards": [2]}


def test_full_text_is_not_duplicated_in_json(app):
    session_id = str(uuid.uuid4())
    db.create_session(session_id, ALICE, "t", "t.txt", "file")
    db.update_session_fields(session_id, {"full_text": "ignored", "x": 1}, text="real text", status="ready")
    with db.connect() as conn:
        row = conn.execute("SELECT text, data FROM sessions WHERE session_id=?", (session_id,)).fetchone()
    assert row["text"] == "real text"
    assert "full_text" not in json.loads(row["data"])


# DATA-03 ------------------------------------------------------------------ #


def test_braces_in_chat_history_do_not_break_later_messages(client):
    session_id = upload_text(client, ALICE)
    for message in ["what is f(x) = {x: 1}?", "and {y}?", "plain question"]:
        response = client.post("/api/chat", headers=auth(ALICE), json={"message": message, "session_id": session_id})
        body = response.get_data(as_text=True)
        assert response.status_code == 200
        assert '"error"' not in body, body
        assert '"done": true' in body
    history = client.get(f"/api/sessions/{session_id}/messages", headers=auth(ALICE)).get_json()["messages"]
    assert [m["role"] for m in history] == ["user", "assistant"] * 3


def test_chat_material_is_delimited_and_retrieved_per_session(client):
    session_id = upload_text(client, ALICE, "Mitochondria are the powerhouse of the cell. " * 30)
    client.post("/api/chat", headers=auth(ALICE), json={"message": "what are mitochondria?", "session_id": session_id})
    last_human = FakeChatModel.calls[-1][-1].content
    assert "<material>" in last_human and "Mitochondria" in last_human


# DATA-04 / DATA-06 -------------------------------------------------------- #


def test_new_upload_is_immediately_searchable_and_delete_removes_vectors(client, app):
    from retrieval import vector_store

    session_id = upload_text(client, ALICE)
    assert vector_store.index_exists(session_id)
    assert vector_store.search(session_id, "photosynthesis")
    assert client.delete(f"/api/sessions/{session_id}", headers=auth(ALICE)).status_code == 200
    assert not vector_store.index_exists(session_id)
    assert db.get_session(session_id) is None


def test_uploaded_file_is_removed_after_ingestion(client, app):
    from config import get_settings

    upload_text(client, ALICE)
    assert os.listdir(get_settings().upload_dir) == []


def test_delete_all_account_data(client):
    upload_text(client, ALICE)
    upload_text(client, ALICE)
    response = client.delete("/api/account/data", headers=auth(ALICE))
    assert response.get_json()["deleted_sessions"] == 2
    assert client.get("/api/sessions", headers=auth(ALICE)).get_json()["sessions"] == []


# DATA-05 / DATA-07 / PERF-01 ------------------------------------------------ #


def test_graph_generation_is_capped_and_clean(client, monkeypatch):
    monkeypatch.setenv("GRAPH_MAX_LLM_CALLS", "3")
    from config import reset_settings_cache

    reset_settings_cache()
    session_id = upload_text(client, ALICE, "Concept text. " * 5000)  # ~70k chars
    legacy_mtime = os.path.getmtime("knowledge_graph.json") if os.path.exists("knowledge_graph.json") else None
    before = len(FakeChatModel.calls)
    graph = client.post(f"/api/graph/generate/{session_id}", headers=auth(ALICE)).get_json()
    assert len(FakeChatModel.calls) - before <= 3
    ids = {n["id"] for n in graph["nodes"]}
    assert all(n["mastery"] == 0 for n in graph["nodes"])
    assert all(link["source"] in ids and link["target"] in ids for link in graph["links"])  # dangling edge dropped
    # DATA-08: nothing is written to the old global graph file anymore.
    current_mtime = os.path.getmtime("knowledge_graph.json") if os.path.exists("knowledge_graph.json") else None
    assert current_mtime == legacy_mtime


def test_sessions_listing_tolerates_missing_chunk_count(client):
    session_id = str(uuid.uuid4())
    db.create_session(session_id, ALICE, "t", "t.txt", "file")
    db.update_session_fields(session_id, {"chunk_count": None}, status="ready")
    sessions = client.get("/api/sessions", headers=auth(ALICE)).get_json()["sessions"]
    assert sessions[0]["chunk_count"] in (0, None)
    assert "mastery_pct" in sessions[0]


# Extra: due-date comparison format ------------------------------------------ #


def test_due_cards_compare_correctly_same_day(app):
    session_id = str(uuid.uuid4())
    db.create_session(session_id, ALICE, "t", "t.txt", "file")
    db.replace_card_schedule(session_id, [{"id": "later", "front": "a"}, {"id": "due", "front": "b"}])
    db.update_card_schedule(session_id, "later", 2.5, 1, 1, "2999-01-01T00:00:00Z")
    db.update_card_schedule(session_id, "due", 2.5, 1, 1, "2000-01-01T00:00:00Z")
    assert db.get_due_card_ids(session_id)[0] == "due"


# REL-02 / CFG-02 ------------------------------------------------------------ #


def test_queue_outage_in_production_returns_503(client, monkeypatch):
    session_id = upload_text(client, ALICE)
    monkeypatch.setenv("EAGER_TASKS", "false")
    from config import reset_settings_cache

    reset_settings_cache()
    response = client.post(f"/api/notes/generate/{session_id}", headers=auth(ALICE))
    assert response.status_code == 503


def test_production_config_validation(monkeypatch):
    from config import ConfigError, _load

    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("GROQ_API_KEY", "")
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    monkeypatch.delenv("EAGER_TASKS", raising=False)
    with pytest.raises(ConfigError) as info:
        _load().validate()
    message = str(info.value)
    assert "GROQ_API_KEY" in message and "CORS_ORIGINS" in message


# REL-05 / AI-01 --------------------------------------------------------------- #


def test_mcq_schema_rejects_out_of_range_answer():
    from pydantic import ValidationError

    from agents.schemas import MCQ

    with pytest.raises(ValidationError):
        MCQ(question="q", options=["a", "b"], answer=5)


def test_context_sampler_covers_whole_document():
    from processing.context import sample_text

    text = "START " + ("middle filler. " * 5000) + " END"
    sample = sample_text(text, 3000)
    assert "START" in sample and "END" in sample and len(sample) < 3500


def test_generation_prompts_have_real_json_braces():
    from agents.prompts import flashcards_prompt, mcq_prompt

    assert "{{" not in flashcards_prompt(5) and "{{" not in mcq_prompt(5, "easy")


# DEP-07 / DATA-01: migrating a legacy database ------------------------------ #


def test_migration_upgrades_legacy_schema(tmp_path, monkeypatch):
    path = tmp_path / "legacy.db"
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE sessions (session_id TEXT PRIMARY KEY, user_id TEXT, filename TEXT NOT NULL,
            created_at TEXT NOT NULL, text TEXT NOT NULL, data TEXT NOT NULL);
        CREATE TABLE card_schedule (id TEXT PRIMARY KEY, session_id TEXT NOT NULL, front TEXT NOT NULL,
            easiness REAL DEFAULT 2.5, interval INTEGER DEFAULT 1, repetitions INTEGER DEFAULT 0, next_review TEXT);
        INSERT INTO sessions VALUES ('a', 'u', 'f', '2026', 'T', '{"full_text": "T", "notes": 1}');
        INSERT INTO card_schedule (id, session_id, front) VALUES ('card_0', 'a', 'q');
        """
    )
    conn.commit()
    conn.close()
    monkeypatch.setenv("DATABASE_PATH", str(path))
    from config import reset_settings_cache

    reset_settings_cache()
    assert db.migrate() == db.LATEST_VERSION
    assert db.migrate() == db.LATEST_VERSION  # idempotent
    with db.connect() as c:
        pk = [r["name"] for r in c.execute("PRAGMA table_info(card_schedule)") if r["pk"]]
        data = json.loads(c.execute("SELECT data FROM sessions").fetchone()["data"])
        mode = c.execute("PRAGMA journal_mode").fetchone()[0]
    assert set(pk) == {"session_id", "id"}
    assert "full_text" not in data and data["notes"] == 1
    assert mode == "wal"
    reset_settings_cache()
