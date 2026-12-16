"""Choose which part of a document to send to the LLM (AI-01).

The old code sent `full_text[:6000]`, so for anything longer than a few pages the
notes/quiz/flashcards only covered the introduction. These helpers sample evenly
spaced windows across the *whole* document within the same character budget, so
the model sees the beginning, middle and end at no extra LLM cost.
"""

from __future__ import annotations

SEPARATOR = "\n\n[...]\n\n"


def _snap(text: str, start: int, end: int) -> str:
    """Trim a window to paragraph/sentence boundaries where possible."""
    window = text[start:end]
    if start > 0:
        cut = max(window.find("\n\n"), window.find(". "))
        if 0 <= cut < len(window) // 4:
            window = window[cut + 1 :]
    if end < len(text):
        cut = max(window.rfind("\n\n"), window.rfind(". "))
        if cut > len(window) * 3 // 4:
            window = window[: cut + 1]
    return window.strip()


def evenly_spaced_windows(text: str, budget: int, windows: int = 6) -> list[str]:
    text = text or ""
    if len(text) <= budget:
        return [text] if text.strip() else []
    windows = max(1, windows)
    size = budget // windows
    if windows == 1:
        return [_snap(text, 0, size)]
    step = (len(text) - size) / (windows - 1)
    out = []
    for i in range(windows):
        start = int(i * step)
        out.append(_snap(text, start, start + size))
    return [w for w in out if w]


def sample_text(text: str, budget: int, windows: int = 6) -> str:
    return SEPARATOR.join(evenly_spaced_windows(text, budget, windows))
