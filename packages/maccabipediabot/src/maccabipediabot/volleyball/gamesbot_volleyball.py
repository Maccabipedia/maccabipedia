import logging
from datetime import datetime
from pathlib import Path
from typing import List

from maccabipediabot.common.wiki_login import get_site


from maccabipediabot.common.logging_setup import setup_logging
from maccabipediabot.common.page_names import build_volleyball_game_page_name
from maccabipediabot.common.paths import volleyball_root
from maccabipediabot.common.prettify_games_pages import prettify_game_page_text
from maccabipediabot.common.wiki_purge import purge_pages
from maccabipediabot.volleyball.volleyball_game import VolleyballGame

import pywikibot as pw
from mwparserfromhell.nodes.template import Template

site = get_site()

setup_logging(level=logging.INFO)

ALLOWED_SEASONS = ['1999-00']

volleyball_games_prefix = "כדורעף"
volleyball_games_template_name = "משחק כדורעף"

# Legend games templates args consts:
GAME_ID = "תאריך המשחק"
GAME_HOUR = "שעת המשחק"
SEASON = "עונה"
COMPETITION = "מפעל"
ROUND_IN_COMPETITION = "שלב במפעל"
OPPONENT_NAME = "שם יריבה"
HOME_OR_AWAY = "בית חוץ"
STADIUM = "אולם"
MACCABI_RESULT = "תוצאת משחק מכבי"
OPPONENT_RESULT = "תוצאת משחק יריבה"
MACCABI_COACH = "מאמן מכבי"
OPPONENT_COACH = "מאמן יריבה"
REFEREE = "שופט ראשי"
REFEREE_HELPERS = "עוזרי שופט"

CROWD = "כמות קהל"
HIGHLIGHTS_VIDEO = "תקציר וידאו"
CROWD_VIDEO = "וידאו אוהדים"
FULL_GAME_VIDEO = "משחק מלא"
BROADCAST = "גוף שידור"
COSTUME = "מדים"
MACCABI_PLAYERS = 'שחקנים מכבי'
OPPONENT_PLAYERS = 'שחקנים יריבה'
MACCABI_FIRST_SET = 'מערכה1 מכבי'
OPPONENT_FIRST_SET = 'מערכה1 יריבה'
MACCABI_SECOND_SET = 'מערכה2 מכבי'
OPPONENT_SECOND_SET = 'מערכה2 יריבה'
MACCABI_THIRD_SET = 'מערכה3 מכבי'
OPPONENT_THIRD_SET = 'מערכה3 יריבה'
MACCABI_FORTH_SET = 'מערכה4 מכבי'
OPPONENT_FORTH_SET = 'מערכה4 יריבה'
MACCABI_FIFTH_SET = 'מערכה5 מכבי'
OPPONENT_FIFTH_SET = 'מערכה5 יריבה'

SHOULD_SAVE = True
SHOULD_SHOW_DIFF = True
SHOULD_PURGE_RELATED_PAGES = True  # Purge related pages (opponent, season, competition) after game uploads

FILES_TO_IGNORE = {'desktop.ini'}


def build_volleyball_game_from_folder(potential_game_folder: Path) -> VolleyballGame:
    raw_season, raw_competition, raw_game_details = potential_game_folder.relative_to(
        volleyball_root()).parts

    season = raw_season.replace("עונת", "").strip().replace("-", "/")
    competition = raw_competition
    is_trophy = 'גביע' in raw_competition

    # In case it's a playoff game, we write it as: פלייאוף - מחזור 1, so we will have extra '-'
    if ('פלייאוף' in raw_game_details) or is_trophy or ('ליגת האלופות' in competition):
        playoff_name, fixture, opponent, raw_date, *raw_home_or_away = map(str.strip, raw_game_details.split('-'))
        fixture = f'{playoff_name} - {fixture}'
    else:
        fixture, opponent, raw_date, *raw_home_or_away = map(str.strip, raw_game_details.split('-'))

    game_date = datetime.strptime(raw_date, '%d.%m.%Y')

    if (not is_trophy) and (not raw_home_or_away):
        raise RuntimeError('We should have home or away for non trophy')

    is_home_game = True if not raw_home_or_away else raw_home_or_away[0] in ('בית', 'נייטרלי')

    return VolleyballGame(date=game_date,
                          fixture=fixture,
                          opponent=opponent,
                          home_game=is_home_game,
                          competition=competition,
                          season=season
                          )


def get_volleyball_games() -> List[VolleyballGame]:
    all_games = []

    root = volleyball_root()
    for potential_game_folder in root.glob("**"):
        if len(potential_game_folder.relative_to(root).parts) != 3:
            logging.info(f'skipping folder: {potential_game_folder}, this folder has less parts than needed')
            continue

        if not any(f'עונת {season}' in str(potential_game_folder) for season in ALLOWED_SEASONS):
            logging.info(
                f'Skipping folder: {potential_game_folder}, this folder is not in allowed seasons: {ALLOWED_SEASONS}')
            continue

        try:
            volleyball_game = build_volleyball_game_from_folder(potential_game_folder)
            all_games.append(volleyball_game)
        except Exception:
            logging.exception(f'Could not build volleyball game form this folder: {potential_game_folder}, due to:')

    return all_games


def generate_page_name_from_game(volleyball_game: VolleyballGame):
    return build_volleyball_game_page_name(
        game_date=volleyball_game.date,
        home_team=volleyball_game.home_team,
        away_team=volleyball_game.away_team,
        competition=volleyball_game.competition,
    )


def get_value_if_not_none_or_empty_string(value):
    return value if value is not None else ''


def _set_score(volleyball_game: VolleyballGame, set_number: int, maccabi: bool) -> str:
    if set_number > len(volleyball_game.set_scores):
        return ''
    return str(volleyball_game.set_scores[set_number - 1][0 if maccabi else 1])


def _players_list(entries: List[str]) -> str:
    """One player per line, each line after the first opening with a comma."""
    return "\n,".join(entries)


def fill_page_content(game_page, volleyball_game: VolleyballGame):
    game_page.text = build_page_text(volleyball_game)


def build_page_text(volleyball_game: VolleyballGame) -> str:
    volleyball_game_template = Template(volleyball_games_template_name)
    contains_game_hour = volleyball_game.date.strftime("%H:%M") != "00:00"
    game = volleyball_game

    template_parameters = {GAME_ID: str(volleyball_game.date.strftime("%d-%m-%Y")),
                           GAME_HOUR: volleyball_game.date.strftime("%H:%M") if contains_game_hour else '',
                           SEASON: volleyball_game.season,
                           COMPETITION: volleyball_game.competition,
                           ROUND_IN_COMPETITION: volleyball_game.fixture,
                           OPPONENT_NAME: volleyball_game.opponent,
                           HOME_OR_AWAY: volleyball_game.home_away,
                           STADIUM: volleyball_game.stadium if volleyball_game.stadium is not None else '',
                           MACCABI_RESULT: get_value_if_not_none_or_empty_string(volleyball_game.maccabi_result),
                           OPPONENT_RESULT: get_value_if_not_none_or_empty_string(volleyball_game.opponent_result),
                           MACCABI_COACH: game.maccabi_coach,
                           OPPONENT_COACH: game.opponent_coach,
                           REFEREE: game.referee,
                           REFEREE_HELPERS: game.referee_helpers,
                           CROWD: get_value_if_not_none_or_empty_string(game.crowd),
                           BROADCAST: '',

                           HIGHLIGHTS_VIDEO: '',
                           CROWD_VIDEO: '',
                           FULL_GAME_VIDEO: '',

                           MACCABI_FIRST_SET: _set_score(game, 1, maccabi=True),
                           OPPONENT_FIRST_SET: _set_score(game, 1, maccabi=False),
                           MACCABI_SECOND_SET: _set_score(game, 2, maccabi=True),
                           OPPONENT_SECOND_SET: _set_score(game, 2, maccabi=False),
                           MACCABI_THIRD_SET: _set_score(game, 3, maccabi=True),
                           OPPONENT_THIRD_SET: _set_score(game, 3, maccabi=False),
                           MACCABI_FORTH_SET: _set_score(game, 4, maccabi=True),
                           OPPONENT_FORTH_SET: _set_score(game, 4, maccabi=False),
                           MACCABI_FIFTH_SET: _set_score(game, 5, maccabi=True),
                           OPPONENT_FIFTH_SET: _set_score(game, 5, maccabi=False),

                           # We want to have these params at the end:
                           MACCABI_PLAYERS: _players_list(game.maccabi_players),
                           OPPONENT_PLAYERS: _players_list(game.opponent_players)
                           }

    for argument_name, argument_value in template_parameters.items():
        volleyball_game_template.add(argument_name, argument_value)

    return prettify_game_page_text(str(volleyball_game_template))


def collect_related_pages_from_game(game: VolleyballGame) -> set[str]:
    """Collect all pages that should be purged after this volleyball game is uploaded."""
    pages_to_purge = set()

    pages_to_purge.add(f"{volleyball_games_prefix}:{game.opponent}")

    if game.season:
        pages_to_purge.add(f"כדורעף:עונת {game.season}")

    if game.competition:
        pages_to_purge.add(f"כדורעף:{game.competition}")

    if game.stadium:
        pages_to_purge.add(game.stadium)

    return pages_to_purge


def create_or_update_game_page(volleyball_game: VolleyballGame, overwrite_existing_pages: bool = True,
                               dry_run: bool = False) -> bool:
    """Returns whether the page was (or, in a dry run, would be) written."""
    logging.info(f"create_or_update_game_page : {volleyball_game}")

    page_name = generate_page_name_from_game(volleyball_game)

    game_page = pw.Page(site, page_name)

    # handle_new_page & handle_existing_page changes the game_page.text attribute.
    if game_page.exists():
        if not overwrite_existing_pages:
            logging.info(f"Don't edit existing pages, skipping: {page_name}")
            return False

    logging.info("Page : {name} does not exists, creating\n".format(name=page_name))
    old_text = game_page.text if game_page.exists() else ''
    fill_page_content(game_page, volleyball_game)

    logging.info("")  # Empty line
    if dry_run or not SHOULD_SAVE:
        logging.info(f"Dry run, not saving {page_name}. The page would be:")
        print(f"\n===== {page_name} =====\n{game_page.text}\n===== end =====\n")
        if old_text:
            pw.showDiff(old_text, game_page.text)
        return True

    logging.info("Saving {name}".format(name=game_page.title()))
    game_page.save(summary="MaccabiBot - Uploading Volleyball Games")
    return True


def create_or_update_volleyball_game_pages(games_to_add: List[VolleyballGame], dry_run: bool = False):
    logging.info("")  # Empty line

    logging.info("Should save : {save}".format(save=SHOULD_SAVE and not dry_run))
    logging.info("Should show diff: {diff}\n".format(diff=SHOULD_SHOW_DIFF))

    # Collect pages to purge across all games
    all_pages_to_purge = set()

    for volleyball_game in games_to_add:
        if not create_or_update_game_page(volleyball_game, overwrite_existing_pages=False, dry_run=dry_run):
            continue
        pages_from_game = collect_related_pages_from_game(volleyball_game)
        all_pages_to_purge.update(pages_from_game)

    logging.info("Finished adding new games.")

    # The main page shows the latest 5 games list, and the players portal's
    # volleyball tab shows the points/appearances record leaderboards, so purge them too
    if all_pages_to_purge:
        all_pages_to_purge.add("עמוד ראשי")
        all_pages_to_purge.add("פורטל שחקנים")

    # Batch purge all collected pages at the end
    if SHOULD_SAVE and SHOULD_PURGE_RELATED_PAGES and not dry_run:
        purge_pages(site, all_pages_to_purge)

    logging.info("Finished handling existing games.")


if __name__ == '__main__':
    create_or_update_volleyball_game_pages(get_volleyball_games())
