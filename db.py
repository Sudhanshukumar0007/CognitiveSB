"""SQLite persistence layer.

Design notes (see fixes.md: ARCH-02, ARCH-03, DATA-01, DATA-02, DEP-07):
* Every call opens a short-lived connection that is always closed, with
  WAL journaling, a busy timeout and foreign-key enforcement.
* Writes that merge into the session JSON run inside BEGIN IMMEDIATE so the
  read-merge-write is atomic (no lost updates between concurrent jobs).
* Schema changes are explicit, versioned migrations (`python -m db migrate`).
"""

from __future__ import annotations

import json
import logging
import os
import sqlite3
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any

from config import get_settings

log = logging.getLogger(__name__)

SESSION_STATUSES = {"processing", "ready", "failed"}
# Keys stored in dedicated columns, never duplicated inside the JSON blob.
_COLUMN_KEYS = {"full_text", "text", "session_id", "user_id", "status", "created_at"}


def utcnow_iso() -> str:
    """UTC timestamp in a lexicographically sortable format that also matches
    SQLite's strftime('%Y-%m-%dT%H:%M:%SZ', 'now')."""
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _db_path() -> str:
    return get_settings().database_path


@contextmanager
def connect(*, write: bool = False) -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(_db_path(), timeout=15, isolation_level=None)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA busy_timeout = 15000")
        conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        try:
            yield conn
        except BaseException:
            conn.execute("ROLLBACK")
            raise
        else:
            conn.execute("COMMIT")
    finally:
        conn.close()


# --------------------------------------------------------------------------- #
# Migrations
# --------------------------------------------------------------------------- #


def _columns(conn: sqlite3.Connection, table: str) -> set[str]:
    return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}


def _migration_1_base(conn: sqlite3.Connection) -> None:
    """Original schema (idempotent so it is safe on pre-migration databases)."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS sessions (
            session_id TEXT PRIMARY KEY,
            user_id TEXT,
            filename TEXT NOT NULL,
            created_at TEXT NOT NULL,
            text TEXT NOT NULL,
            data TEXT NOT NULL
        )
        """
    )
    if "user_id" not in _columns(conn, "sessions"):
        conn.execute("ALTER TABLE sessions ADD COLUMN user_id TEXT")
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL,
            FOREIGN KEY (session_id) REFERENCES sessions(session_id)
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS progress (
            session_id TEXT PRIMARY KEY,
            quiz_attempts INTEGER DEFAULT 0,
            quiz_score_total INTEGER DEFAULT 0,
            flashcards_total INTEGER DEFAULT 0,
            flashcards_mastered INTEGER DEFAULT 0,
            updated_at TEXT,
            FOREIGN KEY (session_id) REFERENCES sessions(session_id)
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS card_schedule (
            id TEXT PRIMARY KEY,
            session_id TEXT NOT NULL,
            front TEXT NOT NULL,
            easiness REAL DEFAULT 2.5,
            interval INTEGER DEFAULT 1,
            repetitions INTEGER DEFAULT 0,
            next_review TEXT,
            FOREIGN KEY (session_id) REFERENCES sessions(session_id)
        )
        """
    )


def _migration_2_production_hardening(conn: sqlite3.Connection) -> None:
    # DATA-01: card ids are only unique within a session -> composite primary key.
    conn.execute(
        """
        CREATE TABLE card_schedule_v2 (
            session_id TEXT NOT NULL REFERENCES sessions(session_id) ON DELETE CASCADE,
            id TEXT NOT NULL,
            front TEXT NOT NULL,
            easiness REAL NOT NULL DEFAULT 2.5,
            interval INTEGER NOT NULL DEFAULT 1,
            repetitions INTEGER NOT NULL DEFAULT 0,
            next_review TEXT,
            PRIMARY KEY (session_id, id)
        )
        """
    )
    conn.execute(
        """
        INSERT OR IGNORE INTO card_schedule_v2
            (session_id, id, front, easiness, interval, repetitions, next_review)
        SELECT session_id, id, front, easiness, interval, repetitions, next_review
        FROM card_schedule
        WHERE session_id IN (SELECT session_id FROM sessions)
        """
    )
    conn.execute("DROP TABLE card_schedule")
    conn.execute("ALTER TABLE card_schedule_v2 RENAME TO card_schedule")

    # REL-03: track ingestion state so failed uploads are visible and deletable.
    if "status" not in _columns(conn, "sessions"):
        conn.execute("ALTER TABLE sessions ADD COLUMN status TEXT NOT NULL DEFAULT 'ready'")

    # SEC-05: remember who started each background task.
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS tasks (
            task_id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            session_id TEXT,
            kind TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )

    # ARCH-03: indexes for every hot lookup.
    conn.execute("CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id, created_at)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_messages_session ON messages(session_id, id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_tasks_user ON tasks(user_id)")

    # ARCH-02: stop storing the full document text twice (column + JSON blob).
    rows = conn.execute("SELECT session_id, data FROM sessions").fetchall()
    for row in rows:
        try:
            data = json.loads(row["data"])
        except (TypeError, ValueError):
            data = {}
        if any(key in data for key in _COLUMN_KEYS):
            for key in _COLUMN_KEYS:
                data.pop(key, None)
            conn.execute("UPDATE sessions SET data=? WHERE session_id=?", (json.dumps(data), row["session_id"]))


MIGRATIONS = [_migration_1_base, _migration_2_production_hardening]
LATEST_VERSION = len(MIGRATIONS)


def current_version() -> int:
    with connect() as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS schema_version (version INTEGER NOT NULL)")
        row = conn.execute("SELECT MAX(version) AS v FROM schema_version").fetchone()
        return row["v"] or 0


def _backup(suffix: str) -> str | None:
    """Consistent online copy of the database (sqlite backup API) before schema changes."""
    path = _db_path()
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return None
    target = f"{path}.bak-{suffix}-{datetime.now(UTC).strftime('%Y%m%d%H%M%S')}"
    src, dst = sqlite3.connect(path), sqlite3.connect(target)
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()
    return target


def migrate() -> int:
    """Apply pending migrations. Safe to run repeatedly. Returns the new version.

    An existing database that needs upgrading is backed up first
    (<db>.bak-v<old>-<timestamp>), so a migration can always be rolled back.
    """
    version = current_version()
    if version < LATEST_VERSION:
        with connect() as conn:
            has_data = conn.execute("SELECT name FROM sqlite_master WHERE name='sessions'").fetchone() is not None
        if has_data:
            backup = _backup(f"v{version}")
            log.warning("Database backed up to %s before migrating v%s -> v%s", backup, version, LATEST_VERSION)

    # WAL is a persistent property of the database file; set it outside a transaction.
    raw = sqlite3.connect(_db_path(), timeout=15)
    try:
        raw.execute("PRAGMA journal_mode = WAL")
    finally:
        raw.close()

    for number, migration in enumerate(MIGRATIONS, start=1):
        if number <= version:
            continue
        log.info("Applying database migration %s (%s)", number, migration.__name__)
        with connect(write=True) as conn:
            migration(conn)
            conn.execute("INSERT INTO schema_version (version) VALUES (?)", (number,))
        version = number
    return version


# --------------------------------------------------------------------------- #
# Sessions
# --------------------------------------------------------------------------- #


def _row_to_session(row: sqlite3.Row) -> dict[str, Any]:
    try:
        data = json.loads(row["data"]) if row["data"] else {}
    except ValueError:
        data = {}
    data.update(
        {
            "id": row["session_id"],
            "session_id": row["session_id"],
            "user_id": row["user_id"],
            "status": row["status"],
            "created_at": row["created_at"],
            "full_text": row["text"],
        }
    )
    data.setdefault("title", row["filename"])
    data.setdefault("original_filename", row["filename"])
    return data


def create_session(session_id: str, user_id: str, title: str, original_filename: str, source: str) -> None:
    data = {"title": title, "original_filename": original_filename, "source": source, "chunk_count": 0}
    with connect(write=True) as conn:
        conn.execute(
            """
            INSERT INTO sessions (session_id, user_id, filename, created_at, text, data, status)
            VALUES (?, ?, ?, ?, '', ?, 'processing')
            """,
            (session_id, user_id, original_filename, utcnow_iso(), json.dumps(data)),
        )


def get_session(session_id: str) -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM sessions WHERE session_id=?", (session_id,)).fetchone()
    return _row_to_session(row) if row else None


def update_session_fields(
    session_id: str,
    fields: dict[str, Any] | None = None,
    *,
    text: str | None = None,
    status: str | None = None,
) -> None:
    """Atomically merge `fields` into the session JSON (DATA-02: no lost updates).

    Only the given keys are written, and the read-merge-write happens under a
    write lock, so two jobs updating different keys can never erase each other.
    """
    if status is not None and status not in SESSION_STATUSES:
        raise ValueError(f"invalid status {status!r}")
    fields = {k: v for k, v in (fields or {}).items() if k not in _COLUMN_KEYS}
    with connect(write=True) as conn:
        row = conn.execute("SELECT data FROM sessions WHERE session_id=?", (session_id,)).fetchone()
        if row is None:
            raise KeyError(session_id)
        try:
            data = json.loads(row["data"]) if row["data"] else {}
        except ValueError:
            data = {}
        data.update(fields)
        sets, params = ["data=?"], [json.dumps(data)]
        if text is not None:
            sets.append("text=?")
            params.append(text)
        if status is not None:
            sets.append("status=?")
            params.append(status)
        params.append(session_id)
        # Column names come from the fixed literals above; all values are bound parameters.
        conn.execute(f"UPDATE sessions SET {', '.join(sets)} WHERE session_id=?", params)  # noqa: S608


def mutate_session_data(session_id: str, mutator) -> Any:
    """Run `mutator(data) -> result` on the session JSON under a write lock and save it.

    For read-modify-write of nested values (e.g. one flashcard inside the deck)
    where two quick requests must not overwrite each other.
    """
    with connect(write=True) as conn:
        row = conn.execute("SELECT data FROM sessions WHERE session_id=?", (session_id,)).fetchone()
        if row is None:
            raise KeyError(session_id)
        try:
            data = json.loads(row["data"]) if row["data"] else {}
        except ValueError:
            data = {}
        result = mutator(data)
        conn.execute("UPDATE sessions SET data=? WHERE session_id=?", (json.dumps(data), session_id))
        return result


def list_sessions(user_id: str) -> list[dict[str, Any]]:
    """Session summaries for one user in a single query (ARCH-03 N+1, PERF-05)."""
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT s.session_id, s.filename, s.created_at, s.status,
                   COALESCE(json_extract(s.data, '$.title'), s.filename) AS title,
                   COALESCE(json_extract(s.data, '$.original_filename'), s.filename) AS original_filename,
                   COALESCE(json_extract(s.data, '$.chunk_count'), 0) AS chunk_count,
                   p.flashcards_total, p.flashcards_mastered
            FROM sessions s
            LEFT JOIN progress p ON p.session_id = s.session_id
            WHERE s.user_id = ?
            ORDER BY s.created_at DESC
            """,
            (user_id,),
        ).fetchall()
    result = []
    for row in rows:
        total = row["flashcards_total"] or 0
        mastered = row["flashcards_mastered"] or 0
        result.append(
            {
                "id": row["session_id"],
                "title": row["title"],
                "original_filename": row["original_filename"],
                "created_at": row["created_at"],
                "status": row["status"],
                "chunk_count": row["chunk_count"],
                "mastery_pct": round(mastered / total * 100) if total else 0,
            }
        )
    return result


def list_all_sessions() -> list[dict[str, Any]]:
    """Admin/migration helper: every session, including ownerless legacy rows."""
    with connect() as conn:
        rows = conn.execute("SELECT * FROM sessions ORDER BY created_at").fetchall()
    return [_row_to_session(row) for row in rows]


def list_session_ids_for_user(user_id: str) -> list[str]:
    with connect() as conn:
        rows = conn.execute("SELECT session_id FROM sessions WHERE user_id=?", (user_id,)).fetchall()
    return [row["session_id"] for row in rows]


def delete_session(session_id: str) -> None:
    with connect(write=True) as conn:
        conn.execute("DELETE FROM messages WHERE session_id=?", (session_id,))
        conn.execute("DELETE FROM progress WHERE session_id=?", (session_id,))
        conn.execute("DELETE FROM card_schedule WHERE session_id=?", (session_id,))
        conn.execute("DELETE FROM tasks WHERE session_id=?", (session_id,))
        conn.execute("DELETE FROM sessions WHERE session_id=?", (session_id,))


# --------------------------------------------------------------------------- #
# Chat messages
# --------------------------------------------------------------------------- #


def save_message(session_id: str, role: str, content: str) -> None:
    with connect(write=True) as conn:
        conn.execute(
            "INSERT INTO messages (session_id, role, content, created_at) VALUES (?, ?, ?, ?)",
            (session_id, role, content, utcnow_iso()),
        )


def get_history(session_id: str, limit: int = 6) -> list[dict[str, str]]:
    with connect() as conn:
        rows = conn.execute(
            "SELECT role, content FROM messages WHERE session_id=? ORDER BY id DESC LIMIT ?",
            (session_id, limit),
        ).fetchall()
    return [dict(row) for row in reversed(rows)]


def get_messages(session_id: str, limit: int = 200) -> list[dict[str, Any]]:
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT id, role, content, created_at FROM (
                SELECT id, role, content, created_at FROM messages
                WHERE session_id=? ORDER BY id DESC LIMIT ?
            ) ORDER BY id ASC
            """,
            (session_id, limit),
        ).fetchall()
    return [dict(row) for row in rows]


# --------------------------------------------------------------------------- #
# Progress
# --------------------------------------------------------------------------- #


def record_quiz_score(session_id: str, score: int) -> None:
    if not isinstance(score, int) or not 0 <= score <= 10:
        raise ValueError("score must be an integer between 0 and 10")
    with connect(write=True) as conn:
        conn.execute(
            """
            INSERT INTO progress (session_id, quiz_attempts, quiz_score_total, updated_at)
            VALUES (?, 1, ?, ?)
            ON CONFLICT(session_id) DO UPDATE SET
                quiz_attempts = quiz_attempts + 1,
                quiz_score_total = quiz_score_total + excluded.quiz_score_total,
                updated_at = excluded.updated_at
            """,
            (session_id, score, utcnow_iso()),
        )


def upsert_flashcard_progress(session_id: str, total: int, mastered: int) -> None:
    with connect(write=True) as conn:
        conn.execute(
            """
            INSERT INTO progress (session_id, flashcards_total, flashcards_mastered, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(session_id) DO UPDATE SET
                flashcards_total = excluded.flashcards_total,
                flashcards_mastered = excluded.flashcards_mastered,
                updated_at = excluded.updated_at
            """,
            (session_id, total, mastered, utcnow_iso()),
        )


def get_progress(session_id: str) -> dict[str, float | int]:
    with connect() as conn:
        row = conn.execute("SELECT * FROM progress WHERE session_id=?", (session_id,)).fetchone()
    if not row:
        return {"quiz_avg": 0, "mastery_pct": 0}
    quiz_avg = (row["quiz_score_total"] or 0) / max(row["quiz_attempts"] or 0, 1)
    mastery_pct = (row["flashcards_mastered"] or 0) / max(row["flashcards_total"] or 0, 1) * 100
    return {"quiz_avg": round(quiz_avg, 1), "mastery_pct": round(mastery_pct)}


# --------------------------------------------------------------------------- #
# Flashcard scheduling (SM-2). Every query is scoped by session_id (DATA-01).
# --------------------------------------------------------------------------- #


def replace_card_schedule(session_id: str, cards: list[dict[str, Any]]) -> None:
    """Reset the schedule for a session when its deck is (re)generated."""
    now = utcnow_iso()
    with connect(write=True) as conn:
        conn.execute("DELETE FROM card_schedule WHERE session_id=?", (session_id,))
        conn.executemany(
            "INSERT INTO card_schedule (session_id, id, front, next_review) VALUES (?, ?, ?, ?)",
            [(session_id, card["id"], card.get("front", ""), now) for card in cards],
        )


def get_card_schedule(session_id: str, card_id: str) -> sqlite3.Row | None:
    with connect() as conn:
        return conn.execute("SELECT * FROM card_schedule WHERE session_id=? AND id=?", (session_id, card_id)).fetchone()


def ensure_card_schedule(session_id: str, card_id: str, front: str) -> None:
    with connect(write=True) as conn:
        conn.execute(
            "INSERT OR IGNORE INTO card_schedule (session_id, id, front, next_review) VALUES (?, ?, ?, ?)",
            (session_id, card_id, front, utcnow_iso()),
        )


def update_card_schedule(
    session_id: str, card_id: str, easiness: float, interval: int, repetitions: int, next_review: str
) -> None:
    with connect(write=True) as conn:
        conn.execute(
            """
            UPDATE card_schedule SET easiness=?, interval=?, repetitions=?, next_review=?
            WHERE session_id=? AND id=?
            """,
            (easiness, interval, repetitions, next_review, session_id, card_id),
        )


def get_due_card_ids(session_id: str) -> list[str]:
    with connect() as conn:
        rows = conn.execute(
            """
            SELECT id FROM card_schedule
            WHERE session_id=?
            ORDER BY
                CASE WHEN next_review <= strftime('%Y-%m-%dT%H:%M:%SZ', 'now') THEN 0 ELSE 1 END,
                next_review ASC
            """,
            (session_id,),
        ).fetchall()
    return [row["id"] for row in rows]


# --------------------------------------------------------------------------- #
# Background task ownership (SEC-05)
# --------------------------------------------------------------------------- #


def record_task(task_id: str, user_id: str, session_id: str | None, kind: str) -> None:
    with connect(write=True) as conn:
        conn.execute(
            "INSERT OR REPLACE INTO tasks (task_id, user_id, session_id, kind, created_at) VALUES (?, ?, ?, ?, ?)",
            (task_id, user_id, session_id, kind, utcnow_iso()),
        )


def get_task(task_id: str) -> dict[str, Any] | None:
    with connect() as conn:
        row = conn.execute("SELECT * FROM tasks WHERE task_id=?", (task_id,)).fetchone()
    return dict(row) if row else None


def ping() -> bool:
    with connect() as conn:
        conn.execute("SELECT 1").fetchone()
    return True


if __name__ == "__main__":  # pragma: no cover - CLI entry point
    from utils.observability import configure_logging

    configure_logging()
    if len(sys.argv) > 1 and sys.argv[1] == "migrate":
        print(f"Database at schema version {migrate()} (latest {LATEST_VERSION})")
    else:
        print("usage: python -m db migrate")
        sys.exit(2)
