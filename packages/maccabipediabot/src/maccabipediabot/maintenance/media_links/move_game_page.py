"""Rename game pages, and take everything keyed to the old title along.

A bare ``page.move()`` leaves every media file tagged with the old title. The
redirect keeps links working, but game pages find their files by exact title, so the
press, photos and posters drop off the gallery, often only weeks later when the
files are next re-parsed. This does the whole rename
(.claude/maccabipedia_structure_knowledge.md §7b), in this order:

1. Move with the redirect kept (YouTube descriptions and outside links use the old URL).
   Redirects that pointed at the old title become double redirects; fix them by hand.
2. Null-edit the new page (Cargo keeps the old ``_pageName`` until the page is saved),
   and wait until Cargo has the new title before touching any file.
3. Retag every file whose game tag names the old title (found by reading every File
   page once per run, the only complete source; link tables miss some).
4. Update series links on sibling game pages (football ``משחק1=[[title|label]]``,
   basketball/volleyball ``משחק קודם/הבא בסדרה=title``).
5. Purge the new page, the edited pages, and every page the game page links to (season,
   opponent, competition, players, stadium, referee), all of which list games from Cargo.
6. Verify: one games-table row at the new title, none at the old one.

    uv run python -m maccabipediabot.maintenance.media_links.move_game_page \
        --moves moves.tsv [--limit 1] [--allow-date-change] [--apply]

``moves.tsv``: old title<TAB>new title<TAB>reason, one move per line. A row already
moved (old is a redirect to new) is not moved again but still gets steps 2-6, so a
crashed run can be rerun. Dry run unless ``--apply``.
"""
import argparse
import logging
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import pywikibot as pw

from maccabipediabot.common.wiki_login import get_site
from maccabipediabot.common.wiki_purge import purge_pages
from maccabipediabot.maintenance.media_links import wiki_api
from maccabipediabot.maintenance.media_links.apply import SAVE_PAUSE_SECONDS, retag_page
from maccabipediabot.maintenance.media_links.scan import collect_tags
from maccabipediabot.maintenance.media_links.tags import GAME_PREFIXES, game_date

logger = logging.getLogger(__name__)

RETAG_SUMMARY = "שיוך המשחק לכותרת החדשה של עמוד המשחק"
ALWAYS_PURGE = ("עמוד ראשי", "פורטל שחקנים")
# Football pages live in the main namespace; basketball and volleyball pages, and
# their seasons, opponents and players, in their own namespaces.
CONTENT_NS = [0, 3001, 3003]
PURGE_CHUNK = 10
CARGO_TRIES, CARGO_PAUSE_SECONDS = 4, 5


@dataclass(frozen=True)
class Move:
    old: str
    new: str
    reason: str


def parse_moves(text: str) -> list[Move]:
    """Rows of old<TAB>new<TAB>reason. Refuses a malformed row rather than guessing."""
    moves = []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        parts = [p.strip() for p in line.split("\t")]
        if len(parts) != 3 or not all(parts):
            raise ValueError(f"Line {number}: want old<TAB>new<TAB>reason, got {line!r}")
        move = Move(*parts)
        for title in (move.old, move.new):
            prefix = title.split(":", 1)[0]
            if prefix not in GAME_PREFIXES or not game_date(title) or title.startswith(f"{prefix}: "):
                raise ValueError(f"Line {number}: {title!r} is not a game title (prefix:DD-MM-YYYY ...)")
        if move.old.split(":", 1)[0] != move.new.split(":", 1)[0]:
            raise ValueError(f"Line {number}: a move cannot change the sport prefix")
        if move.old == move.new:
            raise ValueError(f"Line {number}: old and new titles are the same")
        moves.append(move)
    return moves


def date_changes(move: Move) -> bool:
    return game_date(move.old) != game_date(move.new)


def build_tag_index() -> dict[str, list[str]]:
    """Normalised game title -> files whose tag names it, read from every File page."""
    index = defaultdict(list)
    for file, _, tag in collect_tags(wiki_api.iter_file_pages()):
        index[tag.title].append(file)
    return index


TO_MOVE, ALREADY_MOVED = "to move", "already moved"


def _status(move: Move, allow_date_change: bool) -> str | None:
    """TO_MOVE, ALREADY_MOVED (a rerun after a crash), or None when the row is refused."""
    if date_changes(move) and not allow_date_change:
        logger.error("Skipped: %s changes the date. Tickets, posters and scarves are found by the date in their FILE "
                     "NAME, so they need renaming by hand; rerun with --allow-date-change once planned.", move.old)
        return None
    found = wiki_api.resolve_titles([move.old, move.new])
    old, new = found[move.old], found[move.new]
    if old.redirect_to == move.new:
        return ALREADY_MOVED
    if not old.exists or old.redirect_to:
        logger.error("Skipped: %s does not exist or redirects elsewhere (%s)", move.old, old.redirect_to)
        return None
    if new.exists:
        logger.error("Skipped: %s already exists", move.new)
        return None
    return TO_MOVE


def _move(site: pw.Site, move: Move, status: str, dry_run: bool) -> None:
    logger.info("%s: %s -> %s (%s)", status, move.old, move.new, move.reason)
    if dry_run:
        return
    if status == TO_MOVE:
        pw.Page(site, move.old).move(move.new, reason=move.reason, movetalk=True, noredirect=False)
        time.sleep(SAVE_PAUSE_SECONDS)
    pw.Page(site, move.new).touch()


def _siblings(site: pw.Site, move: Move) -> list[str]:
    """Game pages that link the old title: series links are written as links."""
    old = pw.Page(site, move.old)
    return [p.title() for p in old.backlinks(follow_redirects=False, filter_redirects=False, namespaces=CONTENT_NS)
            if p.title().split(":", 1)[0] in GAME_PREFIXES and p.title() != move.new]


def _wait_for_cargo(move: Move) -> None:
    """Retag only once Cargo knows the new title: a file saved before that parses with a
    miss, and nothing re-parses it later on this host."""
    for _ in range(CARGO_TRIES):
        if wiki_api.games_rows(move.new) == 1:
            return
        time.sleep(CARGO_PAUSE_SECONDS)
    raise RuntimeError(f"Cargo has no single row at {move.new} after the move and null edit; stopping before "
                       "any retag. Null-edit the page by hand, then rerun (the row is rerun-safe).")


def _run_moves(site: pw.Site, moves: list[Move], to_purge: set[str], *, dry_run: bool,
               allow_date_change: bool) -> None:
    """Do the moves, adding every page that needs a purge to ``to_purge`` as soon as it changes."""
    planned = [(move, status) for move in moves if (status := _status(move, allow_date_change))]
    if not planned:
        logger.info("Nothing to do")
        return
    index = build_tag_index()
    for move, status in planned:
        _move(site, move, status, dry_run)
        to_purge.add(move.new)
        if not dry_run:
            _wait_for_cargo(move)
        for file in index.get(move.old, []):
            if retag_page(site, file, move.old, move.new, summary=RETAG_SUMMARY, dry_run=dry_run):
                to_purge.add(file)
        # Siblings link to this game, so they are purged even when nothing in them was edited.
        for sibling in _siblings(site, move):
            to_purge.add(sibling)
            retag_page(site, sibling, move.old, move.new, summary=RETAG_SUMMARY, dry_run=dry_run, keep_links=True)
        if date_changes(move):
            logger.warning("Date changed: rename the files named by %s (football tickets and posters, "
                           "volleyball tickets and scarves) by hand", game_date(move.old))
        if not dry_run:
            to_purge.update(p.title() for p in pw.Page(site, move.new).linkedPages(namespaces=CONTENT_NS))
            _verify(move)


def run(site: pw.Site, moves: list[Move], *, dry_run: bool, allow_date_change: bool) -> None:
    to_purge = set(ALWAYS_PURGE)
    try:
        _run_moves(site, moves, to_purge, dry_run=dry_run, allow_date_change=allow_date_change)
    finally:
        # Also after an error mid-batch: pages already edited must not stay stale.
        if to_purge != set(ALWAYS_PURGE):
            purge_pages(site, to_purge, dry_run=dry_run, chunk_size=PURGE_CHUNK)


def _verify(move: Move) -> None:
    new_rows, old_rows = wiki_api.games_rows(move.new), wiki_api.games_rows(move.old)
    if new_rows != 1 or old_rows != 0:
        raise RuntimeError(f"Cargo after moving {move.old}: {new_rows} rows at the new title, {old_rows} at the old "
                           "(want 1 and 0). A null edit of the new page usually fixes it.")
    logger.info("Verified: %s", move.new)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--moves", type=Path, required=True, help="old<TAB>new<TAB>reason per line")
    parser.add_argument("--limit", type=int, help="do only the first N moves")
    parser.add_argument("--allow-date-change", action="store_true",
                        help="move rows whose date changes (their file-name-keyed media need renaming by hand)")
    parser.add_argument("--apply", action="store_true", help="move and save; without it, only print what it would do")
    args = parser.parse_args()

    moves = parse_moves(args.moves.read_text(encoding="utf-8"))
    if args.limit is not None:
        moves = moves[:args.limit]
    run(get_site(), moves, dry_run=not args.apply, allow_date_change=args.allow_date_change)


if __name__ == "__main__":
    main()
