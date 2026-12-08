import hashlib
import os
from dataclasses import dataclass
from pathlib import Path

from fastapi import UploadFile

UPLOAD_CHUNK_SIZE = 1024 * 1024


class BookStorageError(RuntimeError):
    pass


class EmptyBookUploadError(BookStorageError):
    pass


class BookUploadTooLargeError(BookStorageError):
    pass


@dataclass(frozen=True, slots=True)
class StoredUpload:
    byte_count: int
    content_hash: str


def stored_book_path(upload_dir: Path, novel_id: int, original_filename: str) -> Path:
    suffix = Path(original_filename).suffix.lower()
    if suffix not in {".txt", ".epub"}:
        raise BookStorageError("Unsupported stored book format")
    return upload_dir / f"{novel_id}{suffix}"


async def save_upload(upload: UploadFile, destination: Path, *, max_bytes: int) -> StoredUpload:
    """Stream an upload to an atomic local file with a hard size limit."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial_path = destination.with_suffix(f"{destination.suffix}.part")
    total_bytes = 0
    digest = hashlib.sha256()
    try:
        with partial_path.open("xb") as output:
            while chunk := await upload.read(UPLOAD_CHUNK_SIZE):
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise BookUploadTooLargeError(f"Book exceeds the {max_bytes} byte upload limit")
                digest.update(chunk)
                output.write(chunk)
        if total_bytes == 0:
            raise EmptyBookUploadError("Uploaded book is empty")
        os.replace(partial_path, destination)
        return StoredUpload(byte_count=total_bytes, content_hash=digest.hexdigest())
    except OSError as exc:
        raise BookStorageError("Could not store uploaded book") from exc
    finally:
        partial_path.unlink(missing_ok=True)


def delete_stored_book(path: Path) -> None:
    """Remove a known upload path; callers must construct it from a trusted novel ID."""
    path.unlink(missing_ok=True)
