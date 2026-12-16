"""Grounded text and structured-JSON generation."""

from __future__ import annotations

import logging
from typing import TypeVar

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from pydantic import BaseModel, ValidationError

from agents.prompts import GENERATION_SYSTEM
from llm.factory import chat_model
from utils.json_helper import extract_json

log = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

# {context} and {task} are template *variables*: their values may contain any
# characters (including braces) without breaking the template.
_PROMPT = ChatPromptTemplate.from_messages(
    [
        ("system", GENERATION_SYSTEM),
        ("human", "<material>\n{context}\n</material>\n\nTask:\n{task}"),
    ]
)


class LLMOutputError(RuntimeError):
    """The model did not return valid output after retrying."""


class Generator:
    def __init__(self, *, json_mode: bool = False, purpose: str = "generate", max_tokens: int = 3000):
        self.json_mode = json_mode
        self.chain = (
            _PROMPT | chat_model(purpose=purpose, json_mode=json_mode, max_tokens=max_tokens) | StrOutputParser()
        )

    def text(self, context: str, task: str) -> str:
        return self.chain.invoke({"context": context, "task": task}).strip()

    def structured(self, context: str, task: str, schema: type[T], *, attempts: int = 2) -> T:
        """Generate JSON and validate it against `schema`, retrying once with the error."""
        last_error = ""
        current_task = task
        for attempt in range(1, attempts + 1):
            raw = self.chain.invoke({"context": context, "task": current_task})
            data = extract_json(raw)
            if data is None:
                last_error = "output was not valid JSON"
            else:
                try:
                    return schema.model_validate(data)
                except ValidationError as exc:
                    last_error = str(exc)[:800]
            log.warning("LLM output failed validation (attempt %s/%s): %s", attempt, attempts, last_error[:200])
            current_task = (
                f"{task}\n\nYour previous answer was rejected because: {last_error}\n"
                "Return ONLY corrected JSON in the exact shape requested."
            )
        raise LLMOutputError(f"model output failed validation: {last_error[:200]}")
