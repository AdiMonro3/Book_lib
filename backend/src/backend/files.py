"""Uploaded files (covers and EPUBs), kept in the stored_file table.

These functions only add, find and delete rows. Whoever calls them commits, so a file
and the row that points at it (like a book and its cover_url) are saved together, or
not at all.
"""

from sqlalchemy import delete
from sqlalchemy.orm import Session

from backend.models import StoredFile


def save_file(session: Session, name: str, data: bytes, media_type: str) -> None:
    """Keep a file under this name. It's saved at the next commit."""
    session.add(StoredFile(name=name, data=data, media_type=media_type))


def find_file(session: Session, name: str) -> StoredFile | None:
    """The file with this name, or None if there isn't one."""
    return session.get(StoredFile, name)


def delete_file(session: Session, name: str) -> None:
    """Delete the file with this name, if there is one. It's gone at the next commit."""
    session.execute(delete(StoredFile).where(StoredFile.name == name))
