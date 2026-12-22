"""Save a downloaded newspaper page or issue in the newspaper archive on the shared Drive.

The one way a downloaded paper gets to the Drive: give the file, the paper and the date, and
get back its path there. You never pick a folder or a name. It never touches the wiki; cutting
and uploading a clip is ``upload_newspaper``.

    uv run python -m maccabipediabot.maintenance.papers.save_newspaper \\
        ~/Downloads/19331127_01.pdf --paper "דבר" --publish-date 27-11-1933 --apply
    uv run python -m maccabipediabot.maintenance.papers.save_newspaper \\
        p1.pdf p13.pdf --paper "Thuner Tagblatt" --publish-date 10-08-1995 --page 1 13 --apply

Dry run by default; ``--apply`` copies, then compares the copy with the original. Nothing in the
archive is ever overwritten, moved or deleted, and the download stays where it was. A page
that is already there is reported with its path. The paths that exist go to stdout, one per
file in the order given; everything else goes to stderr. Every file is checked before the first
is copied. Exit 1: refused or failed; a path that was printed is saved even then.

Read the paper, the date and the page off the page itself, not off the file name: the National
Library names every paper of a day alike (``19331120_01.pdf``), and other sites count from 0.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

from PIL import Image

from maccabipediabot.maintenance.papers.drive_link import drive_databases, drive_link
from maccabipediabot.maintenance.papers.newspaper_names import ISO, MONTH_FIRST, PAPERS, Paper
from maccabipediabot.maintenance.papers.search_newspaper_archive import ARCHIVE_ROOT_ENV

ARCHIVE_FOLDER = "מכביפדיה_ראשי/ארכיונים/ארכיון עיתונים"
FOREIGN_FOLDER = "ארכיון עיתונות זרה"
COLLECTOR_FOLDERS = "ארכיון סייר *"  # a private collection, by paper and year; searched, never written to
UNNUMBERED_PAGE = 0  # filed as _p0: no printed page is 0, and it cannot pass for a full issue
MACCABI_FOUNDED = date(1906, 1, 1)
DRIVE_POLL_SECONDS = 5

_KINDS = (
    (b"%PDF-", ".pdf"),
    (b"\xff\xd8\xff", ".jpg"),
    (b"\x89PNG\r\n\x1a\n", ".png"),
    (b"\x00\x00\x00\x0cjP  \r\n\x87\n", ".jp2"),
    (b"II*\x00", ".tif"),
    (b"MM\x00*", ".tif"),
)
_DATE_IN_NAME = re.compile(r"(?<!\d)((?:19|20)\d\d)(-?)(\d\d)\2(\d\d)(?!\d)")


class SaveNewspaperError(ValueError):
    """The file cannot be filed safely; the message says why and what to do."""


@dataclass(frozen=True)
class Placement:
    source: Path
    target: Path  # where it goes, or the file already there
    already_there: bool
    note: str = ""


def find_archive() -> Path:
    """The archive folder: from the environment, or from the one mounted Drive that has it."""
    configured = os.environ.get(ARCHIVE_ROOT_ENV)
    found = [Path(configured)] if configured else sorted(Path("/mnt").glob(f"*/*/{ARCHIVE_FOLDER}"))
    found = [folder for folder in found if folder.is_dir()]
    if len(found) != 1:
        raise SaveNewspaperError(f"the newspaper archive was found in {len(found)} places; is the Drive mounted? "
                                 f"Set {ARCHIVE_ROOT_ENV} to the 'ארכיון עיתונים' folder")
    return found[0]


def find_paper(name: str) -> Paper:
    wanted = unicodedata.normalize("NFC", name)
    for paper in PAPERS:
        if paper.name != wanted:
            continue
        if paper.not_archived_because:
            raise SaveNewspaperError(f"{paper.name}: {paper.not_archived_because}")
        return paper
    raise SaveNewspaperError(f"unknown paper {name!r}; known: {', '.join(p.name for p in PAPERS)} "
                             f"(a genuinely new paper is a line in PAPERS in newspaper_names.py, added on purpose)")


def check_date(source: Path, publish_date: date, today: date) -> None:
    if publish_date > today:
        raise SaveNewspaperError(f"{publish_date:%d-%m-%Y} is in the future")
    if publish_date < MACCABI_FOUNDED:
        raise SaveNewspaperError(f"{publish_date:%d-%m-%Y} is before Maccabi existed ({MACCABI_FOUNDED.year})")
    in_name = _DATE_IN_NAME.search(source.name)
    if not in_name:
        return
    try:
        named = date(int(in_name[1]), int(in_name[3]), int(in_name[4]))
    except ValueError:
        return  # eight digits that are no date
    if named != publish_date:
        raise SaveNewspaperError(f"{source.name} is dated {named:%d-%m-%Y} by its name, not {publish_date:%d-%m-%Y}. "
                                 f"Read the date on the page; if the name is the wrong one, rename the download")


def file_kind(source: Path) -> str:
    """The extension the content calls for. A site's error page saved as .pdf is refused here."""
    if not source.is_file():
        raise SaveNewspaperError(f"{source}: no such file")
    with source.open("rb") as stream:
        head = stream.read(16)
    for magic, extension in _KINDS:
        if head.startswith(magic):
            return extension
    raise SaveNewspaperError(f"{source.name} is not an image or a PDF; it starts with {head!r}. Open it: "
                             f"it may be the site's error or captcha page")


def count_pages(source: Path, kind: str) -> int:
    """How many pages the file has; refuses a broken or half-downloaded file."""
    if kind != ".pdf":
        try:
            with Image.open(source) as image:
                image.load()
        except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as error:
            raise SaveNewspaperError(f"{source.name} does not open as an image: {error}") from error
        return 1
    with source.open("rb") as stream:
        stream.seek(max(0, source.stat().st_size - 4096))
        if b"%%EOF" not in stream.read():
            raise SaveNewspaperError(f"{source.name} has no PDF ending; the download was probably cut. Get it again")
    try:
        result = subprocess.run(["pdfinfo", str(source)], capture_output=True, timeout=60)
    except (FileNotFoundError, subprocess.TimeoutExpired) as error:
        raise SaveNewspaperError(f"could not check {source.name} with pdfinfo (poppler-utils): {error}") from error
    pages = re.search(rb"^Pages:\s+(\d+)", result.stdout, re.MULTILINE)
    if result.returncode != 0 or not pages or int(pages[1]) < 1:
        raise SaveNewspaperError(f"{source.name} does not open as a PDF: {result.stderr.decode(errors='replace').strip()}")
    return int(pages[1])


def check_page(source: Path, pages: int, page: int | None, whole_issue: bool) -> None:
    if page is not None and pages > 1:
        raise SaveNewspaperError(f"{source.name} has {pages} pages, so it is an issue, not a single page; "
                                 f"drop --page or --no-page-number")
    if page is None and pages == 1 and not whole_issue:
        raise SaveNewspaperError(f"{source.name} is a single page: read its printed number and give --page N. "
                                 f"No number to read: --no-page-number. The whole issue is one page: --whole-issue")


def paper_folder(archive: Path, paper: Paper) -> Path:
    if paper.country:
        return archive / FOREIGN_FOLDER / paper.country / paper.name
    return archive / f"ארכיון {paper.name}"


def archive_path(archive: Path, paper: Paper, publish_date: date, kind: str,
                 page: int | None = None, section: str = "") -> Path:
    folder = paper_folder(archive, paper)
    kept_apart = paper.issues_folder if page is None else paper.pages_folder
    if kept_apart:
        folder /= kept_apart
    name = paper.archive_name.format(date=publish_date, paper=paper.name)
    if section:
        name += f"_{section}"
    if page is not None:
        name += f"_p{page}"
    return folder / str(publish_date.year) / f"{name}{kind}"


def file_hash(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def files_of_day(archive: Path, publish_date: date) -> dict[Path, str]:
    """Every file the archive holds for that day, with its paper's name."""
    year, found = str(publish_date.year), {}
    for paper in PAPERS:
        start = paper.archive_name.format(date=publish_date, paper=paper.name)
        for subfolder in {paper.pages_folder, paper.issues_folder}:
            for file in (paper_folder(archive, paper) / subfolder / year).glob(f"{start}*"):
                found[file] = paper.name
        for start in {ISO.format(date=publish_date), MONTH_FIRST.format(date=publish_date)}:
            for file in archive.glob(f"{COLLECTOR_FOLDERS}/{paper.name}/{year}/{start}*"):
                found[file] = paper.name
    return found


def is_cut_copy(existing: Path, source: Path) -> bool:
    size = existing.stat().st_size
    if size >= source.stat().st_size:
        return False
    with source.open("rb") as stream:
        return stream.read(size) == existing.read_bytes()


def place(source: Path, target: Path, date_in_name: str, paper: Paper, of_day: dict[Path, str]) -> Placement:
    """Where the file goes, given what the archive holds for that day and in the year's folder."""
    siblings = [f for f in target.parent.iterdir() if f.is_file()] if target.parent.is_dir() else []
    size, digest = source.stat().st_size, file_hash(source)
    for existing, name in of_day.items():
        if existing.parent == target.parent or existing.stat().st_size != size or file_hash(existing) != digest:
            continue
        if name != paper.name:
            raise SaveNewspaperError(f"{source.name} is already in the archive as {name}, not {paper.name}: {existing}. "
                                     f"Read the paper's name on the page")
        return Placement(source, existing, already_there=True, note=f" (in {existing.parent})")
    same = [f for f in siblings if f.stat().st_size == size and file_hash(f) == digest]
    for existing in sorted(same, key=lambda f: f != target):
        if existing.name.startswith(date_in_name):
            other_name = "" if existing.stem == target.stem else f" (as {existing.name}, not {target.name}: check the page number)"
            return Placement(source, existing, already_there=True, note=other_name)
    if same:
        raise SaveNewspaperError(f"{source.name} is already in the archive under another date: {same[0]}. "
                                 f"One of the two dates is wrong; read it on the page")
    for existing in siblings:
        if existing.stem.casefold() == target.stem.casefold():
            if is_cut_copy(existing, source):
                raise SaveNewspaperError(f"{existing} is the first part of this same file: another save is still "
                                         f"copying it, or was killed. Run again in a minute; if it is still "
                                         f"refused, the maintainer has to delete the cut file")
            raise SaveNewspaperError(f"the archive already has a different file for this page: {existing}. "
                                     f"Compare the two by eye; nothing there is overwritten")
    collected = [str(f) for f, name in of_day.items() if name == paper.name and f.match(f"{COLLECTOR_FOLDERS}/*/*/*")]
    note = f" (another copy of this day is in {', '.join(collected)})" if collected else ""
    return Placement(source, target, already_there=False, note=note)


def copy_checked(source: Path, target: Path) -> None:
    """Copy into the archive and compare; a copy that does not match is removed again."""
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        output = target.open("xb")  # x: fails if another session just saved it
    except FileExistsError:
        raise SaveNewspaperError(f"{target} was just created by someone else; run again") from None
    try:
        with output, source.open("rb") as original:
            shutil.copyfileobj(original, output)
            output.flush()
            os.fsync(output.fileno())
        if file_hash(target) != file_hash(source):
            raise SaveNewspaperError(f"the copy at {target} did not match {source}; it was removed, try again")
    except BaseException:
        target.unlink()  # ours: opened with x a moment ago
        raise


def plan(archive: Path, paper: Paper, publish_date: date, files: list[Path], pages: list[int] | None,
         section: str = "", whole_issue: bool = False, today: date | None = None) -> list[Placement]:
    """Check every file before any is copied."""
    of_day = files_of_day(archive, publish_date)
    placements: list[Placement] = []
    seen: dict[str, Path] = {}
    for index, source in enumerate(files):
        kind = file_kind(source)
        check_date(source, publish_date, today or date.today())
        page = pages[index] if pages else None
        check_page(source, count_pages(source, kind), page, whole_issue)
        twin = seen.setdefault(file_hash(source), source)
        if twin is not source:
            raise SaveNewspaperError(f"{twin.name} and {source.name} are the same file; one page was downloaded "
                                     f"twice, maybe in place of another")
        target = archive_path(archive, paper, publish_date, kind, page, section)
        placements.append(place(source, target, paper.archive_name.format(date=publish_date, paper=paper.name),
                                paper, of_day))
    new = [p.target.with_suffix("") for p in placements if not p.already_there]
    if len(set(new)) != len(new):
        raise SaveNewspaperError("two of the files would get the same name; give each its own --page")
    return placements


def report_drive_links(archive: Path, paths: list[Path], wait_seconds: int) -> None:
    databases = drive_databases()
    if not databases:
        _say("Drive for Desktop was not found here, so the upload to the Drive is NOT CHECKED")
        return
    deadline = time.monotonic() + wait_seconds
    waiting = list(dict.fromkeys(paths))
    while waiting:
        for path in list(waiting):
            link = drive_link(path, len(path.relative_to(archive).parts), databases)
            if link:
                _say(f"on the Drive: {path.name} {link}")
                waiting.remove(path)
        if not waiting or time.monotonic() >= deadline:
            break
        time.sleep(DRIVE_POLL_SECONDS)
    for path in waiting:
        _say(f"NOT on the Drive yet after {wait_seconds}s: {path.name}. It is in the synced folder; "
             f"run the same command again to check")


def _say(text: str) -> None:
    print(text, file=sys.stderr)


def _date(text: str) -> date:
    try:
        return datetime.strptime(text, "%d-%m-%Y").date()
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a DD-MM-YYYY date") from None


def _page(text: str) -> int:
    if not text.isdecimal() or not 1 <= int(text) <= 999:
        raise argparse.ArgumentTypeError(f"{text!r} is not a page number")
    return int(text)


def _section(text: str) -> str:
    if not re.fullmatch(r"[^\W\d_]+", text):
        raise argparse.ArgumentTypeError(f"{text!r}: one word, e.g. sport")
    return text


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("files", nargs="+", type=Path, help="the downloaded file or files, of one paper and day")
    p.add_argument("--paper", required=True, help="as in upload_newspaper")
    p.add_argument("--publish-date", required=True, type=_date, help="DD-MM-YYYY, as printed on the page")
    p.add_argument("--page", nargs="+", type=_page, metavar="N",
                   help="the printed page number of each file, in the same order; leave out for a full issue")
    p.add_argument("--section", type=_section,
                   help="only when a section has its own page numbers, e.g. sport")
    p.add_argument("--no-page-number", action="store_true",
                   help="a single page with no number to read; filed as _p0")
    p.add_argument("--whole-issue", action="store_true", help="the file has one page and that is the whole issue")
    p.add_argument("--apply", action="store_true", help="copy; without it, a dry run")
    p.add_argument("--wait", type=int, default=80, metavar="SECONDS",
                   help="with --apply: how long to wait for the file to reach the Drive (default %(default)s)")
    args = p.parse_args(argv)
    if args.page and len(args.page) != len(args.files):
        p.error(f"{len(args.files)} files but {len(args.page)} page numbers")
    if sum(map(bool, (args.page, args.no_page_number, args.whole_issue))) > 1:
        p.error("--page, --no-page-number and --whole-issue contradict each other")
    if args.no_page_number:
        args.page = [UNNUMBERED_PAGE] * len(args.files)
    if args.section and not args.page:
        p.error("--section goes with --page")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    saved: list[Path] = []
    status = 0
    try:
        paper = find_paper(args.paper)
        archive = find_archive()
        placements = plan(archive, paper, args.publish_date, args.files, args.page, args.section or "", args.whole_issue)
        for item in placements:
            if item.already_there:
                _say(f"already there: {item.source.name}{item.note}")
            elif args.apply:
                copy_checked(item.source, item.target)
                _say(f"saved: {item.source.name}{item.note}")
            else:
                _say(f"would save: {item.source.name} -> {item.target}{item.note}")
                continue
            print(item.target, flush=True)
            saved.append(item.target)
        if not args.apply and len(saved) < len(placements):
            _say("dry run: nothing was copied. Add --apply")
    except SaveNewspaperError as error:
        _say(f"REFUSED: {error}")
        status = 1
    except OSError as error:
        _say(f"FAILED: {error}")
        status = 1
    if args.apply and saved:
        report_drive_links(archive, saved, args.wait)
    return status


if __name__ == "__main__":
    sys.exit(main())
