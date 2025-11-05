"""
Utility helper functions for the extraction system.
Simplified flat structure version.
"""
import os
import uuid
import shutil
import json
from pathlib import Path
from typing import Optional, Tuple
from datetime import datetime
from fastapi import UploadFile

from config import settings


def generate_thread_id() -> str:
    """Generate a unique thread ID for workflow tracking."""
    return f"thread_{uuid.uuid4().hex[:12]}"


def get_timestamp() -> str:
    """Get current timestamp in ISO format."""
    return datetime.utcnow().isoformat()


def validate_file_type(filename: str, allowed_types: list) -> bool:
    """Validate file type based on extension."""
    file_ext = Path(filename).suffix.lower()
    return file_ext in allowed_types


async def save_upload_file(
    file: UploadFile, destination_dir: Path, filename: Optional[str] = None
) -> Tuple[bool, str, str]:
    """Save an uploaded file to the destination directory."""
    try:
        destination_dir.mkdir(parents=True, exist_ok=True)

        if not filename:
            filename = file.filename

        file_path = destination_dir / filename
        if file_path.exists():
            name, ext = os.path.splitext(filename)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"{name}_{timestamp}{ext}"
            file_path = destination_dir / filename

        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)

        return True, str(file_path), f"File saved successfully: {filename}"

    except Exception as e:
        return False, "", f"Error saving file: {str(e)}"


def validate_file_size(file: UploadFile, max_size: int = None) -> Tuple[bool, str]:
    """Validate file size."""
    max_size = max_size or settings.MAX_UPLOAD_SIZE

    try:
        file.file.seek(0, 2)
        file_size = file.file.tell()
        file.file.seek(0)

        if file_size > max_size:
            max_mb = max_size / (1024 * 1024)
            return False, f"File size exceeds maximum allowed size of {max_mb}MB"

        return True, ""

    except Exception as e:
        return False, f"Error checking file size: {str(e)}"


def clean_filename(filename: str) -> str:
    """Clean filename by removing special characters."""
    cleaned = "".join(c for c in filename if c.isalnum() or c in "._- ").strip()
    cleaned = cleaned.replace(" ", "_")
    return cleaned


def get_file_info(file_path: str) -> dict:
    """Get information about a file."""
    path = Path(file_path)

    if not path.exists():
        return {"exists": False}

    stat = path.stat()

    return {
        "exists": True,
        "name": path.name,
        "size": stat.st_size,
        "size_mb": round(stat.st_size / (1024 * 1024), 2),
        "extension": path.suffix,
        "created": datetime.fromtimestamp(stat.st_ctime).isoformat(),
        "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
    }


def ensure_directory_exists(directory: Path):
    """Ensure a directory exists, create if it doesn't."""
    directory.mkdir(parents=True, exist_ok=True)


def delete_file(file_path: str) -> bool:
    """Delete a file."""
    try:
        path = Path(file_path)
        if path.exists():
            path.unlink()
            return True
        return False
    except Exception as e:
        print(f"Error deleting file {file_path}: {e}")
        return False


def format_error_message(error: Exception) -> str:
    """Format an exception as a user-friendly error message."""
    error_type = type(error).__name__
    error_message = str(error)
    return f"{error_type}: {error_message}"


def read_json_file(file_path: str) -> Optional[dict]:
    """Read a JSON file."""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        print(f"Error reading JSON file {file_path}: {e}")
        return None


def read_text_file(file_path: str) -> Optional[str]:
    """Read a text file."""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()
    except Exception as e:
        print(f"Error reading text file {file_path}: {e}")
        return None


def sanitize_path(path: str) -> str:
    """Sanitize a file path to prevent directory traversal attacks."""
    path = path.replace("..", "").replace("~", "")
    while path.startswith("/") or path.startswith("\\"):
        path = path[1:]
    return path
