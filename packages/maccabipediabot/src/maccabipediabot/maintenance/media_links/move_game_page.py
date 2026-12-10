"""Rename game pages, and take everything keyed to the old title along.

A bare ``page.move()`` leaves every media file tagged with the old title. The
redirect keeps links working, but game pages find their files by exact title, so the
press, photos and posters drop off the gallery, often only weeks later when the
files are next re-parsed. This does the whole rename
(.claude/maccabipedia_structure_knowledge.md §7b), in this order:

"Old names" below are the old title and every title that redirects to it.

0. When the row names a new opponent, write it into the page's opponent fields
   (``שם יריבה``, ``קבוצה1``, ``קבוצה2``) first, refusing if the page's opponent is not the
   one in the old title.
1. Move with the redirect kept (YouTube descriptions and outside links use the old URL).
   The new title may be a one-revision redirect to the old one (a page moved back).
2. Null-edit the new page (Cargo keeps the old ``_pageName`` until the page is saved),
   and wait until Cargo has the new title before touching any file.
3. Retag every file whose game tag names an old name (found by reading every File
   page once per run, the only complete source; link tables miss some).
4. Rewrite the links in every page that links an old name: series links on sibling
   games (football ``משחק1=[[title|label]]``, basketball/volleyball ``משחק קודם/הבא
   בסדרה=title``), prose links on players and articles, the redirects to the old title
   (no double redirects), and the page's own summary.
5. Purge, files first: the edited files, files already tagged with the new title,
   football tickets of the date (found by file name); then every page that links an old
   name, edited or not (series links, or a Cargo list on a season, date, referee or
   category page), the opponent pages and their hub, and every page the game page links
   to (season, competition, players, stadium, referee). A redirect is resolved and its
   target purged.
6. Verify: one games-table row at the new title, none at the old one.

    uv run python -m maccabipediabot.maintenance.media_links.move_game_page \
        --moves moves.tsv [--limit 1] [--allow-date-change] [--apply]

``moves.tsv``: old title<TAB>new title<TAB>reason[<TAB>new opponent], one move per line.
A row already moved (old is a redirect to new) is not moved again but still gets the
other steps, so a crashed run can be rerun. Dry run unless ``--apply``.
"""
import argparse
import logging
import re
import time
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

import pywikibot as pw

from maccabipediabot.common.wiki_login import get_site
from maccabipediabot.common.wiki_purge import purge_pages
from maccabipediabot.maintenance.media_links import wiki_api
from maccabipediabot.maintenance.media_links.apply import SAVE_PAUSE_SECONDS, rewrite_page, save_checked
from maccabipediabot.maintenance.media_links.scan import collect_tags
from maccabipediabot.maintenance.media_links.tags import (GAME_PREFIXES, game_date, normalise_title, opponent_of,
                                                          replace_opponent, rewrite_references)
from maccabipediabot.maintenance.tickets.ticket_names import HEBREW_MONTHS

logger = logging.getLogger(__name__)

RETAG_SUMMARY = "שיוך המשחק לכותרת החדשה של עמוד המשחק"
ALWAYS_PURGE = ("עמוד ראשי", "פורטל שחקנים")
# Football pages live in the main namespace; basketball and volleyball pages, and
# their seasons, opponents and players, in their own namespaces.
CONTENT_NS = [0, 3001, 3003]
PURGE_RETRIES, PURGE_PAUSE_SECONDS = 2, 1
# Query pages that list every game: a purge times out on the host every time, and they
# link a game only through their query, so a stale link table there misleads no reader.
NEVER_PURGE = frozenset({"QueryGames", "T"})
CARGO_TRIES, CARGO_PAUSE_SECONDS = 4, 5
REDIRECT_RE = re.compile(r"^\s*#(?:REDIRECT|הפניה)\s*\[\[([^\]|#]+)", re.IGNORECASE)


@dataclass(frozen=True)
class Move:
    old: str
    new: str
    reason: str
    opponent: str | None = None  # the new opponent name, when the rename is about the opponent


def parse_moves(text: str) -> list[Move]:
    """Rows of old<TAB>new<TAB>reason[<TAB>opponent]. Refuses a malformed row rather than guessing."""
    moves = []
    for number, line in enumerate(text.splitlines(), 1):
        if not line.strip():
            continue
        parts = [p.strip() for p in line.split("\t")]
        if len(parts) not in (3, 4) or not all(parts):
            raise ValueError(f"Line {number}: want old<TAB>new<TAB>reason[<TAB>opponent], got {line!r}")
        move = Move(*parts)
        if move.opponent and move.opponent not in move.new:
            raise ValueError(f"Line {number}: the new title does not name the opponent {move.opponent!r}")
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
    if new.exists and not (new.redirect_to == move.old and _is_bare_redirect_to(move.new, move.old)):
        logger.error("Skipped: %s already exists (MediaWiki moves only over a one-revision redirect to the old "
                     "title)", move.new)
        return None
    return TO_MOVE


def _is_bare_redirect_to(title: str, target: str) -> bool:
    """True when ``title`` redirects straight to ``target`` and has one revision: a page
    moved back to its earlier title. MediaWiki moves over such a redirect without a delete."""
    data = wiki_api.api_get({"action": "query", "titles": title, "prop": "revisions", "rvprop": "content|ids",
                             "rvslots": "main", "rvlimit": "2"})
    revisions = data["query"]["pages"][0].get("revisions", [])
    if len(revisions) != 1:
        return False
    redirect = REDIRECT_RE.match(revisions[0]["slots"]["main"]["content"])
    return bool(redirect) and normalise_title(redirect.group(1)) == target


def _move(site: pw.Site, move: Move, status: str, dry_run: bool) -> None:
    logger.info("%s: %s -> %s (%s)", status, move.old, move.new, move.reason)
    if dry_run:
        return
    if status == TO_MOVE:
        pw.Page(site, move.old).move(move.new, reason=move.reason, movetalk=True, noredirect=False)
        time.sleep(SAVE_PAUSE_SECONDS)
    pw.Page(site, move.new).touch()


def _aliases(site: pw.Site, move: Move) -> set[str]:
    """Titles that redirect to the old one (spaced ``משחק: X`` and spelling redirects).
    Media can be tagged with them and pages can link them, so they are old names too.
    Redirects to the new title count as well: on a rerun after a crash, a redirect this
    script already retargeted points at the new title, and pages linking it may be left."""
    pages = [pw.Page(site, move.old), pw.Page(site, move.new)]
    return {r.title() for page in pages if page.exists() for r in page.redirects()} - {move.new}


def _linkers(site: pw.Site, names: set[str]) -> set[str]:
    """Every page, in any namespace, that links one of ``names``: series links on other
    games, players' and articles' prose, the redirects themselves, the page's own summary."""
    return {p.title() for name in names
            for p in pw.Page(site, name).backlinks(follow_redirects=False, filter_redirects=None)}


def _ticket_files(site: pw.Site, move: Move) -> list[str]:
    """Football tickets: their template finds the game in Cargo by the date in the FILE
    NAME (``כרטיס משחק 9 בפברואר 2025.jpg``), so they carry no tag, only need a purge."""
    if move.new.split(":", 1)[0] != "משחק":
        return []
    day, month, year = game_date(move.new).split("-")
    prefixes = {f"כרטיס משחק {int(day)} ב{HEBREW_MONTHS[int(month) - 1]} {year}",
                f"כרטיס משחק {day} ב{HEBREW_MONTHS[int(month) - 1]} {year}"}
    return [p.title() for prefix in sorted(prefixes) for p in site.allpages(prefix=prefix, namespace=6)]


def _set_opponent(site: pw.Site, move: Move, title: str, dry_run: bool) -> set[str]:
    """Write the new opponent into the page's opponent fields, before the move, so the
    move's null edit stores the new title and the new opponent together. Returns the
    opponent names involved (their pages list the game and need a purge)."""
    if move.opponent is None:
        return set()
    text = pw.Page(site, title).text
    current = opponent_of(text)
    if current is None:
        raise RuntimeError(f"{title} has no |שם יריבה= line; stopping before the move")
    if current == move.opponent:
        return {current}
    if current not in move.old:
        raise RuntimeError(f"{title}: |שם יריבה={current} is not the opponent named in the old title; stopping")
    new_text, count = replace_opponent(text, current, move.opponent)
    logger.info("%s: %d opponent field(s) %s -> %s", title, count, current, move.opponent)
    save_checked(site, title, text, new_text, summary=move.reason, dry_run=dry_run)
    return {current, move.opponent}


def _with_hubs(site: pw.Site, opponents: set[str]) -> set[str]:
    """The opponent pages and the hub pages they name (``שם יריבה מרכזת=``)."""
    pages = set(opponents)
    for text in wiki_api.page_texts(sorted(opponents)).values():
        hub = re.search(r"\|\s*שם יריבה מרכזת\s*=\s*([^|}\n]+)", text)
        if hub:
            pages.add(hub.group(1).strip())
    return pages


def _fix_linkers(site: pw.Site, move: Move, names: set[str], to_purge: set[str], *, page_now: str,
                 dry_run: bool) -> None:
    """Rewrite the links in every page that links an old name. Most linkers only show the
    game through a Cargo query (seasons, categories) and have nothing to rewrite; their
    texts are read in batches and only pages that name an old title are edited.
    ``page_now`` is where the game page is now: MediaWiki keeps no link-table row for a
    page's link to itself (a summary naming its own game), so it is added by hand."""
    linkers = sorted(_linkers(site, names) | {page_now})
    for title, text in wiki_api.page_texts(linkers).items():
        if title == move.new and REDIRECT_RE.match(text):
            continue  # the redirect the move goes over (seen before the move): never point it at itself
        # Every linker lists this game (series links, or a Cargo list on a season, date,
        # referee or category page), so each is purged, edited or not; until then its
        # link table still names the old title.
        if title not in NEVER_PURGE:
            to_purge.add(title)
        if not rewrite_references(text, names, move.new, keep_links=True)[1]:
            continue
        keep_links = not title.startswith("קובץ:")  # a media tag must be a bare title
        rewrite_page(site, title, names, move.new, summary=RETAG_SUMMARY, dry_run=dry_run, keep_links=keep_links)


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
        names = {move.old} | _aliases(site, move)
        opponents = _set_opponent(site, move, move.old if status == TO_MOVE else move.new, dry_run)
        # Queued now, so a crash later in the row still purges the old opponent's page
        # (a rerun no longer knows the old name: the field already holds the new one).
        to_purge.update(_with_hubs(site, opponents))
        _move(site, move, status, dry_run)
        to_purge.add(move.new)
        if not dry_run:
            _wait_for_cargo(move)
        files = {file for name in {normalise_title(n) for n in names} for file in index.get(name, [])}
        for file in sorted(files):
            if rewrite_page(site, file, names, move.new, summary=RETAG_SUMMARY, dry_run=dry_run, keep_links=False):
                to_purge.add(file)
        # Already tagged with the new title (it was a redirect until now): their game
        # lookup missed until this move, and only a re-parse finds it.
        to_purge.update(index.get(move.new, []))
        to_purge.update(_ticket_files(site, move))
        page_now = move.old if dry_run and status == TO_MOVE else move.new
        _fix_linkers(site, move, names, to_purge, page_now=page_now, dry_run=dry_run)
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
            # Files first: the game page's gallery reads the files' Cargo rows, which a
            # file's purge re-stores, so the game page must be parsed after them.
            files = {t for t in to_purge if t.startswith("קובץ:")}
            _purge_each(site, sorted(files) + sorted(to_purge - files), dry_run=dry_run)


def _purge_each(site: pw.Site, titles: list[str], *, dry_run: bool) -> None:
    """Purge one page per request, in order. A purge with forcelinkupdate re-renders the
    page, and ten heavy ones in one request (a season, the club page reached through a
    redirect) passed the host's 45 s timeout, after which pywikibot retried for 25 minutes.
    One page per request, few retries, and a page that still fails is listed, not fatal."""
    failed = []
    retries, pw.config.max_retries = pw.config.max_retries, PURGE_RETRIES
    try:
        for title in titles:
            logger.info("Purge: %s", title)
            try:
                purge_pages(site, [title], dry_run=dry_run, chunk_size=1)
            except (pw.exceptions.ServerError, pw.exceptions.TimeoutError) as error:
                logger.warning("Purge failed, left for a rerun: %s (%s)", title, error)
                failed.append(title)
            if not dry_run:
                time.sleep(PURGE_PAUSE_SECONDS)
    finally:
        pw.config.max_retries = retries
    if failed:
        logger.warning("%d page(s) not purged; rerun the same TSV (rerun-safe) or purge them by hand: %s",
                       len(failed), " | ".join(failed))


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
