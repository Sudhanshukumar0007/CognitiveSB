"""Retrieval-augmented chat over a single study session."""

from __future__ import annotations

import logging
from collections.abc import Iterator

from langchain_core.documents import Document
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder

import db
from agents.prompts import CHAT_MODES, SIMPLE_SYSTEM
from llm.factory import chat_model
from processing.context import sample_text
from retrieval import vector_store

log = logging.getLogger(__name__)

# DATA-03: history is injected as message *objects* through MessagesPlaceholder.
# The old code put past messages into from_messages() as template strings, so any
# earlier message containing "{" or "}" (code, JSON, LaTeX) made every following
# chat in that session fail with "missing variables".
_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", "{system_prompt}"),
        MessagesPlaceholder("history"),
        ("human", "<material>\n{context}\n</material>\n\n{message}"),
    ]
)

FALLBACK_CONTEXT_CHARS = 8000


def _to_messages(history: list[dict[str, str]]) -> list[BaseMessage]:
    messages: list[BaseMessage] = []
    for item in history:
        if item["role"] == "user":
            messages.append(HumanMessage(content=item["content"]))
        elif item["role"] == "assistant":
            messages.append(AIMessage(content=item["content"]))
    return messages


class RagWorkflow:
    def __init__(self) -> None:
        self.model = chat_model(purpose="chat", temperature=0.3, max_tokens=1024, streaming=True)
        self.chain = _PROMPT | self.model

    @staticmethod
    def _retrieve(session: dict, message: str) -> list[Document]:
        session_id = session["id"]
        try:
            docs = vector_store.search(session_id, message, k=6)
        except Exception:
            log.exception("vector search failed for session %s", session_id)
            docs = []
        if docs:
            return docs
        full_text = (session.get("full_text") or "").strip()
        if not full_text:
            return []
        return [
            Document(
                page_content=sample_text(full_text, FALLBACK_CONTEXT_CHARS),
                metadata={"source": session.get("original_filename", "uploaded material"), "fallback": True},
            )
        ]

    def run(self, message: str, session: dict, mode: str) -> Iterator[dict]:
        session_id = session["id"]
        docs = self._retrieve(session, message)
        if not docs:
            yield {
                "type": "token",
                "data": "I could not find any uploaded material for this chat. Please upload the right file and try again.",
            }
            yield {"type": "citations", "data": []}
            return

        context = "\n\n---\n\n".join(doc.page_content for doc in docs)
        history = _to_messages(db.get_history(session_id, limit=6))
        inputs = {
            "system_prompt": CHAT_MODES.get(mode, SIMPLE_SYSTEM),
            "history": history,
            "context": context,
            "message": message,
        }

        answer_parts: list[str] = []
        for chunk in self.chain.stream(inputs):
            if chunk.content:
                answer_parts.append(chunk.content)
                yield {"type": "token", "data": chunk.content}

        answer = "".join(answer_parts)
        # Persist the exchange only once it completed, so a failed stream does not
        # leave an unanswered user turn in the history.
        if answer:
            db.save_message(session_id, "user", message)
            db.save_message(session_id, "assistant", answer)

        citations = []
        for doc in docs:
            meta = doc.metadata or {}
            citations.append(
                {
                    "text": doc.page_content[:120] + ("..." if len(doc.page_content) > 120 else ""),
                    "page": meta.get("page"),
                    "source": meta.get("source", "document"),
                }
            )
        yield {"type": "citations", "data": citations}
