"""Multi-provider support: Groq and AWS Bedrock, interchangeable as primary/fallback."""

from __future__ import annotations

import pytest

from config import ConfigError, _load, reset_settings_cache


@pytest.fixture()
def env(monkeypatch):
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("SUPABASE_JWT_SECRET", "x" * 40)
    for name in (
        "LLM_PROVIDER",
        "LLM_MODEL",
        "LLM_FALLBACK_PROVIDER",
        "LLM_FALLBACK_MODEL",
        "EMBED_PROVIDER",
        "EMBED_MODEL",
        "AWS_REGION",
        "AWS_DEFAULT_REGION",
        "GROQ_API_KEY",
    ):
        monkeypatch.delenv(name, raising=False)
    yield monkeypatch
    reset_settings_cache()


def test_bedrock_only_config_does_not_need_groq_key(env):
    env.setenv("LLM_PROVIDER", "bedrock")
    env.setenv("LLM_MODEL", "anthropic.claude-model-id")
    env.setenv("EMBED_PROVIDER", "bedrock")
    env.setenv("AWS_REGION", "us-east-1")
    settings = _load()
    settings.validate()
    assert settings.embed_model == "amazon.titan-embed-text-v2:0"


def test_bedrock_requires_region_and_model(env):
    env.setenv("LLM_PROVIDER", "bedrock")
    with pytest.raises(ConfigError) as info:
        _load().validate()
    assert "AWS_REGION" in str(info.value) and "LLM_MODEL" in str(info.value)


def test_cross_provider_fallback_requires_both_credentials(env):
    env.setenv("GROQ_API_KEY", "k")
    env.setenv("LLM_FALLBACK_PROVIDER", "bedrock")
    env.setenv("LLM_FALLBACK_MODEL", "anthropic.claude-model-id")
    with pytest.raises(ConfigError, match="AWS_REGION"):
        _load().validate()


def test_unknown_provider_rejected(env):
    env.setenv("LLM_PROVIDER", "made-up")
    env.setenv("LLM_MODEL", "m")
    with pytest.raises(ConfigError, match="Unknown LLM provider"):
        _load().validate()


def test_factory_builds_groq_primary_with_bedrock_fallback(env):
    env.setenv("GROQ_API_KEY", "k")
    env.setenv("LLM_FALLBACK_PROVIDER", "bedrock")
    env.setenv("LLM_FALLBACK_MODEL", "anthropic.claude-model-id")
    env.setenv("AWS_REGION", "us-east-1")
    reset_settings_cache()
    from langchain_aws import ChatBedrockConverse
    from langchain_groq import ChatGroq

    from llm.factory import chat_model

    model = chat_model(purpose="test")
    assert isinstance(model.runnable, ChatGroq)
    assert isinstance(model.fallbacks[0], ChatBedrockConverse)
    assert model.fallbacks[0].region_name == "us-east-1"


def test_transient_error_detection_across_providers():
    from botocore.exceptions import ClientError

    from llm.errors import is_transient

    throttled = ClientError({"Error": {"Code": "ThrottlingException", "Message": "slow down"}}, "Converse")
    denied = ClientError({"Error": {"Code": "AccessDeniedException", "Message": "no"}}, "Converse")
    assert is_transient(throttled)
    assert not is_transient(denied)
    try:
        try:
            raise throttled
        except ClientError as inner:
            raise RuntimeError("wrapped by langchain") from inner
    except RuntimeError as wrapped:
        assert is_transient(wrapped)
    assert not is_transient(ValueError("bad input"))


def test_index_built_with_other_embedding_model_is_not_searched(app, client, monkeypatch):

    from retrieval import vector_store
    from tests.conftest import auth, upload_text

    session_id = upload_text(client, "33333333-3333-3333-3333-333333333333")
    assert vector_store.search(session_id, "photosynthesis")
    monkeypatch.setattr(vector_store, "embedding_id", lambda: "other:model")
    assert vector_store.search(session_id, "photosynthesis") == []
    # Chat still answers, using the document-excerpt fallback instead of mismatched vectors.
    response = client.post(
        "/api/chat",
        headers=auth("33333333-3333-3333-3333-333333333333"),
        json={"message": "what is photosynthesis?", "session_id": session_id},
    )
    assert response.status_code == 200 and '"error"' not in response.get_data(as_text=True)
