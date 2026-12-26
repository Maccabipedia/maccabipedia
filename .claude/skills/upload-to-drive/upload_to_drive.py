"""Copy files into a new dated subfolder of the uploads folder on the MaccabiPedia Drive, and print the links.

    uv run python .claude/skills/upload-to-drive/upload_to_drive.py --name "<what this is>" <file-or-dir> [...]

Writes only into a new subfolder "<YYYY-MM-DD> <name>" of the uploads folder. Sources are copied,
never moved. Waits for Google Drive for Desktop to sync. Two environment variables say where:

    MACCABIPEDIA_GOOGLE_DRIVE_ROOT      the local mount of the Drive
    MACCABIPEDIA_DRIVE_UPLOADS_FOLDER   the uploads folder, as a path relative to that mount
"""
import argparse
import datetime
import os
import re
import shutil
import sys
import time
from pathlib import Path

from maccabipediabot.maintenance.papers.drive_link import drive_databases, drive_links
from maccabipediabot.maintenance.videos.drive_backup import DRIVE_ROOT_ENV

UPLOADS_FOLDER_ENV = "MACCABIPEDIA_DRIVE_UPLOADS_FOLDER"
FORBIDDEN_IN_NAME = re.compile(r'[\\/:*?"<>|]')  # Windows cannot hold them, so the Drive title would differ
SYNC_TIMEOUT_SECONDS = 600
POLL_SECONDS = 15


def find_folders() -> tuple[Path, Path]:
    """The Drive root and the uploads folder inside it, from the environment."""
    missing = [name for name in (DRIVE_ROOT_ENV, UPLOADS_FOLDER_ENV) if not os.environ.get(name, "").strip()]
    if missing:
        sys.exit(f"Not set: {', '.join(missing)}. See 'Setup' in this skill's SKILL.md.")
    root = Path(os.environ[DRIVE_ROOT_ENV]).resolve()
    uploads = (root / os.environ[UPLOADS_FOLDER_ENV]).resolve()
    if uploads == root or not uploads.is_relative_to(root):
        sys.exit(f"{UPLOADS_FOLDER_ENV} must name a folder inside {root}, relative to it.")
    if not uploads.is_dir():
        sys.exit(f"Uploads folder not found at {uploads}. Is the Drive mounted?")
    return root, uploads


def subfolder_path(uploads: Path, name: str) -> Path:
    name = name.strip()
    if not name or name.endswith(".") or FORBIDDEN_IN_NAME.search(name):
        sys.exit(f"Invalid --name {name!r}: a short description, with none of \\ / : * ? \" < > | and no dot at the end.")
    return uploads / f"{datetime.date.today().isoformat()} {name}"


def copy_sources(sources: list[Path], folder: Path) -> list[Path]:
    copied = []
    for source in sources:
        target = folder / source.name
        if target.exists():
            sys.exit(f"Refusing to overwrite {target}")
        if source.is_dir():
            shutil.copytree(source, target)
        else:
            shutil.copy2(source, target)
        copied.append(target)
    return copied


def wait_for_links(paths: list[Path], root: Path) -> dict[Path, str]:
    """The Drive links of the paths, as many as synced before the timeout."""
    databases = drive_databases()
    if not databases:
        print("Drive for Desktop was not found here, so the upload is NOT CHECKED.")
        return {}
    deadline = time.monotonic() + SYNC_TIMEOUT_SECONDS
    links: dict[Path, str] = {}
    while True:
        links |= drive_links([path for path in paths if path not in links], root, databases)
        if len(links) == len(paths):
            return links
        if time.monotonic() > deadline:
            print(f"Sync not finished after {SYNC_TIMEOUT_SECONDS}s: {len(links)}/{len(paths)} have links. "
                  f"The files are in the synced folder and will upload.")
            return links
        time.sleep(POLL_SECONDS)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--name", required=True, help="what this upload is, in a few Hebrew words")
    parser.add_argument("--no-wait", action="store_true", help="copy and exit without waiting for the links")
    parser.add_argument("sources", nargs="+", type=Path)
    args = parser.parse_args(argv)

    root, uploads = find_folders()
    sources = [source.absolute() for source in args.sources]
    missing = [str(source) for source in sources if not source.exists()]
    if missing:
        sys.exit(f"Missing sources: {missing}")
    if len({source.name for source in sources}) != len(sources):
        sys.exit("Two sources share a file name; rename one first.")

    folder = subfolder_path(uploads, args.name)
    if folder.exists():
        sys.exit(f"Refusing: {folder.name} already exists. Pick another --name.")
    folder.mkdir()
    copied = copy_sources(sources, folder)
    print(f"Copied {len(copied)} item(s) to {folder}")
    if args.no_wait:
        return

    links = wait_for_links([folder, *copied], root)
    if folder in links:
        print(f"Folder: {links[folder]}")
    for path in copied:
        if path in links:
            print(f"  {path.name}: {links[path]}")


if __name__ == "__main__":
    main()
