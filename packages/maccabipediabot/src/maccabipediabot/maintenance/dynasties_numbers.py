"""Keep the numbers on the "שושלות מכביסטיות" page current.

Each family on that page is a {{שושלת}} tile. The tile shows how many games the family played for
Maccabi (|מדד=) and the years they were active (|שנים=), and each grid of tiles is ordered by that
number. Families with an active player change every week, so this job recomputes the numbers from
the game records, re-sorts each grid, refreshes the "נכון ל..." date, and saves only when something
changed. Everything else on the page - names, notes, photos, links - is left exactly as it is.

A tile's people are its links in |אנשים=, plus |ללא דף= (comma-separated names, as the game records spell
them) for people shown without a link because they have no page.

What is counted, per person, summed over the family:
  - games played: distinct game pages where the person appears for Maccabi (coaching is not counted)
  - years: first and last game, as player or as coach
  - active: a game since the first game of the sport's latest season

Usage:
    uv run python -m maccabipediabot.maintenance.dynasties_numbers          # dry run: prints the diff
    uv run python -m maccabipediabot.maintenance.dynasties_numbers --live   # saves when changed
"""
from __future__ import annotations

import argparse
import datetime
import difflib
import html
import logging
import re
from dataclasses import dataclass

import pywikibot

from maccabipediabot.common.logging_setup import setup_logging
from maccabipediabot.common.wiki_login import get_site

logger = logging.getLogger(__name__)

PAGE_TITLE = "שושלות מכביסטיות"
EDIT_SUMMARY = "בוט: עדכון מספר ההופעות והשנים של המשפחות"
CARGO_LIMIT = 500

TILE = re.compile(r"\{\{שושלת\n.*?\n\}\}", re.DOTALL)
SECTION_TITLE = re.compile(r"\{\{פרק\n\|כותרת=([^\n]+)")
LINK_TARGET = re.compile(r"\[\[\s*([^|\]]+?)\s*(?:\|[^\]]*)?\]\]")
NAMESPACE_PREFIX = re.compile(r"^(?:כדורסל|כדורעף)\s*:\s*")
DATA_DATE = re.compile(r"נכון ל(\S+) (\d{4})")
HEBREW_MONTHS = ["ינואר", "פברואר", "מרץ", "אפריל", "מאי", "יוני", "יולי", "אוגוסט", "ספטמבר", "אוקטובר",
                 "נובמבר", "דצמבר"]


@dataclass(frozen=True)
class PersonRecord:
    games: int
    first: str  # ISO date of the first game, as player or coach
    last: str   # ISO date of the last game, as player or coach


@dataclass(frozen=True)
class FamilyNumbers:
    games: int
    first: str
    last: str
    active: bool


# ---- pure wikitext handling ----

def tile_param(tile: str, name: str) -> str | None:
    match = re.search(rf"^\|{re.escape(name)}=(.*)$", tile, re.MULTILINE)
    return match.group(1) if match else None


def set_tile_param(tile: str, name: str, value: str | None, after: str) -> str:
    """Set |name=value on its own line (placed after the |after= line when new); None removes it."""
    line = re.compile(rf"^\|{re.escape(name)}=.*\n", re.MULTILINE)
    if value is None:
        return line.sub("", tile)
    if line.search(tile):
        return line.sub(lambda _: f"|{name}={value}\n", tile)
    anchor = re.search(rf"^\|{re.escape(after)}=.*\n", tile, re.MULTILINE)
    position = anchor.end() if anchor else tile.index("\n") + 1
    return tile[:position] + f"|{name}={value}\n" + tile[position:]


def family_members(tile: str) -> list[str]:
    """Record names of a tile's people: its link targets without the sport namespace, plus the names in
    |ללא דף= - people shown without a link because they have no page, written as the game records name them."""
    people = tile_param(tile, "אנשים") or ""
    linked = [NAMESPACE_PREFIX.sub("", target) for target in LINK_TARGET.findall(people)]
    unlinked = [name.strip() for name in (tile_param(tile, "ללא דף") or "").split(",") if name.strip()]
    return linked + unlinked


def family_numbers(members: list[str], records: dict[str, PersonRecord], season_start: str) -> FamilyNumbers | None:
    known = [records[name] for name in members if name in records]
    if not known:
        return None
    return FamilyNumbers(games=sum(r.games for r in known), first=min(r.first for r in known),
                         last=max(r.last for r in known), active=any(r.last >= season_start for r in known))


def measure_text(numbers: FamilyNumbers) -> str:
    return "הופעה אחת" if numbers.games == 1 else f"{numbers.games} הופעות"


def years_text(numbers: FamilyNumbers) -> str:
    start, end = numbers.first[:4], numbers.last[:4]
    if numbers.active:
        return f"מ-{start}"
    return start if start == end else f"{start}–{end}"


def update_tile(tile: str, numbers: FamilyNumbers | None) -> str:
    if numbers is None or numbers.games == 0:
        tile = set_tile_param(tile, "מדד", None, after="אנשים")
        return set_tile_param(tile, "שנים", None, after="מדד")
    tile = set_tile_param(tile, "מדד", measure_text(numbers), after="אנשים")
    return set_tile_param(tile, "שנים", years_text(numbers), after="מדד")


def sort_key(numbers: FamilyNumbers | None) -> tuple:
    """Most games first; families with no records last; ties by the earlier family."""
    if numbers is None:
        return (1, 0, "")
    return (0, -numbers.games, numbers.first)


def section_of(text: str, position: int) -> str:
    titles = [m for m in SECTION_TITLE.finditer(text) if m.start() < position]
    return titles[-1].group(1).strip() if titles else ""


class PageStructureError(RuntimeError):
    """The page no longer has the shape this job edits safely; it refuses to save rather than guess."""


GRID_OPEN = '<div class="dynasty-grid">'


def _split_grid(body: str) -> list[str]:
    """The tiles of a grid body, refusing anything but tiles glued end to end, one |param= per line."""
    tiles = TILE.findall(body)
    if "".join(tiles) != body:
        raise PageStructureError(f"a grid holds something besides tiles: {body[:80]!r}")
    for tile in tiles:
        inner = tile.split("\n")[1:-1]
        if not inner or any(not line.startswith("|") for line in inner):
            raise PageStructureError(f"a tile has a line that is not a |param=: {tile[:80]!r}")
    return tiles


def refresh_page(text: str, records_by_sport: dict[str, dict[str, PersonRecord]],
                 season_starts: dict[str, str], today: datetime.date) -> str:
    """Refresh every grid in a sport with records; grids of other sports are left exactly as they are."""
    pieces, position, tiles_seen = [], 0, 0
    while (start := text.find(GRID_OPEN, position)) != -1:
        body_start = start + len(GRID_OPEN)
        end = text.find("</div>", body_start)
        if end == -1:
            raise PageStructureError("a grid is never closed")
        tiles = _split_grid(text[body_start:end])
        tiles_seen += len(tiles)
        sport = section_of(text, start)
        body = text[body_start:end]
        if sport in records_by_sport:
            numbered = []
            for tile in tiles:
                numbers = family_numbers(family_members(tile), records_by_sport[sport], season_starts[sport])
                if numbers is None and tile_param(tile, "מדד") is not None:
                    raise PageStructureError(f"a family with numbers now has no records: {tile[:80]!r}")
                numbered.append((numbers, tile))
            numbered.sort(key=lambda pair: sort_key(pair[0]))
            body = "".join(update_tile(tile, numbers) for numbers, tile in numbered)
        pieces.append(text[position:body_start] + body)
        position = end
    pieces.append(text[position:])
    if tiles_seen != text.count("{{שושלת"):
        raise PageStructureError(f"{text.count('{{שושלת')} tiles on the page but {tiles_seen} inside grids")
    return DATA_DATE.sub(f"נכון ל{HEBREW_MONTHS[today.month - 1]} {today.year}", "".join(pieces))


# ---- game records ----

# Per sport: the player query (games, first and last date per person) and the coach query.
PLAYER_QUERIES = {
    "כדורגל": dict(tables="Games_Events", field_prefix="", join_on=None, date="Date",
                   where="Team=1 AND EventType IN (1,5)"),
    "כדורסל": dict(tables="Basketball_Player_Game_Events_Summary=E,Basketball_Games=G", field_prefix="E.",
                   join_on="E._pageName=G._pageName", date="G.Date", where="E.Team=1 AND E.IsPlayed=1"),
    "כדורעף": dict(tables="Volleyball_Players_Game_Events=E,Volleyball_Games=G", field_prefix="E.",
                   join_on="E._pageName=G._pageName", date="G.Date", where="E.Team=1 AND E.IsPlayed=1"),
}
COACH_TABLES = {"כדורגל": "Football_Games", "כדורסל": "Basketball_Games", "כדורעף": "Volleyball_Games"}


def _cargo(site: pywikibot.APISite, **params) -> list[dict]:
    params = {key: value for key, value in params.items() if value is not None}
    rows = site.simple_request(action="cargoquery", limit=CARGO_LIMIT, **params).submit()["cargoquery"]
    if len(rows) >= CARGO_LIMIT:
        raise RuntimeError(f"cargo returned {len(rows)} rows for {params['tables']}, the limit; results are cut")
    return [row["title"] for row in rows]


def _quoted(names: list[str]) -> str:
    return ",".join('"{}"'.format(name.replace('"', '\\"')) for name in names)


def fetch_records(site: pywikibot.APISite, sport: str, names: list[str]) -> dict[str, PersonRecord]:
    """Games played, and first and last game as player or coach, for each named person in one sport."""
    query, prefix = PLAYER_QUERIES[sport], PLAYER_QUERIES[sport]["field_prefix"]
    records: dict[str, PersonRecord] = {}
    for row in _cargo(site, tables=query["tables"], join_on=query["join_on"],
                      fields=f"{prefix}PlayerName=n,MIN({query['date']})=f,MAX({query['date']})=l,"
                             f"COUNT(DISTINCT {prefix}_pageName)=g",
                      group_by=f"{prefix}PlayerName",
                      where=f"{query['where']} AND {prefix}PlayerName IN ({_quoted(names)})"):
        records[html.unescape(row["n"])] = PersonRecord(games=int(row["g"]), first=row["f"], last=row["l"])
    for row in _cargo(site, tables=COACH_TABLES[sport], fields="CoachMaccabi=n,MIN(Date)=f,MAX(Date)=l",
                      group_by="CoachMaccabi", where=f"CoachMaccabi IN ({_quoted(names)})"):
        name = html.unescape(row["n"])
        played = records.get(name, PersonRecord(games=0, first=row["f"], last=row["l"]))
        records[name] = PersonRecord(games=played.games, first=min(played.first, row["f"]),
                                         last=max(played.last, row["l"]))
    if not records:
        raise RuntimeError(f"no {sport} records for any of {len(names)} people; refusing to wipe the numbers")
    return records


def fetch_season_start(site: pywikibot.APISite, sport: str) -> str:
    """Date of the first game of the latest season with games: whoever played since then is active.

    Each sport starts its season at a different time, and between seasons the last one still counts."""
    table = COACH_TABLES[sport]
    latest = _cargo(site, tables=table, fields="MAX(Season)=s")[0]["s"]
    return _cargo(site, tables=table, fields="MIN(Date)=d", where=f'Season="{latest}"')[0]["d"]


def names_by_sport(text: str) -> dict[str, list[str]]:
    names: dict[str, set[str]] = {}
    for tile in TILE.finditer(text):
        sport = section_of(text, tile.start())
        if sport in PLAYER_QUERIES:
            names.setdefault(sport, set()).update(family_members(tile.group(0)))
    return {sport: sorted(people) for sport, people in names.items()}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--live", action="store_true", help="save the page (default: print the diff only)")
    options = parser.parse_args()
    setup_logging()

    site = get_site()
    page = pywikibot.Page(site, PAGE_TITLE)
    text = page.text
    records = {sport: fetch_records(site, sport, people) for sport, people in names_by_sport(text).items()}
    season_starts = {sport: fetch_season_start(site, sport) for sport in records}
    logger.info("season starts: %s", season_starts)
    refreshed = refresh_page(text, records, season_starts, datetime.date.today())

    if refreshed == text:
        logger.info("no change")
        return
    diff = difflib.unified_diff(text.splitlines(), refreshed.splitlines(), lineterm="", n=0)
    logger.info("changes:\n%s", "\n".join(diff))
    if options.live:
        page.text = refreshed
        page.save(summary=EDIT_SUMMARY, minor=True)
        logger.info("saved revision %s", page.latest_revision_id)


if __name__ == "__main__":
    main()
