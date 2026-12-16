"""Pydantic schemas for every structured LLM output (REL-05).

LLM JSON is validated before it is stored or sent to the UI, so a malformed
answer (missing keys, an MCQ answer index outside its options, a score of 1000)
is rejected and retried instead of crashing the frontend or corrupting progress.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


class NotePoint(BaseModel):
    bullet: str = Field(min_length=1)
    explanation: str = Field(min_length=1)
    example: str = ""
    importance: Literal["high", "medium", "low"] = "medium"

    @field_validator("importance", mode="before")
    @classmethod
    def _norm_importance(cls, value: object) -> str:
        value = str(value or "medium").strip().lower()
        return value if value in {"high", "medium", "low"} else "medium"


class Notes(BaseModel):
    points: list[NotePoint] = Field(min_length=1, max_length=12)


class Flashcard(BaseModel):
    front: str = Field(min_length=1)
    back: str = Field(min_length=1)
    explanation: str = ""
    hint: str = ""


class FlashcardDeck(BaseModel):
    cards: list[Flashcard] = Field(min_length=1, max_length=30)


class MCQ(BaseModel):
    question: str = Field(min_length=1)
    options: list[str] = Field(min_length=2, max_length=6)
    answer: int
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    explanation: str = ""

    @field_validator("difficulty", mode="before")
    @classmethod
    def _norm_difficulty(cls, value: object) -> str:
        value = str(value or "medium").strip().lower()
        return value if value in {"easy", "medium", "hard"} else "medium"

    @model_validator(mode="after")
    def _answer_in_range(self) -> MCQ:
        if not 0 <= self.answer < len(self.options):
            raise ValueError(f"answer index {self.answer} out of range for {len(self.options)} options")
        return self


class MCQSet(BaseModel):
    mcq: list[MCQ] = Field(min_length=1, max_length=25)


class ShortAnswer(BaseModel):
    question: str = Field(min_length=1)
    sample_answer: str = Field(min_length=1)


class ShortAnswerSet(BaseModel):
    short_answer: list[ShortAnswer] = Field(min_length=1, max_length=10)


class Grade(BaseModel):
    score: int = Field(ge=0, le=10)
    feedback: str = ""
    correct_concepts: list[str] = Field(default_factory=list)
    missed_concepts: list[str] = Field(default_factory=list)
    study_tip: str = ""

    @field_validator("score", mode="before")
    @classmethod
    def _round_score(cls, value: object) -> object:
        if isinstance(value, float):
            return round(value)
        return value


class GraphNode(BaseModel):
    id: str = Field(min_length=1, max_length=80)
    label: str = Field(min_length=1, max_length=120)
    subject: str = ""


class GraphEdge(BaseModel):
    source: str
    target: str
    label: str = "relates to"


class KnowledgeGraph(BaseModel):
    nodes: list[GraphNode] = Field(default_factory=list)
    edges: list[GraphEdge] = Field(default_factory=list)
