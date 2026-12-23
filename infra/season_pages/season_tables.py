"""Season pages find their tables by fields on the table's own page.

    uv run python infra/season_pages/season_tables.py --wiki prod plan --out plan.json
    uv run python infra/season_pages/season_tables.py --wiki prod helpers [--apply]
    uv run python infra/season_pages/season_tables.py --wiki prod candidates --out DIR
    uv run python infra/season_pages/season_tables.py --wiki prod compare-renderers --candidates DIR
    uv run python infra/season_pages/season_tables.py --wiki prod compare --sport כדורגל --candidates DIR
    uv run python infra/season_pages/season_tables.py --wiki prod fill --plan plan.json [--only TEXT] [--apply]
    uv run python infra/season_pages/season_tables.py --wiki prod categories --plan plan.json [--apply]
    uv run python infra/season_pages/season_tables.py --wiki prod strip [--only TEXT] [--apply]
    uv run python infra/season_pages/season_tables.py --wiki prod undo --log LOG [--apply]

A table page names its season, its competition and its title (`עונה`, `מפעל`, `כותרת`, and
`מספר שלב` when two tables of one competition come out in the wrong order). The renderer puts
the page in a category of that season, sorted by `תבנית:סדר מפעלים`, and the season page shows
every table in the category. The wiki texts are in wiki_pages/.

plan              - reads every table page and says which fields it gets. Refuses when a table's
                    competition is unknown, or when the new order would differ from today's.
helpers           - creates or updates the three helper templates.
candidates        - writes the renderers and season templates, built from the live texts, for
                    switch_template_prod.py.
compare-renderers - every table must render byte for byte the same with the new renderers.
compare           - every season page, old season template against the new one: the same tables
                    in the same order, and nothing else on the page may change except the
                    contents list. Run it after `fill`, before the switch.
fill              - adds the fields to the table pages.
categories        - creates the category page of every season, and the tracking categories.
strip             - removes the old `טבלה משתנה` parameters from the basketball season pages.
                    Refuses until the basketball season template is switched.
undo              - puts back every page a log says was edited, unless someone edited it since.

The five that write do nothing without --apply, log every page before saving it, and stop at the
first refusal. Each command has its own log, .claude/tmp/season_tables_<command>.jsonl, so undo takes
back one job. The rollout order is in .claude/season_page_tables.md.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path

HERE = Path(__file__).parent
WIKI_PAGES = HERE / 'wiki_pages'
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / 'lua_modules'))

T = 'תבנית:'
HELPERS = {T + 'סדר מפעלים': 'competition_order.wiki',
           T + 'שיוך טבלה לעונה': 'table_assignment.wiki',
           T + 'טבלאות עונה': 'season_tables.wiki'}
UNRANKED = 99
ANCHOR = 'טבלאות דירוג'
UNASSIGNED_CATEGORY = 'קטגוריה:טבלאות ללא שיוך לעונה'
UNRANKED_CATEGORY = 'קטגוריה:טבלאות עם מפעל ללא סדר'


@dataclass(frozen=True)
class Sport:
    name: str
    renderer: str          # the template that draws a table
    page_prefix: str       # a season page's title without the season
    league_prefix: str     # a league table's title without the season
    league_title: str      # what the season page writes above it today
    games: str             # the Cargo table of the games, which names the league of each season

    @property
    def season_template(self) -> str:
        return f'{T}עונת {self.name}'


SPORTS = {sport.name: sport for sport in (
    Sport('כדורגל', 'טבלת ליגת כדורגל', 'עונת ', 'טבלת ליגת כדורגל ', 'טבלת הליגה', 'Football_Games'),
    Sport('כדורסל', 'טבלת כדורסל', 'כדורסל:עונת ', 'טבלת ליגת כדורסל ', 'טבלת הליגה', 'Basketball_Games'),
    Sport('כדורעף', 'טבלת ליגת כדורעף', 'כדורעף:עונת ', 'טבלת ליגת כדורעף ', 'טבלת ליגה', 'Volleyball_Games'))}

EUROPEAN_FOOTBALL = 'טבלת בית בינלאומי כדורגל '
EUROLEAGUE = (('טבלת יורוליג ', 'טבלת יורוליג'), ('טבלת יורוליג בתים ', 'טבלת יורוליג (בתים)'),
              ('טבלת יורוליג טופ16 ', 'טבלת יורוליג (טופ 16)'))
# Tables no season page shows today, so nothing can be read from the wiki about them.
NOT_SHOWN_TODAY = {'טבלת ליגת החירום 1947/48': ('כדורגל', '1947/48', 'ליגת החירום', 'טבלת ליגת החירום')}


@dataclass
class Assignment:
    page: str
    sport: str
    season: str
    competition: str
    title: str
    stage: int | None = None


# --- the plan: which fields each table page gets ------------------------------------------------

def ranks(source: str | None = None) -> dict[tuple[str, str], int]:
    """(sport, competition) -> rank, read from the wiki text itself so there is one list."""
    text = source or (WIKI_PAGES / 'competition_order.wiki').read_text(encoding='utf-8')
    body = text[text.index('{{#switch:'):text.index('|#default')]
    found, waiting = {}, []
    for line in body.split('\n')[1:]:
        if not line.startswith('|'):
            continue
        key, _, rank = line[1:].partition('=')
        sport, _, competition = key.partition(':')
        waiting.append((sport, competition))
        if rank:
            found.update({name: int(rank) for name in waiting})
            waiting = []
    return found


def sort_key(assignment: Assignment, order: dict[tuple[str, str], int]) -> str:
    """The category sort key תבנית:שיוך טבלה לעונה writes."""
    rank = order.get((assignment.sport, assignment.competition), UNRANKED)
    return f'{rank} {assignment.stage or 0} {assignment.page}'


def parameter(text: str, name: str) -> str:
    match = re.search(rf'\|[ \t]*{re.escape(name)}[ \t]*=[ \t]*([^\n]*)', text)
    return match[1].strip() if match else ''


def league_of(season: str, leagues: dict[str, set[str]], season_page: str, sport: str,
              order: dict[tuple[str, str], int]) -> str:
    """The league Maccabi's games of that season name; the season page's titles settle a tie."""
    names = {name for name in leagues.get(season, set()) if order.get((sport, name)) == 10}
    if len(names) == 1:
        return names.pop()
    listed = parameter(season_page, 'הישגים').split('^')[0].strip()
    if listed in names:
        return listed
    raise ValueError(f'{sport} {season}: which league? the games say {sorted(names) or "nothing"}')


def assignments_today(sport: Sport, season: str, season_page: str, tables: dict[str, str],
                      leagues: dict[str, set[str]], order: dict[tuple[str, str], int]) -> list[Assignment]:
    """The tables this season page shows today, in today's order, with the fields they need."""
    found = []

    def add(page: str, competition: str, title: str) -> None:
        # A page with no renderer call is a note ("no league this year"), not a table.
        if renderer_calls(tables[page], sport.renderer):
            found.append(Assignment(page, sport.name, season, competition, title))

    league = sport.league_prefix + season
    if league in tables and renderer_calls(tables[league], sport.renderer):
        add(league, league_of(season, leagues, season_page, sport.name, order), sport.league_title)
    for page, (table_sport, table_season, competition, title) in NOT_SHOWN_TODAY.items():
        if (table_sport, table_season) == (sport.name, season) and page in tables:
            add(page, competition, title)
    if sport.name == 'כדורגל' and (page := EUROPEAN_FOOTBALL + season) in tables:
        title = parameter(tables[page], 'כותרת')
        add(page, title.split(' - ')[0], title)
    if sport.name == 'כדורסל':
        for prefix, title in EUROLEAGUE:
            if prefix + season in tables:
                add(prefix + season, 'יורוליג', title)
        for slot in (1, 2, 3):
            page = parameter(season_page, f'טבלה משתנה{slot}')
            title = parameter(season_page, f'כותרת טבלה משתנה{slot}')
            if page and title:
                if page not in tables:
                    raise ValueError(f'{season_page[:40]!r}: {page} does not exist')
                add(page, title.split(' (')[0], title)
    return found


def with_stages(today: list[Assignment]) -> list[Assignment]:
    """Number the tables of one competition, only where their page names sort the wrong way round."""
    for competition in {assignment.competition for assignment in today}:
        same = [assignment for assignment in today if assignment.competition == competition]
        if [a.page for a in same] != sorted(a.page for a in same):
            for number, assignment in enumerate(same, 1):
                assignment.stage = number
    return today


def order_problems(today: list[Assignment], order: dict[tuple[str, str], int]) -> list[str]:
    found = [f'{a.page}: {a.sport}:{a.competition} is not in competition_order.wiki'
             for a in today if (a.sport, a.competition) not in order]
    new = sorted(today, key=lambda assignment: sort_key(assignment, order))
    if not found and new != today:
        found.append(f'{today[0].sport} {today[0].season}: the order would change from '
                     f'{[a.page for a in today]} to {[a.page for a in new]}')
    return found


# --- the texts ----------------------------------------------------------------------------------

def renderer_calls(text: str, renderer: str) -> list[re.Match]:
    return list(re.finditer(r'\{\{\s*' + re.escape(renderer) + r'\s*(?=\|)', text))


def with_fields(text: str, assignment: Assignment, renderer: str) -> str:
    """The table page with its fields as the renderer's first parameters. Unchanged when it has them."""
    calls = renderer_calls(text, renderer)
    if len(calls) != 1:
        raise ValueError(f'{assignment.page}: {len(calls)} calls of {renderer}, expected one')
    fields = {'עונה': assignment.season, 'מפעל': assignment.competition, 'כותרת': assignment.title}
    if assignment.stage:
        fields['מספר שלב'] = str(assignment.stage)
    start, rest = text[:calls[0].start()], text[calls[0].end():]
    # The European football pages answer |כותרת= from a #switch before the call, so look after it.
    present = {name: parameter(rest, name) for name in fields if parameter(rest, name)}
    if present == fields:
        return text
    if present:
        raise ValueError(f'{assignment.page}: already carries other fields: {present}')
    lines = ''.join(f'|{name}={value}\n' for name, value in fields.items())
    return f'{start}{{{{{renderer}\n{lines}{rest}'


def _once(text: str, old: str, new: str, page: str) -> str:
    if text.count(old) != 1:
        raise ValueError(f'{page} changed: expected exactly one {old[:70]!r}, found {text.count(old)}')
    return text.replace(old, new)


def _cut(text: str, start: str, end: str, new: str, page: str) -> str:
    """Replace from `start` up to (not including) `end`."""
    if text.count(start) != 1 or end not in text[text.index(start):]:
        raise ValueError(f'{page} changed: cannot find the part from {start[:70]!r} to {end[:70]!r}')
    begin = text.index(start)
    return text[:begin] + new + text[text.index(end, begin):]


def is_switched(live: str) -> bool:
    """Whether a renderer or a season template already works by the fields."""
    return 'שיוך טבלה לעונה |' in live or '{{טבלאות עונה |' in live


def renderer_candidate(live: str, sport: Sport) -> str:
    if is_switched(live):
        raise ValueError(f'{sport.renderer} already assigns its tables')
    call = (f'<includeonly><!--\n\n-->{{{{שיוך טבלה לעונה |ענף={sport.name} |עונה={{{{{{עונה|}}}}}}'
            ' |מפעל={{{מפעל|}}} |כותרת={{{כותרת|}}} |מספר שלב={{{מספר שלב|}}} }}<!--\n-->')
    text = _once(live, '<includeonly><!--\n\n-->', call, sport.renderer)
    if "'''פרמטרים''':\n" in text:
        text = _once(text, "'''פרמטרים''':\n", "'''פרמטרים''':\n* (חובה) ''עונה'', ''מפעל'', וגם ''כותרת'' ו''מספר שלב'': "
                     "ראו [[תבנית: שיוך טבלה לעונה]]\n", sport.renderer)
    return text


CONTENTS_ENTRY = '{{#תנאי: {{#var: טבלאות העונה}} |' + ANCHOR + '}}'
LOAD = '-->{{{{טבלאות עונה |ענף={sport} |עונה={{{{#var: עונה להצגה}}}} }}}}<!--\n'
SECTION = ('-->{{#תנאי: {{#var: טבלאות העונה}} |<div class="ranking-tables" id="' + ANCHOR
           + '">{{#var: טבלאות העונה}}</div>}}<!--\n\n')
RECORDS = '--><div class="players-records-container"'


def season_template_candidate(live: str, sport: Sport) -> str:
    """The live season template, showing whatever tables the season's category holds."""
    page = sport.season_template
    if is_switched(live):
        raise ValueError(f'{page} already shows its tables by category')
    load = LOAD.format(sport=sport.name)
    league_exists = f'-->{{{{#קיים: תבנית: {sport.league_prefix}{{{{#var: עונה להצגה}}}} |{{{{#vardefine: האם'
    if sport.name == 'כדורגל':
        text = _cut(live, league_exists, '-->{{#vardefine: תמונה קבוצתית', load, page)
        text = _once(text, '{{#תנאי: {{#var: האם קיימת טבלת ליגה}} |טבלת הליגה}}, {{#var: טבלת בית בינלאומי}}',
                     CONTENTS_ENTRY, page)
        text = _cut(text, '-->{{#תנאי: {{#var: האם קיימת טבלת ליגה}}{{#var', RECORDS, SECTION, page)
    elif sport.name == 'כדורסל':
        text = _cut(live, league_exists, '-->{{#arraydefine: קפטנים', load + '\n', page)
        text = _cut(text, '{{#תנאי: {{#var: האם קיימת טבלת ליגה}} |טבלת הליגה}}', ', שיאנים, משחקים',
                    CONTENTS_ENTRY, page)
        text = _cut(text, '-->{{#תנאי: {{#var: האם קיימת טבלת ליגה}}{{#var', RECORDS, SECTION, page)
        # The two tracking categories of the parameters that go away.
        text = re.sub(r'-->\{\{#תנאי: \{\{\{(?:כותרת )?טבלה משתנה\d\|\}\}\}[^\n]*\n', '', text)
    else:
        text = _once(live, league_exists + ' קיימת טבלת ליגה |כן}} }}<!--\n', load, page)
        text = _once(text, '{{#תנאי: {{#var: האם קיימת טבלת ליגה}} |{{#arraydefine: תוכן עניינים '
                           '|{{#arrayprint: תוכן עניינים}}, טבלת ליגה}} }}',
                     '{{#תנאי: {{#var: טבלאות העונה}} |{{#arraydefine: תוכן עניינים '
                     '|{{#arrayprint: תוכן עניינים}}, ' + ANCHOR + '}} }}', page)
        text = _once(text, '{{#תנאי: {{#var: האם קיימת טבלת ליגה}} ||minimized}}',
                     '{{#תנאי: {{#var: טבלאות העונה}} ||minimized}}', page)
        text = _cut(text, '-->{{#תנאי: {{#var: האם קיימת טבלת ליגה }}', '\n\n<div class="records-appearances',
                    '-->{{#תנאי: {{#var: טבלאות העונה}}\n|<div class="league-table-container" id="' + ANCHOR
                    + '">\n{{#var: טבלאות העונה}}\n</div>}}', page)
    for leftover in ('האם קיימת טבל', 'טבלה משתנה', 'טבלת בית בינלאומי'):
        if leftover in text:
            raise ValueError(f'{page}: {leftover!r} is still in the candidate')
    return text


BASKETBALL_DOC = T + 'עונת כדורסל/תיעוד'


def basketball_doc_candidate(live: str) -> str:
    """The basketball season template's documentation, without the parameters that went away."""
    return _cut(live, "* ''טבלה משתנה1''", "* ''קפטנים''",
                "* טבלאות: לא נכתבות כאן. כל דף טבלה אומר לאיזו עונה הוא שייך, ראו [[תבנית: שיוך טבלה לעונה]]\n",
                BASKETBALL_DOC)


def without_variable_tables(text: str) -> str:
    """A basketball season page without `טבלה משתנה1..3` and their titles."""
    return re.sub(r'\|[ \t]*(?:כותרת )?טבלה משתנה\d[ \t]*=[^\n|{}]*(?:\n|(?=\}\}))', '', text)


def tables_not_taken_over(title: str, text: str, tables: dict[str, str]) -> list[str]:
    """Tables a season page names in `טבלה משתנה` whose own page does not say it belongs to this season."""
    season = title.rsplit('עונת ', 1)[1]
    named = [name.strip() for name in re.findall(r'\|[ \t]*טבלה משתנה\d[ \t]*=([^\n|{}]*)', text)]
    return [f'{title}: {name}' for name in named
            if name and not re.search(rf'\|[ \t]*עונה[ \t]*=[ \t]*{re.escape(season)}[ \t]*\n', tables.get(T + name, ''))]


def is_auto_category(text: str, title: str) -> bool:
    """Exactly the page AutoCreateCategoryPages writes by itself, so never one a person wrote."""
    name = title.split(':', 1)[1]
    return text.strip() == (f'זהו דף קטגוריה.\nכאן מופיעים כל הדפים בקטגוריה "{name}", כמו גם כל קטגוריות המשנה '
                            f'של הקטגוריה "{name}", אם קיימות.')


def category_pages(plan: list[Assignment]) -> dict[str, str]:
    pages = {}
    for assignment in plan:
        season_page = SPORTS[assignment.sport].page_prefix + assignment.season
        pages[f'קטגוריה:טבלאות עונת {assignment.season} ({assignment.sport})'] = (
            f'הטבלאות שמוצגות בעמוד [[{season_page}]], לפי הסדר.\n\n'
            f'[[קטגוריה: טבלאות עונות {assignment.sport}|{assignment.season}]]')
    for sport in sorted({assignment.sport for assignment in plan}):
        pages[f'קטגוריה:טבלאות עונות {sport}'] = 'קטגוריה לכל עונה, ובה הטבלאות שמוצגות בעמוד העונה.'
    pages[UNASSIGNED_CATEGORY] = ('__HIDDENCAT__\nדפי טבלאות בלי שדה \'\'עונה\'\', או עם עונה שאין לה עמוד או '
                                  'שונה מהעונה שבשם הדף. לרוב הם לא מוצגים בעמוד העונה הנכון.\n'
                                  '[[קטגוריה: עמודי מעקב לתבניות]]')
    pages[UNRANKED_CATEGORY] = ('__HIDDENCAT__\nהמפעל שבדף לא נמצא ב[[תבנית: סדר מפעלים]], ולכן הטבלה מוצגת אחרונה.\n'
                                '[[קטגוריה: עמודי מעקב לתבניות]]')
    return pages


# --- comparing two renders of one season page ---------------------------------------------------

def _element(html: str, marker: str) -> tuple[int, int]:
    """Start and end of the <div> whose opening tag holds `marker`; (0, 0) when there is none."""
    at = html.find(marker)
    if at < 0:
        return 0, 0
    start = html.rindex('<div', 0, at)
    depth = 0
    for tag in re.finditer(r'<(/?)div\b', html[start:]):
        depth += -1 if tag[1] else 1
        if depth == 0:
            return start, html.index('>', start + tag.start()) + 1
    raise ValueError(f'unclosed <div> at {marker}')


def split_page(html: str, sport: Sport) -> tuple[str, str]:
    """(the tables, the rest of the page without the contents list), with nothing cosmetic in the way."""
    start, end = _element(html, 'atom-toc-dropdown')
    html = html[:start] + html[end:]
    marker = 'league-table-container"' if sport.name == 'כדורעף' else 'class="ranking-tables"'
    # Not atom-league-table-container, the table itself.
    marker = 'class="' + marker if not marker.startswith('class') else marker
    start, end = _element(html, marker)
    tables, rest = html[start:end], html[:start] + html[end:]
    squeeze = lambda part: re.sub(r'>\s+', '>', re.sub(r'\s+<', '<', part)).replace('<p></p>', '')  # noqa: E731
    return squeeze(re.sub(r' id="[^"]*"', '', tables)), squeeze(rest)


OUTSIDE = 'something outside the tables differs'
TABLE = 'class="atom-league-table-container'
EMPTY_SECTION_GONE = 'a title with no table under it goes away'
TIED_NAMES = 'tied players swap places, as they do between two renders of the live template'
GONE_CATEGORIES = {'עונות_כדורסל_עם_טבלה_משתנה_ללא_כותרת', 'עונות_כדורסל_עם_כותרת_טבלה_משתנה_ללא_טבלה'}


@dataclass
class Render:
    html: str
    categories: set[str]
    templates: set[str]


def compare_renders(before: Render, after: Render, sport: Sport) -> tuple[list[str], list[str]]:
    """(what is wrong, changes that are fine) between the live season template and the candidate."""
    wrong, fine = [], []
    # Without this a sandbox that never took effect compares the live template with itself.
    if T + 'טבלאות עונה' not in after.templates:
        return ['the candidate was not applied to this render'], fine
    old_tables, old_rest = split_page(before.html, sport)
    new_tables, new_rest = split_page(after.html, sport)
    if old_tables != new_tables:
        if not new_tables and TABLE not in old_tables:
            fine.append(EMPTY_SECTION_GONE)
        else:
            wrong.append(f'the tables differ ({old_tables.count(TABLE)} before, {new_tables.count(TABLE)} after)')
    if old_rest != new_rest:
        wrong.append(OUTSIDE)
    if before.categories - GONE_CATEGORIES != after.categories - GONE_CATEGORIES:
        wrong.append(f'categories differ: {sorted(before.categories ^ after.categories)}')
    start, end = _element(after.html, 'atom-toc-dropdown')
    lines = re.findall(r'<a [^>]*href="#([^"]*)"[^>]*>([^<]*)</a>', after.html[start:end])
    wanted = 1 if new_tables else 0
    target = ANCHOR.replace(' ', '_')  # MediaWiki writes ids and their links with underscores
    if lines.count((target, ANCHOR)) != wanted or after.html.count(f'id="{target}"') != wanted:
        wrong.append('the contents line or the place it jumps to is missing, or there with no tables')
    old_lines = re.findall(r'<a [^>]*href="#[^"]*"[^>]*>([^<]*)</a>', before.html[slice(*_element(before.html, 'atom-toc-dropdown'))])
    lost = [line for line in old_lines if line not in {text for _, text in lines}
            and 'טבל' not in line and ' - ' not in line]
    if lost:
        wrong.append(f'contents lines lost: {lost}')
    return wrong, fine


def only_tied_names_differ(before: Render, after: Render, sport: Sport) -> bool:
    """Outside the tables the pages hold the same pieces, apart from which name a link shows.

    A "top players" box with a tie at its last place picks one of the tied players at random.
    """
    pieces = [Counter('a' if piece.startswith('a href=') else piece
                      for piece in split_page(render.html, sport)[1].split('<')) for render in (before, after)]
    return pieces[0] == pieces[1]


# --- reading and writing the wiki ---------------------------------------------------------------

class Wiki:
    def __init__(self, name: str):
        self.name = name

    def call(self, params: dict, post: bool = True) -> dict:
        from season_api import call

        return call(self.name, params, post=post)

    def titles(self, namespace: int, prefix: str) -> list[str]:
        found, cont = [], {}
        while True:
            data = self.call({'action': 'query', 'list': 'allpages', 'apnamespace': namespace, 'apprefix': prefix,
                              'aplimit': 'max', 'apfilterredir': 'nonredirects', **cont})
            found += [row['title'] for row in data['query']['allpages']]
            if 'continue' not in data:
                return found
            cont = data['continue']

    def texts(self, titles: list[str]) -> dict[str, str]:
        found = {}
        for start in range(0, len(titles), 50):
            data = self.call({'action': 'query', 'prop': 'revisions', 'rvprop': 'content', 'rvslots': 'main',
                              'titles': '|'.join(titles[start:start + 50])})
            found.update({page['title']: page['revisions'][0]['slots']['main']['content']
                          for page in data['query']['pages'] if 'revisions' in page})
        return found

    def leagues(self, sport: Sport) -> dict[str, set[str]]:
        from html import unescape

        found: dict[str, set[str]] = {}
        for offset in range(0, 100_000, 500):
            rows = self.call({'action': 'cargoquery', 'tables': sport.games, 'fields': 'Season,Competition',
                              'group_by': 'Season,Competition', 'order_by': 'Season,Competition',
                              'limit': 500, 'offset': offset})['cargoquery']
            for row in rows:
                found.setdefault(row['title']['Season'], set()).add(unescape(row['title']['Competition'] or ''))
            if len(rows) < 500:
                return found
        raise RuntimeError('the games query never ended')

    def season_pages(self, sport: Sport) -> dict[str, str]:
        namespaces = self.call({'action': 'query', 'meta': 'siteinfo', 'siprop': 'namespaces'})['query']['namespaces']
        prefix = sport.page_prefix
        space, _, rest = prefix.rpartition(':')
        number = next(row['id'] for row in namespaces.values() if row['name'] == space)
        texts = self.texts(self.titles(number, rest))
        return {title: text for title, text in texts.items() if '{{' + f'עונת {sport.name}' in text}

    def render(self, title: str, text: str, override: tuple[str, str] | None = None) -> Render:
        sandbox = ({'templatesandboxtitle': override[0], 'templatesandboxtext': override[1],
                    'templatesandboxcontentmodel': 'wikitext'} if override else {})
        data = self.call({'action': 'parse', 'title': title, 'text': text, 'contentmodel': 'wikitext',
                          'prop': 'text|categories|templates', 'disablelimitreport': 1, **sandbox})['parse']
        return Render(data['text'], {row['category'] for row in data['categories']},
                      {row['title'] for row in data['templates'] if row['exists']})


def table_texts(wiki: Wiki) -> dict[str, str]:
    return {title.removeprefix(T): text for title, text in wiki.texts(wiki.titles(10, 'טבלת')).items()}


def build_plan(wiki: Wiki) -> tuple[list[Assignment], list[str], list[str]]:
    """(the plan, what stops it, table pages that get no fields)."""
    order, tables = ranks(), table_texts(wiki)
    plan, found = [], []
    for sport in SPORTS.values():
        leagues = wiki.leagues(sport)
        for title, text in sorted(wiki.season_pages(sport).items()):
            season = title.removeprefix(sport.page_prefix)
            try:
                today = with_stages(assignments_today(sport, season, text, tables, leagues, order))
            except ValueError as error:
                found.append(str(error))
                continue
            found += order_problems(today, order)
            plan += today
    renderers = {sport.renderer for sport in SPORTS.values()}
    left = sorted(set(tables) - {assignment.page for assignment in plan} - renderers)
    return plan, found, left


SESSION_ENDED = ('ERROR badtoken', 'ERROR assertuserfailed')


def save(pages: dict[str, tuple[str | None, str]], summary: str, apply: bool, log: Path) -> int:
    """Write {title: (text it was built from, new text)}; stop at the first refusal."""
    changed = {title: pair for title, pair in pages.items() if pair[0] != pair[1]}
    print(f'{len(pages)} pages, {len(changed)} to write')
    if not apply:
        for title, (old, new) in list(changed.items())[:5]:
            print(f'--- {title}\n{new[:260]}')
        print('dry run - nothing written; add --apply')
        return 0
    import deploy_modules_prod as deploy
    import pywikibot as pw

    connection = deploy.site()
    deploy.SUMMARY = summary
    log.parent.mkdir(parents=True, exist_ok=True)

    def note(**row) -> None:
        with log.open('a', encoding='utf-8') as out:
            out.write(json.dumps(row, ensure_ascii=False) + '\n')

    for title, (old, new) in changed.items():
        page = pw.Page(connection, title)
        exists = page.exists()
        if (page.text if exists else None) != old:
            raise SystemExit(f'{title} was edited since it was read - refusing to overwrite it')
        # Before the request: a save that lands but never answers is still in the log.
        note(title=title, old=old, new=new, result='about to write')
        base = page.latest_revision_id if exists else None
        result = deploy.publish(connection, title, new, base)
        if result in SESSION_ENDED:
            # The wiki refused before saving. Log in again and try this page once more.
            note(title=title, result=result)
            connection.tokens.clear()
            connection.login()
            result = deploy.publish(connection, title, new, base)
        note(title=title, result=result)
        print(f'{result:8} {title}', flush=True)
        if result != 'ok':
            raise SystemExit(f'stopped at {title}; the pages before it are saved, see {log}')
        time.sleep(3)
    return 0


def undo_pages(log: Path, live: dict[str, str]) -> dict[str, tuple[str, str]]:
    """What puts back every edited page of a log that still holds what the tool wrote. Created pages stay."""
    first, last = {}, {}
    for line in log.read_text(encoding='utf-8').splitlines():
        row = json.loads(line)
        if 'new' in row and row['old'] is not None:
            # Someone edited the page between two of our rows: go back to their text, not past it.
            if last.get(row['title'], '').strip() != row['old'].strip():
                first[row['title']] = row['old']
            last[row['title']] = row['new']
    pages = {}
    for title, old in first.items():
        if live.get(title, '').strip() == last[title].strip():
            pages[title] = (live[title], old)
        elif live.get(title, '').strip() != old.strip():
            print(f'left alone, edited since: {title}')
    return pages


def read_plan(path: Path) -> list[Assignment]:
    return [Assignment(**row) for row in json.loads(path.read_text(encoding='utf-8'))]


def compare_season_pages(wiki: Wiki, sport: Sport, candidate: str, only: str | None) -> int:
    failures = noted = 0
    pages = {title: text for title, text in wiki.season_pages(sport).items() if not only or only in title}
    if not pages:
        raise SystemExit('no season page matches - nothing was compared')
    for title, text in sorted(pages.items()):
        before = wiki.render(title, text)
        after = wiki.render(title, text, (sport.season_template, candidate))
        wrong, fine = compare_renders(before, after, sport)
        # Such a page differs from itself too, and only then is the difference let through.
        if OUTSIDE in wrong and only_tied_names_differ(before, after, sport):
            again = wiki.render(title, text)
            if split_page(before.html, sport)[1] != split_page(again.html, sport)[1]:
                wrong.remove(OUTSIDE)
                fine.append(TIED_NAMES)
        failures += bool(wrong)
        noted += bool(fine)
        print(f'{title}: {"; ".join(["WRONG: " + w for w in wrong] + fine) or "same"}', flush=True)
    print(f'{len(pages)} season pages, {failures} wrong, {noted} with a change that is fine')
    return 1 if failures else 0


def compare_renderers(wiki: Wiki, directory: Path) -> int:
    failures = 0
    tables = table_texts(wiki)
    for sport in SPORTS.values():
        names = sorted(name for name, text in tables.items()
                       if name != sport.renderer and renderer_calls(text, sport.renderer))
        text = '\n'.join(f'<div class="compare-{index}">\n{{{{{name}}}}}\n</div>' for index, name in enumerate(names))
        candidate = (directory / f'{sport.renderer}.wiki').read_text(encoding='utf-8')
        before = wiki.render('ארגז חול', text)
        after = wiki.render('ארגז חול', text, (T + sport.renderer, candidate))
        assigns = T + 'שיוך טבלה לעונה'
        if assigns in before.templates or assigns not in after.templates:
            verdict = 'NOT COMPARED: the live renderer is already switched, or the candidate was not applied'
        else:
            verdict = 'identical' if before.html == after.html else 'DIFFERENT'
        failures += verdict != 'identical' or not names
        print(f'{sport.name}: {len(names)} tables {verdict}')
    return 1 if failures else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--wiki', choices=('local', 'prod'), required=True)
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('plan', 'candidates'):
        commands.add_parser(name).add_argument('--out', type=Path, required=True)
    commands.add_parser('compare-renderers').add_argument('--candidates', type=Path, required=True)
    compare = commands.add_parser('compare')
    compare.add_argument('--sport', choices=SPORTS, required=True)
    compare.add_argument('--candidates', type=Path, required=True)
    compare.add_argument('--only')
    for name in ('helpers', 'fill', 'categories', 'strip', 'undo'):
        command = commands.add_parser(name)
        if name in ('fill', 'categories'):
            command.add_argument('--plan', type=Path, required=True)
        command.add_argument('--only', help='only pages whose title contains this')
        command.add_argument('--apply', action='store_true')
        command.add_argument('--log', type=Path, required=name == 'undo',
                             default=None if name == 'undo' else Path(f'.claude/tmp/season_tables_{name}.jsonl'))
    options = parser.parse_args()
    wiki = Wiki(options.wiki)
    if getattr(options, 'apply', False) and options.wiki != 'prod':
        raise SystemExit('--apply saves through the bot account on production; there is no local save')

    if options.command == 'plan':
        plan, found, left = build_plan(wiki)
        print(f'{len(plan)} tables in {len({(a.sport, a.season) for a in plan})} seasons, '
              f'{sum(a.stage is not None for a in plan)} with a stage number')
        print(f'{len(left)} table pages get no fields: {", ".join(left)}')
        if found:
            print('\n'.join(found))
            return 1
        options.out.write_text(json.dumps([asdict(a) for a in plan], ensure_ascii=False, indent=1), encoding='utf-8')
        return 0
    if options.command == 'candidates':
        options.out.mkdir(parents=True, exist_ok=True)
        for sport in SPORTS.values():
            live = wiki.texts([T + sport.renderer, sport.season_template])
            for title, build in ((T + sport.renderer, renderer_candidate),
                                 (sport.season_template, season_template_candidate)):
                if is_switched(live[title]):
                    print(f'already switched on this wiki: {title}')
                    continue
                text = build(live[title], sport)
                path = options.out / f'{title.removeprefix(T)}.wiki'
                path.write_text(text, encoding='utf-8')
                print(path)
        path = options.out / 'עונת כדורסל תיעוד.wiki'
        doc = wiki.texts([BASKETBALL_DOC])[BASKETBALL_DOC]
        if 'טבלה משתנה' not in doc:
            return 0
        path.write_text(basketball_doc_candidate(doc), encoding='utf-8')
        print(path)
        return 0
    if options.command == 'compare-renderers':
        return compare_renderers(wiki, options.candidates)
    if options.command == 'compare':
        sport = SPORTS[options.sport]
        candidate = (options.candidates / f'{sport.season_template.removeprefix(T)}.wiki').read_text(encoding='utf-8')
        return compare_season_pages(wiki, sport, candidate, options.only)

    if options.command == 'helpers':
        live = wiki.texts(list(HELPERS))
        pages = {title: (live.get(title), (WIKI_PAGES / name).read_text(encoding='utf-8').strip())
                 for title, name in HELPERS.items()}
        summary = 'MaccabiBot - תבניות עזר לטבלאות בעמודי העונה'
    elif options.command == 'undo':
        written = {json.loads(line)['title'] for line in options.log.read_text(encoding='utf-8').splitlines()}
        pages = undo_pages(options.log, wiki.texts(sorted(written)))
        summary = 'MaccabiBot - ביטול שיוך הטבלאות לעונה'
        options.log = options.log.with_suffix('.undo.jsonl')
    elif options.command == 'fill':
        plan = read_plan(options.plan)
        live = wiki.texts([T + assignment.page for assignment in plan])
        pages = {T + a.page: (live[T + a.page], with_fields(live[T + a.page], a, SPORTS[a.sport].renderer))
                 for a in plan}
        summary = 'MaccabiBot - שיוך הטבלה לעמוד העונה'
    elif options.command == 'categories':
        wanted = category_pages(read_plan(options.plan))
        live = wiki.texts(list(wanted))
        pages = {title: (live.get(title), text) for title, text in wanted.items()
                 if title not in live or is_auto_category(live[title], title)}
        summary = 'MaccabiBot - קטגוריה לטבלאות העונה'
    else:
        basketball = SPORTS['כדורסל']
        if not is_switched(wiki.texts([basketball.season_template])[basketball.season_template]):
            raise SystemExit(f'{basketball.season_template} still shows its tables by these parameters - switch it first')
        texts = wiki.season_pages(basketball)
        named = {T + name.strip() for text in texts.values()
                 for name in re.findall(r'\|[ \t]*טבלה משתנה\d[ \t]*=([^\n|{}]+)', text) if name.strip()}
        tables = wiki.texts(sorted(named)) if named else {}
        lost = [row for title, text in texts.items() for row in tables_not_taken_over(title, text, tables)]
        if lost:
            raise SystemExit('these tables would disappear, their pages do not carry the season: ' + '; '.join(lost))
        pages = {title: (text, without_variable_tables(text)) for title, text in texts.items()}
        summary = 'MaccabiBot - הטבלאות משויכות לעונה בדף הטבלה'
    if options.only:
        pages = {title: pair for title, pair in pages.items() if options.only in title}
    return save(pages, summary, options.apply, options.log)


if __name__ == '__main__':
    sys.exit(main())
