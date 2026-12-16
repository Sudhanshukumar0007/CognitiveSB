from __future__ import annotations

import logging
import os
import uuid
from pathlib import Path

from flask import Blueprint, jsonify, request

import db
from config import get_settings
from loaders.file_loader import SUPPORTED_EXTENSIONS, extension_of, has_valid_signature
from loaders.youtube_loader import extract_video_id
from utils.auth import current_user_id
from utils.json_safe import parse_json_request
from utils.limiter import limiter, upload_limit
from utils.task_runner import QueueUnavailable, enqueue

log = logging.getLogger(__name__)
upload_bp = Blueprint("upload", __name__)


def _error(message: str, status: int = 400):
    return jsonify({"error": "upload_failed", "message": message}), status


def _start_ingestion(session_id: str, user_id: str, title: str, **task_kwargs):
    from tasks import process_upload

    try:
        task_id, result = enqueue(
            process_upload,
            user_id=user_id,
            session_id=session_id,
            kind="upload",
            kwargs={"session_id": session_id, **task_kwargs},
        )
    except QueueUnavailable:
        if task_kwargs.get("file_path"):
            Path(task_kwargs["file_path"]).unlink(missing_ok=True)
        db.delete_session(session_id)
        raise
    except ValueError as exc:  # inline dev mode: user-facing loader error
        return _error(str(exc), 422)
    body = {"session_id": session_id, "task_id": task_id, "title": title, "status": "ready" if result else "processing"}
    if result:
        body["chunk_count"] = result.get("chunk_count", 0)
    return jsonify(body), 200 if result else 202


@upload_bp.route("/upload", methods=["POST"])
@limiter.limit(upload_limit)
def upload():
    user_id = current_user_id()
    settings = get_settings()

    if "file" in request.files:
        file = request.files["file"]
        original_filename = (file.filename or "").strip()
        if not original_filename:
            return _error("No selected file")
        ext = extension_of(original_filename)
        if ext not in SUPPORTED_EXTENSIONS:
            return _error("Invalid file type. Allowed: PDF, DOCX, PPTX, TXT")
        head = file.stream.read(8)
        file.stream.seek(0)
        if not has_valid_signature(ext, head):
            return _error("The file content does not match its extension")

        session_id = str(uuid.uuid4())
        os.makedirs(settings.upload_dir, exist_ok=True)
        # The stored name is <uuid>.<ext>: the user-supplied filename never touches the filesystem.
        file_path = os.path.join(settings.upload_dir, f"{session_id}.{ext}")
        try:
            file.save(file_path)
            if os.path.getsize(file_path) > settings.max_upload_bytes:
                Path(file_path).unlink(missing_ok=True)
                return _error(f"File too large (max {settings.max_upload_bytes / 1048576:g} MB)", 413)
            db.create_session(session_id, user_id, original_filename, original_filename, source="file")
        except Exception:
            Path(file_path).unlink(missing_ok=True)
            raise
        return _start_ingestion(
            session_id, user_id, original_filename, file_path=file_path, display_name=original_filename
        )

    payload = parse_json_request()
    if isinstance(payload.get("youtube_url"), str):
        url = payload["youtube_url"]
        try:
            video_id = extract_video_id(url)
        except ValueError:
            return _error("Invalid YouTube URL")
        session_id = str(uuid.uuid4())
        title = f"YouTube video {video_id}"
        db.create_session(session_id, user_id, title, url, source="youtube")
        return _start_ingestion(session_id, user_id, title, youtube_url=url)

    return _error("No file or youtube_url provided")
