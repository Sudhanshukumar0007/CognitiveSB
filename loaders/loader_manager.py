from __future__ import annotations

from langchain_core.documents import Document

from loaders.file_loader import FileLoader
from loaders.youtube_loader import YoutubeLoader


def load_source(
    *, file_path: str | None = None, youtube_url: str | None = None, display_name: str | None = None
) -> list[Document]:
    """Load documents from exactly one source: an uploaded file or a YouTube URL."""
    if bool(file_path) == bool(youtube_url):
        raise ValueError("provide exactly one of file_path or youtube_url")
    if youtube_url:
        return YoutubeLoader(youtube_url).load()
    return FileLoader(file_path, display_name).load()
