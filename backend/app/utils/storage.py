"""Private resume storage.

Files live outside ``static`` in a per-user directory and are never served
directly. Access always goes through an authenticated API route.
"""

from __future__ import annotations

import os
import uuid
from pathlib import Path

from flask import current_app
from werkzeug.datastructures import FileStorage

from .errors import ApiError

_MAGIC = {
    ".pdf": (b"%PDF",),
    # DOCX is a ZIP container.
    ".docx": (b"PK\x03\x04",),
}


def _upload_root() -> Path:
    root = Path(current_app.config["UPLOAD_DIR"])
    root.mkdir(parents=True, exist_ok=True)
    return root


def validate_resume_upload(file: FileStorage | None) -> str:
    """Validate extension, declared size and file signature. Returns extension."""
    if file is None or not file.filename:
        raise ApiError("No file uploaded", 400)

    extension = Path(file.filename).suffix.lower()
    if extension not in current_app.config["ALLOWED_RESUME_EXTENSIONS"]:
        raise ApiError("Only PDF and DOCX resumes are supported", 415)

    max_bytes = current_app.config["MAX_UPLOAD_BYTES"]
    file.stream.seek(0, os.SEEK_END)
    size = file.stream.tell()
    file.stream.seek(0)
    if size == 0:
        raise ApiError("Uploaded file is empty", 400)
    if size > max_bytes:
        raise ApiError(
            f"File is larger than {max_bytes // (1024 * 1024)} MB", 413
        )

    header = file.stream.read(8)
    file.stream.seek(0)
    if not any(header.startswith(sig) for sig in _MAGIC[extension]):
        raise ApiError("File content does not match its extension", 400)

    return extension


def save_resume_file(file: FileStorage, user_id: int) -> tuple[str, str]:
    """Persist an upload; return (absolute_path, stored_filename)."""
    extension = validate_resume_upload(file)
    user_dir = _upload_root() / f"user_{user_id}"
    user_dir.mkdir(parents=True, exist_ok=True)

    stored_name = f"{uuid.uuid4().hex}{extension}"
    destination = user_dir / stored_name
    file.save(destination)
    os.chmod(destination, 0o600)
    return str(destination), stored_name


def delete_file(path: str | None) -> None:
    if not path:
        return
    try:
        Path(path).unlink(missing_ok=True)
    except OSError:
        current_app.logger.warning("Could not delete stored resume file")


def user_storage_dir(user_id: int) -> Path:
    directory = _upload_root() / f"user_{user_id}"
    directory.mkdir(parents=True, exist_ok=True)
    return directory
