"""Production gate for Module:Dynasties, for its first switch: does every tile on שושלות מכביסטיות get
the numbers and the place that the retired weekly bot typed into the page?

Reads the LIVE page while it still carries the typed |מדד= / |שנים= and the bot's tile order. Once the
page no longer types them, this gate has nothing to compare against: it is single-use. Renders every
tile through the UNSAVED module (TemplateSandbox, no
edit), in one parse so the page variables are shared as on the real page, and checks per tile:
  - the numbers line equals the one the template builds today from |מדד= and |שנים=;
  - inside each grid the CSS order never decreases, so the grid shows the job's order.
The parse must list the module in prop=templates and carry no script error, or an ignored
override would pass. --selftest gives every tile the next sport's records: it must disagree.

Run from the repository root:
    uv run python infra/lua_modules/compare_dynasties.py [--selftest]
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, 'infra/season_pages')
sys.path.insert(0, 'infra/lua_modules')
from season_api import call  # noqa: E402
from compare_stadium_leaderboards import page_text  # noqa: E402

PAGE = 'שושלות מכביסטיות'
MODULE = 'Module:Dynasties'
# prop=templates names the module by the wiki's local namespace.
MODULE_LISTED = 'יחידה:Dynasties'
SOURCE = Path('infra/lua_modules/Module_Dynasties.lua')
GRID_OPEN = '<div class="dynasty-grid">'
TILE = re.compile(r'\{\{שושלת\n(.*?)\n\}\}', re.S)
SECTION_TITLE = re.compile(r'\{\{פרק\n\|כותרת=([^\n]+)')
PERIOD = re.compile(r'<div class="dynasty-period">.*?</div>', re.S)
ORDER = re.compile(r'###(-?\d+)###')
SHIFTED = {'כדורגל': 'כדורסל', 'כדורסל': 'כדורעף', 'כדורעף': 'כדורגל', 'כדוריד': 'כדוריד'}


def tiles_by_grid(text: str) -> list[tuple[str, list[dict[str, str]]]]:
    grids, position = [], 0
    while (start := text.find(GRID_OPEN, position)) != -1:
        end = text.index('</div>', start)
        titles = [m for m in SECTION_TITLE.finditer(text) if m.start() < start]
        sport = titles[-1].group(1).strip()
        tiles = [dict(line[1:].split('=', 1) for line in body.split('\n'))
                 for body in TILE.findall(text[start:end])]
        grids.append((sport, tiles))
        position = end
    return grids


def expected_period(tile: dict[str, str]) -> str:
    if not tile.get('מדד'):
        return ''
    return (f'<div class="dynasty-period">{tile["מדד"]} במכבי · '
            f'<span class="dynasty-years">{tile["שנים"]}</span></div>')


def invoke(entry: str, sport: str, tile: dict[str, str]) -> str:
    return (f'{{{{#invoke:Dynasties|{entry}|ענף={sport}|אנשים={tile["אנשים"]}'
            f'|ללא דף={tile.get("ללא דף", "")}}}}}')


def render(grids, selftest: bool) -> tuple[list[str], str, str]:
    flat = [(SHIFTED[sport] if selftest else sport, tile) for sport, tiles in grids for tile in tiles]
    text = ''.join(f'@@@{i}@@@{invoke("period", sport, tile)}###{invoke("order", sport, tile)}###'
                   for i, (sport, tile) in enumerate(flat)) + f'@@@{len(flat)}@@@'
    data = call('prod', {'action': 'parse', 'title': PAGE, 'text': text, 'contentmodel': 'wikitext',
                         'prop': 'text|templates', 'disablelimitreport': '1',
                         'templatesandboxtitle': MODULE, 'templatesandboxtext': SOURCE.read_text(),
                         'templatesandboxcontentmodel': 'Scribunto'}, post=True)['parse']
    pieces = re.split(r'@@@(\d+)@@@', data['text'])
    found = {int(pieces[i]): pieces[i + 1] for i in range(1, len(pieces) - 1, 2)}
    assert sorted(found) == list(range(len(flat) + 1)), 'markers lost'
    templates = ' '.join(entry['title'] for entry in data['templates'])
    return [found[i] for i in range(len(flat))], templates, data['text']


def main() -> int:
    selftest = '--selftest' in sys.argv
    grids = tiles_by_grid(page_text(PAGE))
    pieces, templates, html = render(grids, selftest)
    if MODULE_LISTED not in templates:
        print(f'FAIL: the parse did not use {MODULE} - the override was ignored')
        return 1
    if 'scribunto-error' in html or 'שגיאת סקריפט' in html:
        error = re.search(r'scribunto-error[^>]*>([^<]*)', html)
        print(f'FAIL: a script error on the page: {error.group(1) if error else "?"}')
        return 1
    differences, index = 0, 0
    for sport, tiles in grids:
        orders = []
        for tile in tiles:
            piece = pieces[index]
            index += 1
            period = PERIOD.search(piece)
            got = period.group(0) if period else ''
            if got != expected_period(tile):
                differences += 1
                print(f'DIFF {sport}: {tile["אנשים"][:60]}\n  job:    {expected_period(tile)}\n  module: {got}')
            orders.append(int(ORDER.search(piece).group(1)))
        if orders != sorted(orders):
            differences += 1
            print(f'ORDER {sport}: the grid would not keep the job\'s order: {orders}')
    total = sum(len(tiles) for _, tiles in grids)
    print(f'{"selftest" if selftest else "gate"}: {total} tiles in {len(grids)} grids, {differences} differences')
    if selftest:
        return 0 if differences else 1
    return 1 if differences else 0


if __name__ == '__main__':
    sys.exit(main())
