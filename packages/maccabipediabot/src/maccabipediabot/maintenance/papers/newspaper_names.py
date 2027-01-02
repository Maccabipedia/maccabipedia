"""What a newspaper clip is on the wiki: its file name and file-page text, built from strict params.

Pure functions, no network. The conventions follow the main uploaders' files (9,605 files
checked 2026-10, see `.claude/skills/upload-newspaper/rules.md`):

* name: ``<paper> <DD-MM-YYYY> <סיווג> [<sport> ]<opponent> (<DD.MM.YYYY>)[ <description>].jpg``,
  the sport word only for basketball and volleyball (football: no sport, competition or venue)
  e.g. ``ידיעות אחרונות 30-10-1998 סיקור משחק כדורסל הכוכב האדום בלגרד (29.10.1998).jpg``
* a second piece from the same paper and day gets a short Hebrew description after the
  game-date brackets, never a number: ``... (29.10.1998) תגובות קטש וג'אקוביץ'.jpg``
* page: ``{{תיוג עיתונים}}`` / ``{{תיוג עיתוני כדורסל}}`` / ``{{תיוג עיתוני כדורעף}}`` with
  שם עיתון, תאריך פרסום (DD-MM-YYYY), סיווג and שיוך משחק (the exact game page title).
"""
from __future__ import annotations

import html
import re
from dataclasses import dataclass
from datetime import date

from maccabipediabot.maintenance.tickets.ticket_names import Sport

# How a paper's files in the newspaper archive on the Drive start. Each paper keeps the form its
# folder already has; the date-and-name form is the one most of the daily papers there use.
ISO = "{date:%Y-%m-%d}"
MONTH_FIRST = "{date:%m-%d-%Y}"
MONTH_FIRST_AND_NAME = "{date:%m-%d-%Y}_{paper}"


def wiki_case(title: str) -> str:
    """A file title as the wiki stores it: the File namespace capitalizes the first letter
    (``case: first-letter``), so ``l'Unità …`` is saved, linked and listed as ``L'Unità …``."""
    return title[:1].upper() + title[1:]


@dataclass(frozen=True)
class Paper:
    """One paper: its name on the wiki, and where its scans go in the newspaper archive.

    ``country`` marks a paper from abroad: the archive files it under that country, and on
    the wiki it counts as the opponent's press. ``pages_folder`` and ``issues_folder`` are for a
    paper whose archive keeps single pages apart from full issues. ``not_archived_because``
    is set when its scans are not filed by date, so ``save_newspaper`` refuses it.
    ``opponent_press=False`` marks a paper from abroad that is not the opponent's press (a
    Jewish weekly, an English daily printed in Paris or Amman): it is filed under its country
    but takes the game's regular cap, not ``FOREIGN_CAP``.
    ``prints_old_games`` marks a magazine that prints photos and reports of games long past, so
    ``MAX_DAYS_AFTER_GAME`` does not hold for it.
    """
    name: str
    country: str = ""
    archive_name: str = MONTH_FIRST_AND_NAME
    pages_folder: str = ""
    issues_folder: str = ""
    not_archived_because: str = ""
    opponent_press: bool = True
    prints_old_games: bool = False


# Every paper the tools know. A new paper is one line here, added on purpose, so a typo
# ("ידיעות אחרונת") cannot create a new spelling on the wiki or a new folder in the archive.
# upload_newspaper takes the name; save_newspaper also takes the archive folder from it.
PAPERS = (
    Paper("מעריב"),
    Paper("דבר"),
    Paper("ידיעות אחרונות", archive_name=ISO, pages_folder="עמודים בודדים", issues_folder="עיתונים מלאים"),
    Paper("חדשות הספורט", archive_name=MONTH_FIRST),
    Paper("על המשמר"),
    Paper("הארץ"),
    Paper("הבקר"),
    Paper("חרות"),
    Paper("למרחב"),
    Paper("פנדל", not_archived_because="its archive (ארכיונים/מגזין פנדל) is by issue number, not by date",
          prints_old_games=True),
    Paper("זמנים"),
    Paper("ספורט ישראל", archive_name=MONTH_FIRST),
    Paper("חדשות"),
    Paper("ישראל היום"),
    Paper("קול העם"),
    Paper("עולם הספורט"),
    Paper("הדור"),
    Paper("ספורט הבקר", archive_name=MONTH_FIRST),
    Paper("אספקלריה של הספורט", archive_name=MONTH_FIRST),
    Paper("הצופה"),
    Paper("חדשות הערב"),
    Paper("שערים"),
    Paper("המשקיף"),
    Paper("דאר היום"),
    Paper("הירדן"),
    Paper("The Palestine Bulletin"),
    Paper("The Palestine Post"),
    # Papers from the opponent's country, under their own name as printed on the masthead.
    Paper("Thuner Tagblatt", country="שווייץ", archive_name=ISO),
    Paper("Bieler Tagblatt", country="שווייץ", archive_name=ISO),
    Paper("Die Tat", country="שווייץ", archive_name=ISO),
    Paper("Berner Tagwacht", country="שווייץ", archive_name=ISO),
    Paper("Der Bund", country="שווייץ", archive_name=ISO),
    Paper("Neue Zürcher Zeitung", country="שווייץ", archive_name=ISO),
    Paper("Arbeiter-Zeitung", country="אוסטריה", archive_name=ISO),
    Paper("Alþýðublaðið", country="איסלנד", archive_name=ISO),
    Paper("DV", country="איסלנד", archive_name=ISO),
    Paper("Morgunblaðið", country="איסלנד", archive_name=ISO),
    Paper("Tíminn", country="איסלנד", archive_name=ISO),
    Paper("De Telegraaf", country="הולנד", archive_name=ISO),
    Paper("De Waarheid", country="הולנד", archive_name=ISO),
    Paper("Trouw", country="הולנד", archive_name=ISO),
    Paper("Deli Hírlap", country="רומניה", archive_name=ISO),
    Paper("l'Unità", country="איטליה", archive_name=ISO),
    Paper("The Glasgow Herald", country="סקוטלנד", archive_name=ISO),
    Paper("Milliyet", country="טורקיה", archive_name=ISO),
    # Full issues found by archive.org's text search (2026-12): each names Maccabi Tel Aviv.
    Paper("The Jerusalem Post"),
    Paper("שבוע ספורט"),
    Paper("Israel Nachrichten"),
    Paper("MARCA", country="ספרד", archive_name=ISO),
    Paper("El Diario Palentino", country="ספרד", archive_name=ISO),
    Paper("El Adelantado", country="ספרד", archive_name=ISO),
    Paper("Don Balón", country="ספרד", archive_name=ISO),
    Paper("Il Piccolo", country="איטליה", archive_name=ISO),
    Paper("La Stampa", country="איטליה", archive_name=ISO),
    Paper("Stampa Sera", country="איטליה", archive_name=ISO),
    Paper("Diario Crónica", country="ארגנטינה", archive_name=ISO),
    Paper("Página 12", country="ארגנטינה", archive_name=ISO),
    Paper("Clarín", country="ארגנטינה", archive_name=ISO),
    Paper("A Noite", country="ברזיל", archive_name=ISO),
    Paper("Diário Carioca", country="ברזיל", archive_name=ISO),
    Paper("Diário de Notícias", country="ברזיל", archive_name=ISO),
    Paper("La Nación (Chile)", country="צ'ילה", archive_name=ISO),
    Paper("Presencia", country="בוליביה", archive_name=ISO),
    Paper("The Canadian Jewish News", country="קנדה", archive_name=ISO, opponent_press=False),
    Paper("The Jewish Post", country="ארצות הברית", archive_name=ISO, opponent_press=False),
    Paper("The Jewish Chronicle", country="אנגליה", archive_name=ISO, opponent_press=False),
    Paper("The Times", country="אנגליה", archive_name=ISO),
    Paper("The Guardian", country="אנגליה", archive_name=ISO),
    Paper("The Independent", country="אנגליה", archive_name=ISO),
    Paper("The Daily Telegraph", country="אנגליה", archive_name=ISO),
    Paper("Match", country="אנגליה", archive_name=ISO),
    Paper("Shoot", country="אנגליה", archive_name=ISO),
    Paper("International Herald Tribune", country="צרפת", archive_name=ISO, opponent_press=False),
    Paper("Le Monde diplomatique", country="צרפת", archive_name=ISO, opponent_press=False),
    Paper("France Football", country="צרפת", archive_name=ISO),
    Paper("Die Welt", country="גרמניה", archive_name=ISO),
    Paper("Amigoe", country="קוראסאו", archive_name=ISO),
    Paper("Jordan Times", country="ירדן", archive_name=ISO, opponent_press=False),
    Paper("Sawt Al-Shaab", country="ירדן", archive_name=ISO, opponent_press=False),
    Paper("Arab News", country="ערב הסעודית", archive_name=ISO, opponent_press=False),
    Paper("Al-Qabas", country="כווית", archive_name=ISO, opponent_press=False),
    Paper("Arab Times", country="כווית", archive_name=ISO, opponent_press=False),
    Paper("Flacăra", country="רומניה", archive_name=ISO),
)
KNOWN_PAPERS = tuple(p.name for p in PAPERS)
# The opponent's press has a cap of its own, outside the tier's both ways: the maintainer wants
# the opponent's view on every international game (2026-12-22), and it never pushes out an
# Israeli clip.
FOREIGN_PAPERS = tuple(p.name for p in PAPERS if p.country and p.opponent_press)
OLD_GAMES_PAPERS = tuple(p.name for p in PAPERS if p.prints_old_games)
FOREIGN_CAP = 6

# The values the tagging templates accept.
CLASSIFICATIONS = (
    "סיקור משחק", "לקראת משחק", "רגע ממשחק", "טבלת ליגה", "טבלת גביע",
    "סיקור מחזור", "הגרלת גביע", "אחר",
)

TEMPLATES = {
    Sport.FOOTBALL: "תיוג עיתונים",
    Sport.BASKETBALL: "תיוג עיתוני כדורסל",
    Sport.VOLLEYBALL: "תיוג עיתוני כדורעף",
}
GAME_PAGE_PREFIXES = {Sport.FOOTBALL: "משחק:", Sport.BASKETBALL: "כדורסל:", Sport.VOLLEYBALL: "כדורעף:"}

# Per-game cap on newspaper files by how big the game is (the maintainer decides the tier),
# counting every file already linked to the game.
# old-international: an international game before 2000. The press of that time is rare, so any
# clip that adds data goes up, until the game is crowded (the maintainer, 2026-12-22).
GAME_CAPS = {"regular": 3, "iconic": 6, "legendary": 9, "old-international": 10}

# How far the publication can be from the game, in days.
MAX_DAYS_BEFORE_GAME = 7
MAX_DAYS_AFTER_GAME = 14

# A league table is named the same way in every sport, from the competition, the stage and the
# season on its game page: the game templates build this name and show the file by it, apart from
# the press gallery, so a table is outside the cap (the maintainer, 2026-12-27). It runs 1-7 days
# after the game (109 of 116 basketball tables: 1-3 days); later, it may show the next round,
# unless it is the season's final table (``final_table_because``).
TABLE_DAYS_AFTER_GAME = (1, 7)
TABLE_NAME_STARTS = ("טבלת ", "טבלה לאחר ")  # the second: older volleyball files
FOOTBALL_TABLE_FIELD = "טבלת ליגה"
_ROUND = re.compile(r"(?:.+ )?מחזור \d+")

MAX_FILE_NAME_BYTES = 240  # MediaWiki's title limit is 255 bytes, minus "File:" and slack

_FORBIDDEN_IN_NAME = re.compile(r'["/\\:#<>\[\]|{}*?~\t\n\r\u00a0\u200e\u200f\u202a-\u202e]')
_HEBREW = re.compile(r"[א-ת]")


class NewspaperClipError(ValueError):
    """A param breaks the conventions; the message says which and how to fix it."""


@dataclass(frozen=True)
class TableRound:
    """Which table this is, as the game page itself says it."""
    competition: str  # מפעל
    stage: str        # שלב במפעל: "מחזור N", "בית הגמר - מחזור N"
    season: str       # עונה: "YYYY/YY", or "YYYY" for a season inside one year

    def __post_init__(self) -> None:
        _check_text("מפעל", self.competition)
        _check_text("שלב במפעל", self.stage or "(ריק)")
        if not _ROUND.fullmatch(self.stage):
            raise NewspaperClipError(f"the game page's שלב במפעל is {self.stage!r}; a league table needs 'מחזור N'")
        if not re.fullmatch(r"\d{4}(/\d\d)?", self.season):
            raise NewspaperClipError(f"the game page's עונה is {self.season!r}; a league table needs 'YYYY/YY' or 'YYYY'")

    def file_name(self, sport: Sport) -> str:
        season = self.season.replace("/", "-")
        return f"טבלת {self.competition} לאחר {self.stage} עונת {season} ({sport.value}).jpg"


@dataclass(frozen=True)
class NewspaperClip:
    paper: str
    publish_date: date
    classification: str
    sport: Sport
    opponent: str
    game_date: date
    game_page: str
    description: str = ""
    table_round: TableRound | None = None  # a league table only
    final_table_because: str = ""  # a season's final table: it may be printed long after the game

    def __post_init__(self) -> None:
        validate(self)

    @property
    def is_table(self) -> bool:
        return self.classification == "טבלת ליגה"

    @property
    def file_name(self) -> str:
        if self.table_round:
            return self.table_round.file_name(self.sport)
        # Football names carry no sport word (nor competition or venue mark); basketball and
        # volleyball say which sport, as their existing files do.
        sport = "" if self.sport is Sport.FOOTBALL else f"{self.sport.value} "
        name = (f"{self.paper} {self.publish_date:%d-%m-%Y} {self.classification} {sport}"
                f"{self.opponent} ({self.game_date:%d.%m.%Y})")
        if self.description:
            name += f" {self.description}"
        return wiki_case(f"{name}.jpg")

    @property
    def page_text(self) -> str:
        return (f"{{{{{TEMPLATES[self.sport]}\n"
                f"|שם עיתון={self.paper}\n"
                f"|תאריך פרסום={self.publish_date:%d-%m-%Y}\n"
                f"|סיווג={self.classification}\n"
                f"|שיוך משחק={self.game_page}\n"
                f"}}}}")


NO_GAME_CLASSIFICATION = "אחר"  # every other value names a game: a report, a preview, a table


@dataclass(frozen=True)
class NoGameClip:
    """A clip with no game page to link: a youth team's title, a club piece.

    Name: ``<paper> <DD-MM-YYYY> אחר [<sport> ]<description>.jpg``. The page uses the
    tagging template with ``ללא משחק=כן`` and no שיוך משחק: the template still adds its
    browse categories (date, year, paper, סיווג) but not its "no game link" tracking
    categories, which are lists of clips to fix. A line links the page it is about.
    """
    paper: str
    publish_date: date
    sport: Sport
    description: str
    about_page: str
    classification: str = NO_GAME_CLASSIFICATION

    def __post_init__(self) -> None:
        _check_paper(self.paper)
        if self.sport not in NO_GAME_SPORTS:
            raise NewspaperClipError(f"the {self.sport.value} tagging template has no {NO_GAME_PARAM!r} "
                                     f"parameter yet; add it there first (as in תבנית:תיוג עיתונים)")
        if self.classification != NO_GAME_CLASSIFICATION:
            raise NewspaperClipError(f"a clip with no game is סיווג {NO_GAME_CLASSIFICATION!r}; "
                                     f"{self.classification!r} describes a game")
        _check_description(self.description, required=True)
        if not self.about_page.strip() or any(c in self.about_page for c in "[]{}|"):
            raise NewspaperClipError(f"--about {self.about_page!r}: give the plain title of the page "
                                     f"the piece is about")
        _check_name_length(self.file_name)

    @property
    def file_name(self) -> str:
        sport = "" if self.sport is Sport.FOOTBALL else f"{self.sport.value} "
        return wiki_case(f"{self.paper} {self.publish_date:%d-%m-%Y} {self.classification} {sport}{self.description}.jpg")

    @property
    def page_text(self) -> str:
        return (f"{{{{{TEMPLATES[self.sport]}\n"
                f"|שם עיתון={self.paper}\n"
                f"|תאריך פרסום={self.publish_date:%d-%m-%Y}\n"
                f"|סיווג={self.classification}\n"
                f"|{NO_GAME_PARAM}=כן\n"
                f"}}}}\n"
                f"נושא: [[{self.about_page}]]")


# The tagging template's opt-in for a clip with no game: its browse categories stay, its two
# "no game link" tracking categories are skipped. Only the football template has it so far.
NO_GAME_PARAM = "ללא משחק"
NO_GAME_SPORTS = (Sport.FOOTBALL,)


def _check_paper(paper: str) -> None:
    if paper not in KNOWN_PAPERS:
        raise NewspaperClipError(f"unknown paper {paper!r}; known: {', '.join(KNOWN_PAPERS)} "
                                 f"(a genuinely new paper is a line in PAPERS, added on purpose)")


def _check_description(description: str, required: bool = False) -> None:
    if not description and not required:
        return
    if not description:
        raise NewspaperClipError("a clip with no game is named by its --description: say in Hebrew what it is")
    _check_text("description", description)
    if re.fullmatch(r"\(?\d+\)?|עיתון\s*\d+|עמוד\s*\d+", description.strip()):
        raise NewspaperClipError(f"description {description!r} is a number; say what the "
                                 f"piece is in Hebrew (e.g. 'תגובות המאמן')")
    if not _HEBREW.search(description):
        raise NewspaperClipError("description must be Hebrew words saying what the piece is")
    if "טבלת" in description:
        raise NewspaperClipError("the press galleries leave out every file with the word טבלת in its name "
                                 "(it marks a table picture); say it another way")


def _check_name_length(file_name: str) -> None:
    if len(file_name.encode("utf-8")) > MAX_FILE_NAME_BYTES:
        raise NewspaperClipError(f"file name is {len(file_name.encode('utf-8'))} bytes; the wiki "
                                 f"takes {MAX_FILE_NAME_BYTES}. Shorten the description")


def validate(clip: NewspaperClip) -> None:
    _check_paper(clip.paper)
    if clip.classification not in CLASSIFICATIONS:
        raise NewspaperClipError(f"סיווג {clip.classification!r} is not a template value; "
                                 f"use one of: {', '.join(CLASSIFICATIONS)}")
    if clip.classification == "טבלת גביע":
        raise NewspaperClipError("טבלת גביע: this tool uploads game clips and league tables only")
    if (clip.table_round is not None) != clip.is_table:
        raise NewspaperClipError("a league table, and only it, is named by the game page's table round")
    if clip.is_table and clip.description:
        raise NewspaperClipError("a game has one league table, whose name the tool builds; drop --description")
    _check_text("opponent", clip.opponent)
    _check_description(clip.description)
    _check_dates(clip)
    _check_game_page(clip)
    _check_name_length(clip.file_name)


def _check_text(field: str, value: str) -> None:
    if not value or value != value.strip() or "  " in value:
        raise NewspaperClipError(f"{field} {value!r}: empty, or has stray spaces")
    if _FORBIDDEN_IN_NAME.search(value):
        raise NewspaperClipError(f"{field} {value!r} has a character a file name can't hold "
                                 f"(no quote marks, slashes, tildes, tabs or invisible direction marks: צסקא מוסקבה)")


def _check_dates(clip: NewspaperClip) -> None:
    days = (clip.publish_date - clip.game_date).days
    if clip.classification == "לקראת משחק" and not -MAX_DAYS_BEFORE_GAME <= days <= 0:
        raise NewspaperClipError(f"a preview must be published on the game day or up to "
                                 f"{MAX_DAYS_BEFORE_GAME} days before it, not {days:+d} days")
    if clip.classification in ("סיקור משחק", "רגע ממשחק"):
        if days < 0:
            raise NewspaperClipError(f"a report can't be published before the game, not {days:+d} days")
        if days > MAX_DAYS_AFTER_GAME and clip.paper not in OLD_GAMES_PAPERS:
            raise NewspaperClipError(f"a report must be published on the game day or up to "
                                     f"{MAX_DAYS_AFTER_GAME} days after it, not {days:+d} days")
    first, last = TABLE_DAYS_AFTER_GAME
    if clip.final_table_because and not clip.is_table:
        raise NewspaperClipError("only a league table can be a season's final table")
    if clip.is_table and not (first <= days and (days <= last or clip.final_table_because)):
        raise NewspaperClipError(f"a league table runs {first}-{last} days after the game, not {days:+d} "
                                 f"days; outside that it shows another round (later is right only for the "
                                 f"season's final table: --final-table-because)")


def _check_game_page(clip: NewspaperClip) -> None:
    prefix = GAME_PAGE_PREFIXES[clip.sport]
    if not clip.game_page.startswith(prefix):
        raise NewspaperClipError(f"{clip.sport.value} game page must start with {prefix!r}: {clip.game_page!r}")
    if "&quot;" in clip.game_page or "&#" in clip.game_page:
        raise NewspaperClipError(f"game page {clip.game_page!r} is HTML-escaped; pass the real title "
                                 f"(game_page_title() unescapes Cargo's)")
    rest = clip.game_page[len(prefix):]
    match = re.match(r"\s*(\d\d)-(\d\d)-(\d{4}) ", rest)
    try:
        on_date = match and date(int(match[3]), int(match[2]), int(match[1]))
    except ValueError:
        on_date = None
    if on_date != clip.game_date:
        raise NewspaperClipError(f"game page {clip.game_page!r} is not on {clip.game_date:%d-%m-%Y}")
    if clip.opponent not in game_opponents(clip.game_page):
        raise NewspaperClipError(f"opponent {clip.opponent!r} must be spelled as in the game page title, "
                                 f"without quote marks, a slash written as -: {' / '.join(game_opponents(clip.game_page)) or clip.game_page!r}")


# "<date> <home> נגד <away>[ - <competition>]"; volleyball titles also write "<away>- CEV CUP"
# or leave the competition out.
_TEAMS = re.compile(r"\s*\d\d-\d\d-\d{4} (.+?) נגד (.+?)(?:\s*-\s+.*)?$")


def game_opponents(game_page: str) -> set[str]:
    """The non-Maccabi side(s) of a game title, written the way a file name holds them (no quotes)."""
    _, _, rest = game_page.partition(":")
    teams = _TEAMS.match(rest)
    if not teams:
        return set()
    # A file name holds no quote mark and no slash: בית"ר -> ביתר, "הפועל מטה אשר/עכו" -> "...אשר-עכו".
    sides = {t.strip().replace('"', "").replace("/", "-") for t in teams.groups()}
    return {t for t in sides if t.replace("-", " ") != "מכבי תל אביב"}


def game_page_title(cargo_page_name: str) -> str:
    """Cargo returns titles HTML-escaped (בית&quot;ר); the wiki title has the real quote."""
    return html.unescape(cargo_page_name)


def game_cap(tier: str, foreign: bool = False) -> int:
    return FOREIGN_CAP if foreign else GAME_CAPS[tier]


def is_foreign(clip: NewspaperClip) -> bool:
    return clip.paper in FOREIGN_PAPERS


def counted_for_cap(clip: NewspaperClip, linked_files: list[str]) -> list[str]:
    """The game's files the clip's cap counts. Tables show apart, outside every
    cap. The opponent's press has a cap of its own (FOREIGN_CAP), outside the tier's."""
    if clip.is_table:
        return []
    foreign = tuple(wiki_case(f"{p} ") for p in FOREIGN_PAPERS)
    names = [(f, f.split(":", 1)[-1]) for f in linked_files]
    if is_foreign(clip):
        return [f for f, n in names if n.startswith(foreign)]
    return [f for f, n in names if not n.startswith(TABLE_NAME_STARTS + foreign)]


def check_cap(existing_files: list[str], new_files: int, tier: str, foreign: bool = False) -> None:
    cap = game_cap(tier, foreign)
    if len(existing_files) + new_files <= cap:
        return
    if foreign:
        raise NewspaperClipError(
            f"the opponent's press takes up to {cap} files per game; it has {len(existing_files)} "
            f"({', '.join(existing_files)}) and this adds {new_files}. Pick the most informative ones")
    raise NewspaperClipError(
        f"a {tier} game takes up to {cap} newspaper files; it has {len(existing_files)} "
        f"({', '.join(existing_files) or 'none'}) and this adds {new_files}. Pick the most "
        f"informative ones, or ask the maintainer whether the game is a higher --tier "
        f"({', '.join(f'{t} {c}' for t, c in GAME_CAPS.items())})")
