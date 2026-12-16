"""Knowledge-graph extraction for one session.

Extraction safeguards:
* PERF-01: at most GRAPH_MAX_LLM_CALLS calls per document (was one call per
  800-char chunk -> ~1,000 calls for a textbook).
* DATA-05: always returns a dict or raises a clear error (never None).
* DATA-07: mastery starts at 0 instead of a random number shown as real data.
* DATA-08: no more global knowledge_graph.json shared by every user.
* REL-06: the job fails if every extraction call fails, instead of reporting
  success with an empty graph.
* Extra: edges that reference unknown node ids are dropped (they crash the
  force-graph renderer in the frontend).
"""

from __future__ import annotations

import logging
import re
from concurrent.futures import ThreadPoolExecutor, as_completed

from agents.schemas import KnowledgeGraph
from config import get_settings
from llm.generator import Generator
from processing.context import evenly_spaced_windows

log = logging.getLogger(__name__)

WINDOW_CHARS = 6000

GRAPH_TASK = """Extract a hierarchical learning route from this part of the material: key concepts as nodes and the relationships between them as edges.
Start from the most general or fundamental concept (the root) and branch out to its characteristics, types, models, then solutions or specific details.
Extract up to 10 nodes. Node ids are lowercase snake_case derived from the concept name (e.g. "gradient_descent").
Every edge's source and target must be ids of nodes you returned.
Return JSON in this exact shape:
{"nodes": [{"id": "snake_case_id", "label": "Display Name", "subject": "General subject area"}], "edges": [{"source": "node_id", "target": "node_id", "label": "relationship, e.g. includes, requires"}]}"""

_ID_CLEAN = re.compile(r"[^a-z0-9_]+")


def _norm_id(value: str) -> str:
    return _ID_CLEAN.sub("_", value.strip().lower()).strip("_")[:80]


class GraphExtractionError(RuntimeError):
    pass


def extract_knowledge_graph(full_text: str) -> dict:
    settings = get_settings()
    max_calls = max(1, settings.graph_max_llm_calls)
    windows = evenly_spaced_windows(full_text, budget=WINDOW_CHARS * max_calls, windows=max_calls)
    if not windows:
        raise GraphExtractionError("No text available to build a graph from")
    # Short documents: split sequentially instead of sending one tiny window per call.
    if len(windows) == 1 and len(windows[0]) > WINDOW_CHARS:
        text = windows[0]
        windows = [text[i : i + WINDOW_CHARS] for i in range(0, len(text), WINDOW_CHARS)][:max_calls]

    generator = Generator(json_mode=True, purpose="graph", max_tokens=1500)
    nodes: dict[str, dict] = {}
    edges: list[dict] = []
    failures = 0

    with ThreadPoolExecutor(max_workers=min(4, len(windows))) as pool:
        futures = [pool.submit(generator.structured, window, GRAPH_TASK, KnowledgeGraph) for window in windows]
        for future in as_completed(futures):
            try:
                partial: KnowledgeGraph = future.result()
            except Exception:
                failures += 1
                log.exception("graph extraction window failed")
                continue
            for node in partial.nodes:
                node_id = _norm_id(node.id) or _norm_id(node.label)
                if node_id and node_id not in nodes:
                    nodes[node_id] = {"id": node_id, "label": node.label, "subject": node.subject, "mastery": 0}
            for edge in partial.edges:
                edges.append({"source": _norm_id(edge.source), "target": _norm_id(edge.target), "label": edge.label})

    if failures == len(windows):
        raise GraphExtractionError("Graph extraction failed for every part of the document")

    seen: set[tuple[str, str]] = set()
    links = []
    for edge in edges:
        key = (edge["source"], edge["target"])
        if edge["source"] in nodes and edge["target"] in nodes and edge["source"] != edge["target"] and key not in seen:
            seen.add(key)
            links.append(edge)

    log.info(
        "graph extracted: %s nodes, %s links, %s/%s windows failed", len(nodes), len(links), failures, len(windows)
    )
    return {"nodes": list(nodes.values()), "links": links}
