"""Learn IVA's English names -> the wiki's Hebrew names from game pages people filled by hand.

For every played Maccabi game on IVA DataProject that already has a wiki page, pair:
players by shirt number on the same side, coaches by side, the first referee with
``שופט ראשי`` and the second with ``עוזרי שופט``. A name the map already holds keeps its
value (it may have been fixed by hand); a new name is added only when every game agrees on
it. Read-only on the wiki.

    uv run python -m maccabipediabot.volleyball.learn_iva_names [--dry-run]
"""
import argparse
import logging
import re
from collections import defaultdict
from typing import Optional

import mwparserfromhell

from maccabipediabot.common.maccabipedia_http import build_maccabipedia_session, parse_cargo_rows
from maccabipediabot.volleyball.iva_dataproject import (
    IvaTeamBox, fetch_competition_matches, fetch_match, is_maccabi_tel_aviv)
from maccabipediabot.volleyball.iva_names import load_names, save_names
from maccabipediabot.volleyball.volleyball_common import IVA_DATAPROJECT_LEARN_FROM

WIKI = "https://www.maccabipedia.co.il"
_PLAYER_ENTRY_SPLIT = re.compile(r"\n\s*,|^\s*,|,\s*\n")


def parse_wiki_players(value: str) -> dict[int, str]:
    """'name::number::points[::לא-שיחק]' entries, comma-separated -> {number: name}."""
    players = {}
    for entry in _PLAYER_ENTRY_SPLIT.split(value):
        parts = [part.strip() for part in entry.strip().strip(",").split("::")]
        if len(parts) >= 2 and parts[0] and parts[1].isdigit():
            players[int(parts[1])] = parts[0]
    return players


def _wiki_games_by_date(session, season: str) -> dict[str, dict[str, str]]:
    response = session.get(f"{WIKI}/index.php", params={
        "title": "Special:CargoExport", "tables": "Volleyball_Games", "fields": "_pageName=page,Date",
        "where": f"Season='{season}'", "limit": "500", "format": "json"}, timeout=60)
    games = {}
    for row in parse_cargo_rows(response):
        parsed = session.get(f"{WIKI}/api.php", params={
            "action": "parse", "page": row["page"], "prop": "wikitext",
            "format": "json", "formatversion": "2"}, timeout=60).json()
        template = mwparserfromhell.parse(parsed["parse"]["wikitext"]).filter_templates(
            matches=lambda t: t.name.strip() == "משחק כדורעף")[0]
        games[row["Date"]] = {str(p.name).strip(): str(p.value).strip() for p in template.params}
    return games


def _pair(candidates, kind: str, iva_name: Optional[str], hebrew: str) -> None:
    if iva_name and hebrew:
        candidates[kind][iva_name].add(hebrew)


def _pair_box(candidates, box: IvaTeamBox, wiki_players: dict[int, str]) -> None:
    for player in box.players:
        _pair(candidates, "players", player.name, wiki_players.get(player.number, ""))


def learn(dry_run: bool) -> None:
    session = build_maccabipedia_session()
    wiki_games_by_season = {}
    candidates = defaultdict(lambda: defaultdict(set))

    for season, competition_id, phase_id in IVA_DATAPROJECT_LEARN_FROM:
        if season not in wiki_games_by_season:
            wiki_games_by_season[season] = _wiki_games_by_date(session, season)
        wiki_games = wiki_games_by_season[season]
        for summary in fetch_competition_matches(competition_id, phase_id):
            if not summary.is_played or not (is_maccabi_tel_aviv(summary.home_team)
                                             or is_maccabi_tel_aviv(summary.guest_team)):
                continue
            wiki = wiki_games.get(summary.date.strftime("%Y-%m-%d"))
            if wiki is None:
                logging.info(f"{summary.date:%d-%m-%Y}: no wiki page yet, nothing to learn from")
                continue
            match = fetch_match(summary, competition_id, phase_id)
            maccabi, opponent = ((match.home, match.guest) if is_maccabi_tel_aviv(summary.home_team)
                                 else (match.guest, match.home))
            _pair_box(candidates, maccabi, parse_wiki_players(wiki.get("שחקנים מכבי", "")))
            _pair_box(candidates, opponent, parse_wiki_players(wiki.get("שחקנים יריבה", "")))
            _pair(candidates, "coaches", maccabi.coach, wiki.get("מאמן מכבי", ""))
            _pair(candidates, "coaches", opponent.coach, wiki.get("מאמן יריבה", ""))
            if len(match.referees) == 2:
                _pair(candidates, "referees", match.referees[0], wiki.get("שופט ראשי", ""))
                _pair(candidates, "referees", match.referees[1], wiki.get("עוזרי שופט", ""))

    names = load_names()
    for kind, pairs in candidates.items():
        for iva_name, hebrew_names in sorted(pairs.items()):
            known = names[kind].get(iva_name)
            if known:
                if hebrew_names != {known}:
                    logging.warning(f"{kind}: {iva_name} is '{known}' in the map; pages also say {sorted(hebrew_names)}")
                continue
            if len(hebrew_names) > 1:
                logging.warning(f"{kind}: {iva_name} -> {sorted(hebrew_names)} disagree; not learned")
                continue
            names[kind][iva_name] = next(iter(hebrew_names))
            logging.info(f"{kind}: learned {iva_name} -> {names[kind][iva_name]}")

    if dry_run:
        logging.info("Dry run: the map file was not written")
    else:
        save_names(names)
        logging.info(f"Saved {sum(len(v) for v in names.values())} names")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dry-run", action="store_true", help="report what would be learned, write nothing")
    learn(parser.parse_args().dry_run)
