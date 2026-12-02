import logging
import re

from maccabipediabot.common.logging_setup import setup_logging
setup_logging(level=logging.DEBUG)

import argparse
from datetime import datetime
from typing import List, Optional

import pandas as pd
import requests

from maccabipediabot.volleyball.iva_dataproject import (
    IvaMatch, IvaMatchSummary, IvaPlayer, fetch_competition_matches, fetch_match, is_maccabi_tel_aviv)
from maccabipediabot.volleyball.iva_names import NameTranslator, load_names
from maccabipediabot.volleyball.volleyball_common import (
    IVA_DATAPROJECT_COMPETITIONS, IVA_DATAPROJECT_SEASON, TEAM_NAMES_REPLACER, STADIUMS_NAMES)
from maccabipediabot.volleyball.gamesbot_volleyball import VolleyballGame, create_or_update_volleyball_game_pages

WEB_ADDRESS_FOR_MACCABI_LEAGUE_GAMES = 'https://iva.org.il/team/?TeamId=97Kjdl&cYear=2027'
MACCABI_NAMES = ['מכבי יעדים תל-אביב', 'מכבי תל אביב', 'מכבי יעדים תל אביב']
LEAGUE_NAME_AS_IT_DISPLAYED_IN_IVA_SITE = 'ליגת על גברים'
TROPHY_NAME_AS_IT_DISPLAYED_IN_IVA_SITE = 'גביע המדינה לגברים'
LEAGUE_NAME = 'ליגת העל'
TROPHY_NAME = 'גביע המדינה'
CURRENT_SEASON = '2026/27'


def create_volleyball_game_from_dataframe_row(row: pd.Series) -> VolleyballGame:
    date_field = str(row["תאריך"])
    m = re.search(r"(\d{1,2}/\d{1,2}/\d{4}).*?(\d{1,2}:\d{2})", date_field)
    game_date = datetime.strptime(f'{m.group(1)} {m.group(2)}', '%d/%m/%Y %H:%M')

    is_home_game = row["מארחת"].strip() in MACCABI_NAMES
    home_team_name = row["מארחת"].strip()
    logging.info(f'for game date: {game_date} ({home_team_name}), is_home_game: {is_home_game}')
    opponent_name = row["אורחת"] if is_home_game else row["מארחת"]
    opponent_name = opponent_name.strip() if isinstance(opponent_name, str) else opponent_name
    stadium = row["אולם"].strip() if isinstance(row["אולם"], str) else row["אולם"]

    # The result can be float (NaN) for future games, or string with "-" in case of a played game
    if isinstance(row["תוצאה"], str) and "-" in row["תוצאה"]:
        maccabi_result, opponent_result = (row["תוצאה"].split('-')[::-1]) if is_home_game else row["תוצאה"].split('-')
    else:
        maccabi_result, opponent_result = None, None  # Future game

    if LEAGUE_NAME_AS_IT_DISPLAYED_IN_IVA_SITE in row["מסגרת"]:
        fixture = row["מסגרת"].replace(LEAGUE_NAME_AS_IT_DISPLAYED_IN_IVA_SITE, '')
        competition = LEAGUE_NAME
    elif TROPHY_NAME_AS_IT_DISPLAYED_IN_IVA_SITE in row["מסגרת"]:
        fixture = row["מסגרת"].replace(TROPHY_NAME_AS_IT_DISPLAYED_IN_IVA_SITE, '')
        competition = TROPHY_NAME
    else:
        raise RuntimeError(f'Could not find matching competition: {row["מסגרת"]}')

    return VolleyballGame(date=game_date,
                          fixture=fixture.strip(),
                          opponent=opponent_name,
                          home_game=is_home_game,
                          competition=competition,
                          season=CURRENT_SEASON,
                          stadium=stadium,
                          maccabi_result=maccabi_result,
                          opponent_result=opponent_result
                          )


def _correct_team_name(volleyball_game: VolleyballGame) -> None:
    corrected_opponent_name = TEAM_NAMES_REPLACER.get(volleyball_game.opponent, volleyball_game.opponent)
    if corrected_opponent_name == volleyball_game.opponent:
        return

    logging.info(f'Changed team name from: {volleyball_game.opponent} to: {corrected_opponent_name}')
    volleyball_game.opponent = corrected_opponent_name
    return


def _correct_stadium_name(volleyball_game: VolleyballGame) -> None:
    corrected_stadium_name = STADIUMS_NAMES.get(volleyball_game.stadium, volleyball_game.stadium)
    if corrected_stadium_name == volleyball_game.stadium:
        return

    logging.info(f'Changed stadium name from: {volleyball_game.stadium} to: {corrected_stadium_name}')
    volleyball_game.stadium = corrected_stadium_name
    return


def correct_volleyball_namings(volleyball_game: VolleyballGame):
    _correct_team_name(volleyball_game)
    _correct_stadium_name(volleyball_game)


def extract_games_metadata(include_future_games: bool = False) -> List[VolleyballGame]:
    logging.info(f'Fetching games from: {WEB_ADDRESS_FOR_MACCABI_LEAGUE_GAMES}')
    maccabi_main_page_response = requests.get(WEB_ADDRESS_FOR_MACCABI_LEAGUE_GAMES, timeout=120)

    tables = pd.read_html(maccabi_main_page_response.content, flavor="html5lib")

    if len(tables) > 1:
        raise RuntimeError("Something changed, we've found more than one table, need to be examined manually")

    games_table = tables[0]

    finished_games_count = games_table['תוצאה'].notna().sum()
    logging.info(f'Found {len(games_table)} games records, out of them we found {finished_games_count} finished games')

    all_games = []
    if include_future_games:
        games_to_fetch = games_table.iterrows()
    else:
        games_to_fetch = games_table[games_table['תוצאה'].notna()].iterrows()

    for _, game_row in games_to_fetch:
        game = create_volleyball_game_from_dataframe_row(game_row)
        correct_volleyball_namings(game)
        all_games.append(game)

    return all_games


NOT_PLAYED = 'לא-שיחק'
NO_POINTS = 'ללא-נקודות'


def format_player_entry(player: IvaPlayer, translator: NameTranslator) -> str:
    """The wiki's `name::number::points[::לא-שיחק]` (see maccabipedia_structure_knowledge.md §11)."""
    name = translator.translate('players', player.name)
    number = '' if player.number is None else str(player.number)
    if not player.played:
        return f'{name}::{number}::{NO_POINTS}::{NOT_PLAYED}'
    return f'{name}::{number}::{player.points if player.points else NO_POINTS}'


def apply_iva_match(game: VolleyballGame, summary: IvaMatchSummary, match: IvaMatch,
                    translator: NameTranslator) -> None:
    """Fill the game's box-score fields from its IVA DataProject match."""
    maccabi_is_home = is_maccabi_tel_aviv(summary.home_team)
    maccabi, opponent = (match.home, match.guest) if maccabi_is_home else (match.guest, match.home)

    maccabi_sets = sum(1 for home, guest in match.set_scores if (home > guest) == maccabi_is_home)
    opponent_sets = len(match.set_scores) - maccabi_sets
    if game.maccabi_result is not None and (int(game.maccabi_result), int(game.opponent_result)) != (maccabi_sets, opponent_sets):
        raise RuntimeError(f'{game.date:%d-%m-%Y}: iva.org.il says {game.maccabi_result}-{game.opponent_result}, '
                           f'the IVA box score sets say {maccabi_sets}-{opponent_sets}')

    game.set_scores = [(home, guest) if maccabi_is_home else (guest, home) for home, guest in match.set_scores]
    game.maccabi_coach = translator.translate('coaches', maccabi.coach) if maccabi.coach else ''
    game.opponent_coach = translator.translate('coaches', opponent.coach) if opponent.coach else ''
    if match.referees:
        game.referee = translator.translate('referees', match.referees[0])
        game.referee_helpers = ', '.join(translator.translate('referees', r) for r in match.referees[1:])
    game.crowd = match.spectators
    game.maccabi_players = [format_player_entry(p, translator) for p in maccabi.players]
    game.opponent_players = [format_player_entry(p, translator) for p in opponent.players]


def attach_iva_box_scores(games: List[VolleyballGame], translator: NameTranslator) -> None:
    """Find each played game on IVA DataProject (same day, Maccabi on one side) and fill its box score.
    A game with no IVA match keeps only what iva.org.il gave, as before."""
    if CURRENT_SEASON != IVA_DATAPROJECT_SEASON:
        logging.warning(f'IVA DataProject is set for {IVA_DATAPROJECT_SEASON}, not {CURRENT_SEASON}: no box scores')
        return

    for competition, (competition_id, phase_id) in IVA_DATAPROJECT_COMPETITIONS.items():
        summaries = [s for s in fetch_competition_matches(competition_id, phase_id)
                     if s.is_played and (is_maccabi_tel_aviv(s.home_team) or is_maccabi_tel_aviv(s.guest_team))]
        by_day = {s.date.date(): s for s in summaries}
        for game in games:
            if game.competition != competition or game.maccabi_result is None:
                continue
            summary = by_day.get(game.date.date())
            if summary is None:
                logging.warning(f'{game.date:%d-%m-%Y}: not on IVA DataProject, uploading without a box score')
                continue
            match = fetch_match(summary, competition_id, phase_id)
            apply_iva_match(game, summary, match, translator)
            logging.info(f'{game.date:%d-%m-%Y}: box score from IVA match {summary.match_id} '
                         f'({len(game.set_scores)} sets, {len(game.maccabi_players)} Maccabi players)')


def _report_unknown_names(translator: NameTranslator) -> None:
    for kind, names in translator.unknown.items():
        if names:
            logging.warning(f'No Hebrew name for these {kind}, written in English: {sorted(names)}. '
                            f'Add them to iva_names.json (or run learn_iva_names after fixing the page).')


def upload_games_from_iva_to_maccabipedia(dry_run: bool = False, only_date: Optional[str] = None) -> None:
    games_pages = extract_games_metadata()
    if only_date:
        games_pages = [g for g in games_pages if g.date.strftime('%d-%m-%Y') == only_date]
        if not games_pages:
            raise RuntimeError(f'No played game on {only_date} in {WEB_ADDRESS_FOR_MACCABI_LEAGUE_GAMES}')

    translator = NameTranslator(load_names())
    attach_iva_box_scores(games_pages, translator)
    _report_unknown_names(translator)

    create_or_update_volleyball_game_pages(games_pages, dry_run=dry_run)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Upload played Maccabi volleyball games from the IVA sites')
    parser.add_argument('--dry-run', action='store_true', help='print the pages instead of saving them')
    parser.add_argument('--date', help='only the game on this day, DD-MM-YYYY (for a canary)')
    args = parser.parse_args()
    upload_games_from_iva_to_maccabipedia(dry_run=args.dry_run, only_date=args.date)
