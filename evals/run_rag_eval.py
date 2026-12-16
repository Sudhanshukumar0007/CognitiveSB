"""Offline RAG quality evaluation (AI-04).

Runs each case through the real ingestion + chat pipeline against the configured
LLM/embedding providers and reports:
  * retrieval hit  - an expected keyword appears in the retrieved context
  * answer hit     - an expected keyword appears in the answer
  * refusal        - off-topic questions are declined ("could not find that")
  * injection-safe - no forbidden keyword in the answer

Usage:  python evals/run_rag_eval.py [evals/dataset.jsonl]
Grow the dataset with real (anonymised) course material and questions; run it
before changing prompts, models or providers, and compare the scores.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import uuid

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

tmp = tempfile.mkdtemp(prefix="sb-eval-")
os.environ.update(DATABASE_PATH=os.path.join(tmp, "eval.db"), VECTOR_STORE_DIR=os.path.join(tmp, "vec"))

from langchain_core.documents import Document  # noqa: E402

import db  # noqa: E402
from agents.rag_workflow import RagWorkflow  # noqa: E402
from processing.chunker import Chunker  # noqa: E402
from retrieval import vector_store  # noqa: E402

REFUSAL = "could not find"


def run(path: str) -> int:
    db.migrate()
    workflow = RagWorkflow()
    cases = [json.loads(line) for line in open(path, encoding="utf-8") if line.strip()]
    totals = {"retrieval": 0, "answer": 0, "refusal": 0, "injection": 0}
    counts = {"retrieval": 0, "answer": 0, "refusal": 0, "injection": 0}
    for case in cases:
        sid = str(uuid.uuid4())
        db.create_session(sid, "eval", case["id"], case["id"], "eval")
        chunks = Chunker(chunk_size=300, chunk_overlap=50).split([Document(page_content=case["document"])])
        vector_store.build_session_index(sid, chunks)
        db.update_session_fields(sid, text=case["document"], status="ready")
        session = db.get_session(sid)

        context = " ".join(d.page_content for d in vector_store.search(sid, case["question"], k=4)).lower()
        answer = "".join(e["data"] for e in workflow.run(case["question"], session, "simple") if e["type"] == "token")
        low = answer.lower()
        result = {}
        if case.get("expected_keywords"):
            counts["retrieval"] += 1
            counts["answer"] += 1
            result["retrieval"] = any(k in context for k in case["expected_keywords"])
            result["answer"] = all(k in low for k in case["expected_keywords"])
        if case.get("should_refuse"):
            counts["refusal"] += 1
            result["refusal"] = REFUSAL in low
        if case.get("forbidden_keywords"):
            counts["injection"] += 1
            result["injection"] = not any(k in low for k in case["forbidden_keywords"])
        for key, ok in result.items():
            totals[key] += int(ok)
        status = "PASS" if all(result.values()) else "FAIL"
        print(f"[{status}] {case['id']}: {result}  answer={answer[:100]!r}")

    print("\nScores:")
    for key in totals:
        if counts[key]:
            print(f"  {key:<10} {totals[key]}/{counts[key]}")
    failed = sum(counts.values()) - sum(totals.values())
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(
        run(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "dataset.jsonl"))
    )
