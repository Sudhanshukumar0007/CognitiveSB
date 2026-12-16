"""Deployment, storage and upload regression tests."""

from io import BytesIO
from pathlib import Path

import pytest

import db
from config import ConfigError, _load, get_settings, reset_settings_cache
from retrieval import vector_store
from tests.conftest import auth, upload_text

USER = "11111111-1111-1111-1111-111111111111"


def submit(client, data):
    return client.post("/api/upload", headers=auth(USER), data={"file": (BytesIO(data), "notes.txt")})


def test_upload_rejected_even_within_multipart_allowance(client):
    assert submit(client, b"x" * (1024 * 1024 + 1)).status_code == 413
    assert db.list_sessions(USER) == []
    assert not list(Path(get_settings().upload_dir).iterdir())


def test_upload_cleanup_on_queue_failure(client, monkeypatch):
    monkeypatch.setenv("EAGER_TASKS", "false")
    reset_settings_cache()
    assert submit(client, b"clean up").status_code == 503
    assert not list(Path(get_settings().upload_dir).iterdir())
    assert db.list_sessions(USER) == []


def test_index_reloads_without_pickle_and_ignores_old_indexes(client):
    sid = upload_text(client, USER)
    folder = Path(vector_store.session_index_dir(sid))
    assert {p.name for p in folder.iterdir()} == {"index.npz"}
    hits = vector_store.search(sid, "light")
    assert hits and hits[0].metadata["source"] == "notes.txt"
    assert hits[0].metadata["session_id"] == sid
    (folder / "index.npz").unlink()
    (folder / "index.faiss").write_bytes(b"old")
    (folder / "index.pkl").write_bytes(b"old")
    assert not vector_store.index_exists(sid)
    assert vector_store.search(sid, "light") == []


def test_windows_text_and_upload_redelivery(client):
    from tasks import process_upload

    sid = submit(client, "Café notes".encode("cp1252")).get_json()["session_id"]
    assert db.get_session(sid)["full_text"] == "Café notes"
    assert process_upload.run(sid)["status"] == "ready"
    assert db.get_session(sid)["status"] == "ready"


def test_deletion_during_ingestion_cleans_index(app, monkeypatch, tmp_path):
    import uuid

    from tasks import process_upload

    sid = str(uuid.uuid4())
    path = tmp_path / "example.txt"
    path.write_text("some material")
    db.create_session(sid, USER, "example", "example.txt", "file")
    build = vector_store.build_session_index

    def delete_then_build(*args):
        db.delete_session(sid)
        return build(*args)

    monkeypatch.setattr(vector_store, "build_session_index", delete_then_build)
    with pytest.raises(KeyError):
        process_upload.run(sid, file_path=str(path))
    assert not vector_store.index_exists(sid)
    assert not path.exists()


def test_production_rejects_sample_values(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SUPABASE_JWT_SECRET", "your-supabase-jwt-secret")
    monkeypatch.setenv("GROQ_API_KEY", "your-groq-api-key")
    monkeypatch.setenv("CORS_ORIGINS", "*")
    with pytest.raises(ConfigError) as exc:
        _load().validate()
    for name in ("SUPABASE_JWT_SECRET", "GROQ_API_KEY", "CORS_ORIGINS"):
        assert name in str(exc.value)


def test_keyword_mode_scoped_and_ranked_without_model(client, monkeypatch):
    monkeypatch.setenv("EMBED_PROVIDER", "keyword")
    monkeypatch.delenv("EMBED_MODEL", raising=False)
    reset_settings_cache()
    monkeypatch.setattr(vector_store, "get_embeddings", lambda: pytest.fail("no model needed"))
    sid = upload_text(client, USER, "Sunlight drives photosynthesis. " * 80 + " Mitochondria generate ATP.")
    other = upload_text(client, USER, "Unrelated text")
    hits = vector_store.search(sid, 'What generates "ATP"?', k=1)
    assert len(hits) == 1 and "Mitochondria" in hits[0].page_content
    assert hits[0].metadata["session_id"] == sid
    assert not vector_store.search(other, "ATP")
    assert not vector_store.search(sid, "*???")


@pytest.mark.parametrize("path", ["/api/chat", "/api/flashcards/rate", "/api/quiz/grade", "/api/upload"])
def test_non_object_request_is_a_client_error(client, path):
    response = client.post(path, json=["unexpected"], headers=auth(USER))
    assert response.status_code == 400


def test_legacy_config_aliases_and_debug_disabled_in_production(monkeypatch):
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("DEBUG", "true")
    monkeypatch.delenv("MAX_UPLOAD_MB", raising=False)
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    monkeypatch.setenv("MAX_UPLOAD_SIZE", "1234567")
    monkeypatch.setenv("ALLOWED_ORIGINS", "https://study.example.com")
    settings = _load()
    assert not settings.debug
    assert settings.cors_origins == ["https://study.example.com"]
    assert settings.max_upload_bytes == 1234567
    monkeypatch.setenv("MAX_UPLOAD_MB", "3")
    assert _load().max_upload_bytes == 3 * 1024 * 1024


def test_malformed_quiz_request_cannot_enqueue_defaults(client):
    sid = upload_text(client, USER)
    for body in ("[]", "null", "false", "{"):
        response = client.post(
            f"/api/quiz/generate/{sid}", data=body, content_type="application/json", headers=auth(USER)
        )
        assert response.status_code == 400
