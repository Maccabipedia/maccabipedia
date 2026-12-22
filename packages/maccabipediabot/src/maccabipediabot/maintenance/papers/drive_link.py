"""The Google Drive link of a file in the locally synced Drive, or None while it is not uploaded.

Drive for Desktop keeps a small database of what it synced. A file gets its Drive id there once
it is really on the Drive, so an id is also the proof that the upload finished.
"""
from __future__ import annotations

import shutil
import sqlite3
import tempfile
from pathlib import Path

DRIVEFS_DATABASES = "mnt/c/Users/*/AppData/Local/Google/DriveFS/*/metadata_sqlite_db"


def drive_databases() -> list[Path]:
    return sorted(Path("/").glob(DRIVEFS_DATABASES))


def drive_link(path: Path, folders_to_match: int, databases: list[Path]) -> str | None:
    """``folders_to_match``: how many parent folders must match too, since names repeat across papers."""
    titles = path.parts[-(folders_to_match + 1):]
    for database in databases:
        # The live file is in use by Drive for Desktop: read a copy, with its write-ahead log.
        try:
            file_id = _find_id_in_copy(database, titles)
        except (sqlite3.Error, OSError):
            continue  # copied in the middle of a write: the same as not there yet, the caller asks again
        if file_id:
            return f"https://drive.google.com/file/d/{file_id}/view"
    return None


def _find_id_in_copy(database: Path, titles: tuple[str, ...]) -> str | None:
    with tempfile.TemporaryDirectory() as snapshot:
        for suffix in ("", "-wal", "-shm"):
            part = database.with_name(database.name + suffix)
            if part.exists():
                shutil.copyfile(part, Path(snapshot) / part.name)
        connection = sqlite3.connect(Path(snapshot) / database.name)
        try:
            return _find_id(connection, titles)
        finally:
            connection.close()


def _find_id(connection: sqlite3.Connection, titles: tuple[str, ...]) -> str | None:
    rows = connection.execute("SELECT id, stable_id FROM items WHERE local_title = ? AND trashed = 0", (titles[-1],))
    for file_id, stable_id in rows.fetchall():
        if file_id and not file_id.startswith("local") and _parents_match(connection, stable_id, titles[:-1]):
            return file_id
    return None


def _parents_match(connection: sqlite3.Connection, stable_id: int, titles: tuple[str, ...]) -> bool:
    if not titles:
        return True
    parents = connection.execute(
        "SELECT parent.stable_id FROM stable_parents link JOIN items parent ON parent.stable_id = link.parent_stable_id "
        "WHERE link.item_stable_id = ? AND parent.local_title = ?", (stable_id, titles[-1])).fetchall()
    return any(_parents_match(connection, parent, titles[:-1]) for (parent,) in parents)
