import os
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile

from app.config import settings


def ensure_dirs() -> None:
    """Make sure upload/storage directories exist."""
    Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
    Path(settings.CHROMA_DB_PATH).mkdir(parents=True, exist_ok=True)


def save_upload_file(upload_file: UploadFile, subdir: str = "") -> str:
    """
    Save an incoming FastAPI UploadFile to disk under UPLOAD_DIR, with size validation.
    Returns the saved file's path.
    """
    ensure_dirs()

    target_dir = Path(settings.UPLOAD_DIR) / subdir
    target_dir.mkdir(parents=True, exist_ok=True)

    ext = Path(upload_file.filename or "").suffix
    unique_name = f"{uuid.uuid4().hex}{ext}"
    dest_path = target_dir / unique_name

    max_bytes = settings.MAX_FILE_SIZE_MB * 1024 * 1024
    total_written = 0

    with open(dest_path, "wb") as out_file:
        while chunk := upload_file.file.read(1024 * 1024):
            total_written += len(chunk)
            if total_written > max_bytes:
                out_file.close()
                os.remove(dest_path)
                raise HTTPException(
                    status_code=413,
                    detail=f"File exceeds max upload size of {settings.MAX_FILE_SIZE_MB} MB",
                )
            out_file.write(chunk)

    return str(dest_path)


def get_file_extension(filename: str) -> str:
    return Path(filename).suffix.lower().lstrip(".")
