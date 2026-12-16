"""YouTube transcript loader.

* Strict URL parsing with a hostname allow-list and video-id validation (SEC-12).
* Optional proxy (YOUTUBE_PROXY_URL) because YouTube routinely blocks transcript
  requests from cloud-provider IP ranges (DEP-04).
"""

from __future__ import annotations

import re
from urllib.parse import parse_qs, urlparse

from langchain_core.documents import Document
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api.proxies import GenericProxyConfig

from config import get_settings

_VIDEO_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
_WATCH_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com"}
_SHORT_HOSTS = {"youtu.be"}


def extract_video_id(url: str) -> str:
    """Return the 11-character video id, or raise ValueError for anything else."""
    if not isinstance(url, str) or len(url) > 2048:
        raise ValueError("Invalid YouTube URL")
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"}:
        raise ValueError("Invalid YouTube URL")
    host = (parsed.hostname or "").lower()
    video_id = ""
    if host in _WATCH_HOSTS:
        if parsed.path == "/watch":
            video_id = parse_qs(parsed.query).get("v", [""])[0]
        elif parsed.path.startswith(("/embed/", "/shorts/", "/live/")):
            video_id = parsed.path.split("/")[2]
    elif host in _SHORT_HOSTS:
        video_id = parsed.path.lstrip("/").split("/")[0]
    if not _VIDEO_ID.match(video_id):
        raise ValueError("Invalid YouTube URL")
    return video_id


class YoutubeLoader:
    def __init__(self, url: str):
        self.url = url
        self.video_id = extract_video_id(url)

    def _client(self) -> YouTubeTranscriptApi:
        proxy = get_settings().youtube_proxy_url
        if proxy:
            return YouTubeTranscriptApi(proxy_config=GenericProxyConfig(http_url=proxy, https_url=proxy))
        return YouTubeTranscriptApi()

    def load(self) -> list[Document]:
        try:
            fetched = self._client().fetch(self.video_id)
        except Exception as exc:  # library raises many specific subclasses
            raise ValueError(
                "Could not fetch a transcript for this video. It may have captions disabled, "
                "be private/age-restricted, or YouTube may be blocking the server."
            ) from exc
        transcript = " ".join(snippet.text for snippet in fetched if snippet.text)
        if not transcript.strip():
            raise ValueError("This video has an empty transcript.")
        return [Document(page_content=transcript, metadata={"source": f"youtube:{self.video_id}"})]
