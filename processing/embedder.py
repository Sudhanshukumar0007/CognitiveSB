"""Embedding model, created once per process (PERF-02), for any configured provider.

EMBED_PROVIDER:
* "huggingface" - local sentence-transformers model (needs torch; no API cost).
* "bedrock"     - Amazon Titan (or Cohere) embeddings via Bedrock. Removes the
                  ~2 GB torch dependency from the image (CFG-06) at a small
                  per-token cost. Uses the standard AWS credential chain.

Each per-session index records which provider/model produced it (see
retrieval.vector_store), because vectors from different models are not
comparable: switching providers requires re-indexing
(`python scripts/migrate_legacy_data.py --rebuild-all`).
"""

from __future__ import annotations

import threading

from langchain_core.embeddings import Embeddings

from config import get_settings

_lock = threading.Lock()
_model: Embeddings | None = None


def embedding_id() -> str:
    settings = get_settings()
    return f"{settings.embed_provider}:{settings.embed_model}"


def _build() -> Embeddings:
    settings = get_settings()
    if settings.embed_provider == "bedrock":
        from botocore.config import Config
        from langchain_aws import BedrockEmbeddings

        return BedrockEmbeddings(
            model_id=settings.embed_model,
            region_name=settings.aws_region,
            config=Config(retries={"max_attempts": 5, "mode": "adaptive"}, read_timeout=60),
        )
    if settings.embed_provider == "huggingface":
        from langchain_huggingface import HuggingFaceEmbeddings

        return HuggingFaceEmbeddings(model_name=settings.embed_model)
    raise ValueError(f"Unknown EMBED_PROVIDER {settings.embed_provider!r}")


def get_embeddings() -> Embeddings:
    global _model
    if _model is None:
        with _lock:
            if _model is None:
                _model = _build()
    return _model
