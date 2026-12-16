"""Regression tests for authentication, isolation and request handling."""

from __future__ import annotations

import uuid
from io import BytesIO

import db
from tests.conftest import auth, make_token, upload_text

ALICE = "11111111-1111-1111-1111-111111111111"
BOB = "22222222-2222-2222-2222-222222222222"


# SEC-01 ------------------------------------------------------------------- #


def test_requests_without_token_are_rejected(client):
    assert client.get("/api/sessions").status_code == 401


def test_x_user_id_header_alone_is_not_identity(client):
    response = client.get("/api/sessions", headers={"X-User-Id": ALICE})
    assert response.status_code == 401


def test_token_signed_with_wrong_secret_is_rejected(client):
    token = make_token(ALICE, secret="attacker-secret-that-is-at-least-32-bytes-long")
    assert client.get("/api/sessions", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_expired_token_is_rejected(client):
    token = make_token(ALICE, exp_in=-3600)
    assert client.get("/api/sessions", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_wrong_audience_is_rejected(client):
    token = make_token(ALICE, aud="anon")
    assert client.get("/api/sessions", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_unsigned_alg_none_token_is_rejected(client):
    import jwt

    token = jwt.encode({"sub": ALICE, "aud": "authenticated", "exp": 9999999999}, None, algorithm="none")
    assert client.get("/api/sessions", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_valid_token_is_accepted_and_health_is_public(client):
    assert client.get("/api/sessions", headers=auth(ALICE)).status_code == 200
    assert client.get("/api/health").status_code == 200


# SEC-02 / SEC-04: tenant isolation ---------------------------------------- #


def test_other_users_cannot_access_a_session(client):
    session_id = upload_text(client, ALICE)
    for method, path in [
        ("get", f"/api/notes/{session_id}"),
        ("get", f"/api/graph/{session_id}"),
        ("get", f"/api/quiz/{session_id}"),
        ("get", f"/api/flashcards/{session_id}"),
        ("get", f"/api/progress/{session_id}"),
        ("get", f"/api/fact/{session_id}"),
        ("get", f"/api/sessions/{session_id}/messages"),
        ("post", f"/api/notes/generate/{session_id}"),
        ("delete", f"/api/sessions/{session_id}"),
    ]:
        response = getattr(client, method)(path, headers=auth(BOB))
        assert response.status_code == 404, (method, path, response.status_code)
    chat = client.post("/api/chat", headers=auth(BOB), json={"message": "hi", "session_id": session_id})
    assert chat.status_code == 404
    assert client.get("/api/sessions", headers=auth(BOB)).get_json()["sessions"] == []
    # Alice still has it
    assert client.get(f"/api/notes/{session_id}", headers=auth(ALICE)).status_code == 200


def test_chat_without_session_is_rejected(client):
    upload_text(client, ALICE)
    response = client.post("/api/chat", headers=auth(BOB), json={"message": "what documents exist?"})
    assert response.status_code == 404


def test_ownerless_legacy_sessions_are_not_accessible(client):
    session_id = str(uuid.uuid4())
    with db.connect(write=True) as conn:
        conn.execute(
            "INSERT INTO sessions (session_id, user_id, filename, created_at, text, data, status) "
            "VALUES (?, NULL, 'legacy.pdf', '2026-01-01T00:00:00Z', 'secret text', '{}', 'ready')",
            (session_id,),
        )
    assert client.get(f"/api/notes/{session_id}", headers=auth(ALICE)).status_code == 404


def test_legacy_unauthenticated_routes_are_gone(client):
    assert client.post("/query", data={"query": "x"}).status_code == 404
    assert client.get("/youtube").status_code == 404
    assert client.get("/").status_code == 404


# SEC-05 ------------------------------------------------------------------- #


def test_task_status_is_owner_only(client):
    session_id = upload_text(client, ALICE)
    task = db.get_task(next(t for t in _task_ids(session_id)))
    assert client.get(f"/api/task/{task['task_id']}", headers=auth(BOB)).status_code == 404


def _task_ids(session_id):
    with db.connect() as conn:
        return [row["task_id"] for row in conn.execute("SELECT task_id FROM tasks WHERE session_id=?", (session_id,))]


# SEC-06 / REL-01 ------------------------------------------------------------ #


def test_oversized_upload_returns_413(client):
    big = BytesIO(b"a" * (3 * 1024 * 1024))  # MAX_UPLOAD_MB=1 in tests
    response = client.post(
        "/api/upload", headers=auth(ALICE), data={"file": (big, "big.txt")}, content_type="multipart/form-data"
    )
    assert response.status_code == 413
    assert response.get_json()["error"] == "request_entity_too_large"


def test_unknown_route_is_404_not_500(client):
    response = client.get("/api/does-not-exist", headers=auth(ALICE))
    assert response.status_code == 404
    response = client.get("/nope")
    assert response.status_code == 404


def test_errors_do_not_leak_internals(client, monkeypatch):
    def boom(*_a, **_k):
        raise RuntimeError("sqlite3.OperationalError at C:/secret/path.db")

    monkeypatch.setattr("routes.sessions.db.list_sessions", boom)
    response = client.get("/api/sessions", headers=auth(ALICE))
    assert response.status_code == 500
    assert "secret" not in response.get_data(as_text=True)
    assert response.get_json()["request_id"]


# SEC-07 / SEC-08 ------------------------------------------------------------ #


def test_quiz_parameters_are_validated(client):
    session_id = upload_text(client, ALICE)
    bad = client.post(f"/api/quiz/generate/{session_id}", headers=auth(ALICE), json={"difficulty": "ignore rules"})
    assert bad.status_code == 400
    ok = client.post(f"/api/quiz/generate/{session_id}", headers=auth(ALICE), json={"difficulty": "hard", "count": 500})
    assert ok.status_code == 200


def test_grading_uses_server_side_question(client):
    session_id = upload_text(client, ALICE)
    client.post(f"/api/quiz/generate/{session_id}", headers=auth(ALICE), json={})
    # Client-supplied question/sample answer are ignored; unknown question id -> 404.
    forged = client.post(
        "/api/quiz/grade",
        headers=auth(ALICE),
        json={
            "session_id": session_id,
            "question_id": "nope",
            "question": "x",
            "sample_answer": "y",
            "user_answer": "y",
        },
    )
    assert forged.status_code == 404
    graded = client.post(
        "/api/quiz/grade",
        headers=auth(ALICE),
        json={"session_id": session_id, "question_id": "sa_0", "user_answer": "X is a thing"},
    )
    assert graded.status_code == 200
    assert 0 <= graded.get_json()["score"] <= 10


def test_rate_limit_applies(app, client, monkeypatch):
    monkeypatch.setenv("RATE_LIMIT_CHAT", "2/minute")
    from config import reset_settings_cache

    reset_settings_cache()
    session_id = upload_text(client, ALICE)
    codes = [
        client.post("/api/chat", headers=auth(ALICE), json={"message": "hi", "session_id": session_id}).status_code
        for _ in range(3)
    ]
    assert codes[-1] == 429


# SEC-12 / SEC-13 ------------------------------------------------------------ #


def test_youtube_url_validation():
    import pytest

    from loaders.youtube_loader import extract_video_id

    assert extract_video_id("https://www.youtube.com/watch?v=dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert extract_video_id("https://youtu.be/dQw4w9WgXcQ?t=3") == "dQw4w9WgXcQ"
    assert extract_video_id("https://www.youtube.com/shorts/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    for bad in [
        "https://evil.example/?x=youtube.com/watch",
        "https://youtube.com.evil.io/watch?v=dQw4w9WgXcQ",
        "javascript:alert(1)",
        "https://www.youtube.com/watch?v=short",
    ]:
        with pytest.raises(ValueError):
            extract_video_id(bad)


def test_chat_is_post_only(client):
    assert client.get("/api/chat?message=hi", headers=auth(ALICE)).status_code == 405


def test_file_signature_is_checked(client):
    fake_pdf = BytesIO(b"MZ\x90\x00 this is an exe")
    response = client.post(
        "/api/upload", headers=auth(ALICE), data={"file": (fake_pdf, "doc.pdf")}, content_type="multipart/form-data"
    )
    assert response.status_code == 400


def test_security_headers_present(client):
    response = client.get("/api/health")
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert "frame-ancestors 'none'" in response.headers["Content-Security-Policy"]
    assert response.headers["X-Request-Id"]
