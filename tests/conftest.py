"""Test fixtures: isolated DB/dirs, signed test tokens, fake LLM + embeddings.

No network, Redis or Groq key is needed: the Celery broker is made "unreachable"
so tasks take the EAGER_TASKS inline path, and the chat model is a deterministic
fake that returns valid JSON for each kind of generation prompt.
"""

from __future__ import annotations

import json
import os
import sys
import time
from typing import Any

import jwt
import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

TEST_SECRET = "test-secret-for-hs256-signing-at-least-32-bytes"


def make_token(sub: str, *, secret: str = TEST_SECRET, exp_in: int = 3600, aud: str = "authenticated") -> str:
    now = int(time.time())
    return jwt.encode({"sub": sub, "aud": aud, "iat": now, "exp": now + exp_in}, secret, algorithm="HS256")


def auth(sub: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {make_token(sub)}"}


# --------------------------------------------------------------------------- #
# Fake chat model
# --------------------------------------------------------------------------- #
from langchain_core.language_models.chat_models import BaseChatModel  # noqa: E402
from langchain_core.messages import AIMessage, BaseMessage  # noqa: E402
from langchain_core.outputs import ChatGeneration, ChatResult  # noqa: E402


def _fake_payload(task_text: str) -> str:
    t = task_text.lower()
    if "flashcards" in t:
        return json.dumps(
            {"cards": [{"front": f"Q{i}", "back": f"A{i}", "explanation": "", "hint": ""} for i in range(3)]}
        )
    if "multiple choice" in t:
        return json.dumps(
            {
                "mcq": [
                    {
                        "question": "What is X?",
                        "options": ["a", "b", "c", "d"],
                        "answer": 1,
                        "difficulty": "medium",
                        "explanation": "because",
                    }
                ]
            }
        )
    if "short answer" in t:
        return json.dumps({"short_answer": [{"question": "Explain X", "sample_answer": "X is a thing"}]})
    if "sticky notes" in t:
        return json.dumps(
            {"points": [{"bullet": "Concept", "explanation": "Explained.", "example": "Ex", "importance": "high"}]}
        )
    if "grade the student" in t:
        return json.dumps(
            {"score": 7, "feedback": "ok", "correct_concepts": [], "missed_concepts": [], "study_tip": "review"}
        )
    if "learning route" in t:
        return json.dumps(
            {
                "nodes": [
                    {"id": "root", "label": "Root", "subject": "S"},
                    {"id": "leaf", "label": "Leaf", "subject": "S"},
                ],
                "edges": [
                    {"source": "root", "target": "leaf", "label": "includes"},
                    {"source": "root", "target": "ghost", "label": "dangling"},
                ],
            }
        )
    return "Grounded answer about {braces} and code."


class FakeChatModel(BaseChatModel):
    calls: list = []

    @property
    def _llm_type(self) -> str:
        return "fake"

    def _generate(self, messages: list[BaseMessage], stop=None, run_manager=None, **kwargs: Any) -> ChatResult:
        FakeChatModel.calls.append(messages)
        text = _fake_payload(str(messages[-1].content))
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=text))])


def fake_chat_model(**_kwargs):
    return FakeChatModel()


@pytest.fixture()
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("EMBED_PROVIDER", "huggingface")
    monkeypatch.setenv("EMBED_MODEL", "")
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("LLM_FALLBACK_MODEL", "")
    monkeypatch.setenv("LLM_MODEL", "")
    monkeypatch.setenv("SENTRY_DSN", "")
    monkeypatch.setenv("LANGCHAIN_TRACING_V2", "false")
    monkeypatch.setenv("LANGSMITH_TRACING", "false")
    monkeypatch.setenv("RATE_LIMIT_STORAGE_URI", "memory://")
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/0")
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    monkeypatch.setenv("SUPABASE_JWT_SECRET", TEST_SECRET)
    monkeypatch.setenv("SUPABASE_URL", "")
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path / "uploads"))
    monkeypatch.setenv("VECTOR_STORE_DIR", str(tmp_path / "vectors"))
    monkeypatch.setenv("EAGER_TASKS", "true")
    monkeypatch.setenv("MAX_UPLOAD_MB", "1")
    monkeypatch.setenv("RATE_LIMIT_DEFAULT", "10000/minute")
    monkeypatch.setenv("RATE_LIMIT_GENERATE", "10000/minute")
    monkeypatch.setenv("RATE_LIMIT_CHAT", "10000/minute")
    monkeypatch.setenv("RATE_LIMIT_UPLOAD", "10000/minute")

    from config import reset_settings_cache

    reset_settings_cache()

    # Broker "down" -> enqueue() takes the inline dev path instantly.
    from celery.app.task import Task
    from kombu.exceptions import OperationalError

    def _no_broker(*_a, **_k):
        raise OperationalError("broker unavailable (tests)")

    monkeypatch.setattr(Task, "apply_async", _no_broker)

    from langchain_core.embeddings import DeterministicFakeEmbedding

    fake_embeddings = DeterministicFakeEmbedding(size=32)
    monkeypatch.setattr("retrieval.vector_store.get_embeddings", lambda: fake_embeddings)
    monkeypatch.setattr("llm.generator.chat_model", fake_chat_model)
    monkeypatch.setattr("agents.rag_workflow.chat_model", fake_chat_model)
    import routes.chat as chat_routes

    monkeypatch.setattr(chat_routes, "_workflow", None)
    FakeChatModel.calls = []

    from app import create_app
    from utils.limiter import limiter

    flask_app = create_app()
    flask_app.config["TESTING"] = True
    limiter.reset()
    yield flask_app
    reset_settings_cache()


@pytest.fixture()
def client(app):
    return app.test_client()


def upload_text(client, user: str, text: str = "Photosynthesis converts light into chemical energy. " * 40):
    from io import BytesIO

    response = client.post(
        "/api/upload",
        headers=auth(user),
        data={"file": (BytesIO(text.encode()), "notes.txt")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 200, response.get_json()
    return response.get_json()["session_id"]
