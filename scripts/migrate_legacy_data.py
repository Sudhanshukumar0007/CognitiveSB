"""One-off upgrade of data created by the pre-audit version of the app.

Default run (non-destructive):
  1. Backs up and migrates the SQLite schema (db.migrate()).
  2. Rebuilds a per-session vector index for every session that has stored text
     but no index (the old app kept ONE global FAISS index for all users).
  3. Reports sessions without an owner (they are inaccessible after SEC-04).

Opt-in flags:
  --rebuild-all              re-index every session (after changing EMBED_PROVIDER/EMBED_MODEL)
  --assign-owner USER_ID     give all ownerless sessions to one Supabase user id
  --delete-ownerless         permanently delete ownerless sessions
  --remove-legacy-artifacts  delete the old global index files and knowledge_graph.json

Usage:  python scripts/migrate_legacy_data.py [flags]
"""

from __future__ import annotations

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from langchain_core.documents import Document  # noqa: E402

import db  # noqa: E402
from config import BASE_DIR, get_settings  # noqa: E402
from processing.chunker import Chunker  # noqa: E402
from retrieval import vector_store  # noqa: E402
from utils.observability import configure_logging  # noqa: E402

LEGACY_FILES = ["index.faiss", "index.pkl"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--rebuild-all", action="store_true")
    owner = parser.add_mutually_exclusive_group()
    owner.add_argument("--assign-owner", metavar="USER_ID")
    owner.add_argument("--delete-ownerless", action="store_true")
    parser.add_argument("--remove-legacy-artifacts", action="store_true")
    args = parser.parse_args()

    configure_logging()
    settings = get_settings()
    print(f"Database: {settings.database_path}")
    print(f"Schema version: {db.migrate()} (latest {db.LATEST_VERSION})")

    sessions = db.list_all_sessions()
    rebuilt = skipped = failed = 0
    for session in sessions:
        sid = session["id"]
        try:
            needs = args.rebuild_all or not vector_store.index_exists(sid)
        except ValueError:
            print(f"  ! {sid}: not a UUID, skipped")
            skipped += 1
            continue
        text = (session.get("full_text") or "").strip()
        if not needs or not text:
            skipped += 1
            continue
        try:
            docs = [Document(page_content=text, metadata={"source": session.get("original_filename", "document")})]
            chunks = Chunker().split(docs)
            for chunk in chunks:
                chunk.metadata["session_id"] = sid
            count = vector_store.build_session_index(sid, chunks)
            db.update_session_fields(sid, {"chunk_count": count}, status="ready")
            rebuilt += 1
            print(f"  + {sid}: indexed {count} chunks")
        except Exception as exc:
            failed += 1
            print(f"  ! {sid}: {exc}")
    print(f"Indexes: {rebuilt} rebuilt, {skipped} skipped, {failed} failed")

    ownerless = [s for s in sessions if not s.get("user_id")]
    print(f"Ownerless sessions: {len(ownerless)}")
    if ownerless and args.assign_owner:
        with db.connect(write=True) as conn:
            conn.execute("UPDATE sessions SET user_id=? WHERE user_id IS NULL OR user_id=''", (args.assign_owner,))
        print(f"  assigned to {args.assign_owner}")
    elif ownerless and args.delete_ownerless:
        for session in ownerless:
            if _is_uuid(session["id"]):
                vector_store.delete_session_index(session["id"])
            db.delete_session(session["id"])
        print("  deleted")
    elif ownerless:
        print("  (inaccessible until you pass --assign-owner USER_ID or --delete-ownerless)")

    if args.remove_legacy_artifacts:
        for name in LEGACY_FILES:
            path = os.path.join(settings.vector_store_dir, name)
            if os.path.exists(path):
                os.remove(path)
                print(f"  removed {path}")
        graph = os.path.join(BASE_DIR, "knowledge_graph.json")
        if os.path.exists(graph):
            os.remove(graph)
            print(f"  removed {graph}")
    return 1 if failed else 0


def _is_uuid(value: str) -> bool:
    try:
        vector_store.session_index_dir(value)
        return True
    except ValueError:
        return False


if __name__ == "__main__":
    raise SystemExit(main())
