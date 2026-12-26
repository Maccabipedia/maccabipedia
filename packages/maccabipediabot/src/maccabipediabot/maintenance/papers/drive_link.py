"""The Google Drive link of a file or folder in the locally synced Drive, or None while it is not uploaded.

    uv run python -m maccabipediabot.maintenance.papers.drive_link <path> [<path> ...]

Drive for Desktop keeps databases of what it synced. A file gets its Drive id there once
it is really on the Drive, so an id is also the proof that the upload finished.

The command prints one link per path and exits 1 when one is missing. It needs
MACCABIPEDIA_GOOGLE_DRIVE_ROOT.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

from maccabipediabot.maintenance.videos.drive_backup import DRIVE_ROOT_ENV

DRIVEFS_ACCOUNTS = "mnt/c/Users/*/AppData/Local/Google/DriveFS/*"
# Same tables in both. The first is small but only a partial cache: whole folders are missing from it. The
# mirror one has every file, and takes seconds to copy, so it is read only for what the first did not have.
DATABASE_NAMES = ("metadata_sqlite_db", "mirror_metadata_sqlite.db")
GOOGLE_POINTERS = {".gdoc", ".gsheet", ".gslides"}


def drive_databases() -> list[Path]:
    return [database for name in DATABASE_NAMES for database in sorted(Path("/").glob(f"{DRIVEFS_ACCOUNTS}/{name}"))]


def drive_links(paths: list[Path], root: Path, databases: list[Path]) -> dict[Path, str]:
    """The links of the paths that are on the Drive. Every folder below ``root`` must match, since names repeat."""
    links = {path: _url(path, json.loads(path.read_text(encoding="utf-8-sig"))["doc_id"])
             for path in paths if path.suffix in GOOGLE_POINTERS}  # the local file is only a pointer to the id
    for database in databases:
        if len(links) == len(paths):
            break
        # The live file is in use by Drive for Desktop: read a copy, with its write-ahead log.
        try:
            ids = _find_ids_in_copy(database, {path: path.relative_to(root).parts for path in paths if path not in links})
        except (sqlite3.Error, OSError):
            continue  # copied in the middle of a write: the same as not there yet, the caller asks again
        links.update({path: _url(path, drive_id) for path, drive_id in ids.items()})
    return links


def _url(path: Path, drive_id: str) -> str:
    if path.is_dir():
        return f"https://drive.google.com/drive/folders/{drive_id}"
    return f"https://drive.google.com/file/d/{drive_id}/view"


def _find_ids_in_copy(database: Path, titles_by_path: dict[Path, tuple[str, ...]]) -> dict[Path, str]:
    with tempfile.TemporaryDirectory() as snapshot:
        for suffix in ("", "-wal", "-shm"):
            part = database.with_name(database.name + suffix)
            if part.exists():
                shutil.copyfile(part, Path(snapshot) / part.name)
        connection = sqlite3.connect(Path(snapshot) / database.name)
        try:
            found = {path: _find_id(connection, titles) for path, titles in titles_by_path.items()}
        finally:
            connection.close()
    return {path: drive_id for path, drive_id in found.items() if drive_id}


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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paths", nargs="+", type=Path, help="files or folders inside the local Drive sync")
    args = parser.parse_args(argv)
    configured = os.environ.get(DRIVE_ROOT_ENV)
    if not configured:
        parser.error(f"set {DRIVE_ROOT_ENV} to the local mount of the shared Drive")
    root = Path(configured).resolve()
    paths = [path.resolve() for path in args.paths]
    for path in paths:
        if not path.exists():
            parser.error(f"{path}: no such file")
        if path == root or not path.is_relative_to(root):
            parser.error(f"{path} is not inside the Drive at {root}")
    databases = drive_databases()
    if not databases:
        parser.error("Drive for Desktop was not found on this machine")
    links = drive_links(paths, root, databases)
    for path in paths:
        print(f"{path.name}: {links.get(path, 'NO LINK: not on the Drive yet, or its database was busy; run again in a minute')}")
    return 0 if all(path in links for path in paths) else 1


if __name__ == "__main__":
    sys.exit(main())
