"""Per-session FAISS or SQLite full-text indexes.

Each study session gets its own index directory: <VECTOR_STORE_DIR>/<session_id>/.
This gives hard tenant isolation (SEC-02), makes new uploads visible immediately
(DATA-04), lets deletion remove every vector (DATA-06) and keeps retrieval quality
independent of how many other users exist (PERF-04).

Persist only float vectors and JSON text. Reconstruct FAISS in memory without
loading pickles or native index files. Legacy indexes need a one-time rebuild.
"""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import sqlite3
import tempfile
import threading
import uuid
from collections import OrderedDict
from contextlib import closing
from pathlib import Path

import numpy as np
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document

from config import get_settings
from processing.embedder import embedding_id, get_embeddings

log = logging.getLogger(__name__)

_CACHE_SIZE = 32
_cache: OrderedDict[str, tuple[tuple[int, int, str], FAISS]] = OrderedDict()
_cache_lock = threading.Lock()


def _validate_session_id(session_id: str) -> str:
    try:
        return str(uuid.UUID(str(session_id)))
    except (ValueError, TypeError) as exc:
        raise ValueError("invalid session id") from exc


def session_index_dir(session_id: str) -> str:
    root = os.path.abspath(get_settings().vector_store_dir)
    path = os.path.abspath(os.path.join(root, _validate_session_id(session_id)))
    if os.path.dirname(path) != root:  # defence in depth against path traversal
        raise ValueError("invalid session id")
    return path


def _index_file(session_id: str) -> str:
    name = "keywords.db" if get_settings().embed_provider == "keyword" else "index.npz"
    return os.path.join(session_index_dir(session_id), name)


def _write_keywords(path: str, documents: list[Document]) -> None:
    with closing(sqlite3.connect(path)) as conn, conn:
        conn.execute("CREATE VIRTUAL TABLE chunks USING fts5(content, metadata UNINDEXED)")
        conn.executemany(
            "INSERT INTO chunks(content, metadata) VALUES (?, ?)",
            ((doc.page_content, json.dumps(doc.metadata)) for doc in documents),
        )


def _search_keywords(session_id: str, query: str, k: int) -> list[Document]:
    path = Path(_index_file(session_id))
    words = list(dict.fromkeys(re.findall(r"[^\W_]+", query.casefold())))[:32]
    if not words or not path.is_file():
        return []
    # Only literal word tokens enter the FTS query. SQLite ranks matches by BM25.
    expression = " OR ".join(f'"{word}"' for word in words)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as conn:
        rows = conn.execute(
            "SELECT content, metadata FROM chunks WHERE chunks MATCH ? ORDER BY rank LIMIT ?", (expression, k)
        )
        return [Document(page_content=text, metadata=json.loads(meta)) for text, meta in rows]


def _write_vectors(path: str, documents: list[Document]) -> None:
    texts = [doc.page_content for doc in documents]
    vectors = np.asarray(get_embeddings().embed_documents(texts), dtype=np.float32)
    if vectors.ndim != 2 or len(vectors) != len(texts) or not vectors.shape[1] or not np.isfinite(vectors).all():
        raise ValueError("Invalid embedding result")
    records = json.dumps([[doc.page_content, doc.metadata] for doc in documents], ensure_ascii=False).encode()
    with open(path, "wb") as out:
        np.savez(out, embedding=embedding_id(), vectors=vectors, documents=np.frombuffer(records, dtype=np.uint8))


def build_session_index(session_id: str, documents: list[Document]) -> int:
    """Publish a complete snapshot with one atomic rename, even on a rebuild."""
    if not documents:
        raise ValueError("no text could be extracted from the source")
    path = session_index_dir(session_id)
    os.makedirs(path, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path, delete=False) as tmp:
        name = tmp.name
    try:
        writer = _write_keywords if get_settings().embed_provider == "keyword" else _write_vectors
        writer(name, documents)
        os.replace(name, _index_file(session_id))
    finally:
        if os.path.exists(name):
            os.unlink(name)
    _evict(session_id)
    return len(documents)


def _load(session_id: str) -> FAISS | None:
    index_file = _index_file(session_id)
    try:
        stat = os.stat(index_file)
    except FileNotFoundError:
        return None
    stamp = (stat.st_ino, stat.st_mtime_ns, embedding_id())
    with _cache_lock:
        cached = _cache.get(session_id)
        if cached and cached[0] == stamp:
            _cache.move_to_end(session_id)
            return cached[1]
    try:
        with np.load(index_file, allow_pickle=False) as snapshot:
            if snapshot["embedding"].item() != embedding_id():
                log.warning("embedding model changed for session %s; re-index needed", session_id)
                return None
            vectors = snapshot["vectors"]
            records = json.loads(snapshot["documents"].tobytes())
    except FileNotFoundError:
        return None  # Concurrent deletion
    store = FAISS.from_embeddings(
        zip((record[0] for record in records), vectors, strict=True),
        get_embeddings(),
        metadatas=[record[1] for record in records],
    )
    with _cache_lock:
        _cache[session_id] = (stamp, store)
        _cache.move_to_end(session_id)
        while len(_cache) > _CACHE_SIZE:
            _cache.popitem(last=False)
    return store


def _evict(session_id: str) -> None:
    with _cache_lock:
        _cache.pop(session_id, None)


def search(session_id: str, query: str, k: int = 6) -> list[Document]:
    if get_settings().embed_provider == "keyword":
        return _search_keywords(session_id, query, k)
    store = _load(session_id)
    if store is None:
        return []
    return store.max_marginal_relevance_search(query, k=k, fetch_k=max(20, k * 4))


def delete_session_index(session_id: str) -> None:
    _evict(session_id)
    path = session_index_dir(session_id)
    if os.path.exists(path):
        shutil.rmtree(path, ignore_errors=True)


def index_exists(session_id: str) -> bool:
    return os.path.exists(_index_file(session_id))
