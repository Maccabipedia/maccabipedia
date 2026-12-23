"""Season tables: which fields a table page gets, the rebuilt templates, and what `compare` catches.

fixtures/season_templates/ holds the three season templates as they were on production on 2026-12-23.
"""
import json
from pathlib import Path

import pytest

from season_tables import (EMPTY_SECTION_GONE, OUTSIDE, SPORTS, Assignment, Render, assignments_today,
                           category_pages, compare_renders, is_auto_category, only_tied_names_differ, order_problems, ranks,
                           renderer_candidate, season_template_candidate, sort_key, tables_not_taken_over,
                           undo_pages, with_fields,
                           with_stages, without_variable_tables)

FIXTURES = Path(__file__).parent / 'fixtures' / 'season_templates'
FOOTBALL, BASKETBALL, VOLLEYBALL = (SPORTS[name] for name in ('כדורגל', 'כדורסל', 'כדורעף'))
ORDER = ranks()

CUP = 'טבלת גביע אירופה לאלופות (כדורסל) 1976/77 '
BASKETBALL_1976 = (
    '{{עונת כדורסל\n|הישגים=הליגה הלאומית^זכיה\n'
    f'|טבלה משתנה1={CUP}(שלב הבתים)\n|כותרת טבלה משתנה1=גביע אירופה לאלופות (שלב הבתים)\n'
    f'|טבלה משתנה2={CUP}(בית הגמר)\n|כותרת טבלה משתנה2=גביע אירופה לאלופות (בית הגמר)\n|קפטנים=\n}}}}')
BASKETBALL_TABLE = '{{טבלת כדורסל\n|טבלה=מכבי תל אביב^6^5^1^542^470^11\n}}'


def live(sport):
    return (FIXTURES / f'{sport.name}.wiki').read_text(encoding='utf-8')


def basketball_1976():
    tables = {name: BASKETBALL_TABLE for name in ('טבלת ליגת כדורסל 1976/77', CUP + '(שלב הבתים)', CUP + '(בית הגמר)')}
    return assignments_today(BASKETBALL, '1976/77', BASKETBALL_1976, tables, {'1976/77': {'הליגה הלאומית'}}, ORDER)


def test_ranks_are_read_from_the_wiki_text_with_its_fall_through_lines():
    assert ORDER['כדורגל', 'הליגה המחוזית'] == ORDER['כדורגל', 'ליגת העל'] == 10
    assert ORDER['כדורגל', 'ליגת החירום'] == 11
    # The same name is a different tier in each sport.
    assert (ORDER['כדורגל', 'הליגה האירופית'], ORDER['כדורסל', 'הליגה האירופית']) == (62, 60)


def test_stage_numbers_only_where_page_names_sort_the_wrong_way():
    today = with_stages(basketball_1976())
    assert [(a.title, a.stage) for a in today] == [
        ('טבלת הליגה', None), ('גביע אירופה לאלופות (שלב הבתים)', 1), ('גביע אירופה לאלופות (בית הגמר)', 2)]
    assert order_problems(today, ORDER) == []


def test_without_the_stage_the_changed_order_is_reported():
    assert 'the order would change' in order_problems(basketball_1976(), ORDER)[0]


def test_an_unlisted_competition_is_reported():
    today = [Assignment('טבלת גביע חדש 2030/31', 'כדורגל', '2030/31', 'גביע חדש', 'גביע חדש')]
    assert 'גביע חדש is not in competition_order.wiki' in order_problems(today, ORDER)[0]
    assert sort_key(today[0], ORDER).startswith('99 0 ')


def test_the_emergency_league_follows_the_league_of_1947_48():
    tables = {name: '{{טבלת ליגת כדורגל\n|טבלה=מכבי תל אביב^5^5^0^0^26^4^10\n}}'
              for name in ('טבלת ליגת כדורגל 1947/48', 'טבלת ליגת החירום 1947/48')}
    today = assignments_today(FOOTBALL, '1947/48', '{{עונת כדורגל}}', tables, {'1947/48': {'ליגה א', 'ליגת החירום'}}, ORDER)
    assert [(a.competition, a.title) for a in today] == [('ליגה א', 'טבלת הליגה'), ('ליגת החירום', 'טבלת ליגת החירום')]
    assert order_problems(today, ORDER) == []


def test_a_note_instead_of_a_table_gets_no_fields():
    tables = {'טבלת ליגת כדורגל 1943': '<!-- בשנה זו לא התקיימה ליגה -->'}
    assert assignments_today(FOOTBALL, '1943', '{{עונת כדורגל}}', tables, {}, ORDER) == []


def test_two_leagues_in_the_games_are_settled_by_the_titles_or_refused():
    tables = {'טבלת ליגת כדורגל 1998/99': '{{טבלת ליגת כדורגל\n|טבלה=x\n}}'}
    leagues = {'1998/99': {'ליגת העל', 'ליגה לאומית', 'גביע הטוטו'}}
    page = '{{עונת כדורגל\n|הישגים=ליגה לאומית^סגנות, גביע המדינה^גמר\n}}'
    assert assignments_today(FOOTBALL, '1998/99', page, tables, leagues, ORDER)[0].competition == 'ליגה לאומית'
    with pytest.raises(ValueError, match='which league'):
        assignments_today(FOOTBALL, '1998/99', '{{עונת כדורגל}}', tables, leagues, ORDER)


def test_fields_go_in_first_and_only_once():
    assignment = with_stages(basketball_1976())[2]
    text = with_fields(BASKETBALL_TABLE, assignment, BASKETBALL.renderer)
    assert text == ('{{טבלת כדורסל\n|עונה=1976/77\n|מפעל=גביע אירופה לאלופות\n|כותרת=גביע אירופה לאלופות (בית הגמר)\n'
                    '|מספר שלב=2\n|טבלה=מכבי תל אביב^6^5^1^542^470^11\n}}')
    assert with_fields(text, assignment, BASKETBALL.renderer) == text


def test_fields_are_not_written_over_different_ones():
    assignment = basketball_1976()[0]
    text = BASKETBALL_TABLE.replace('|טבלה=', '|עונה=1975/76\n|טבלה=')
    with pytest.raises(ValueError, match='already carries other fields'):
        with_fields(text, assignment, BASKETBALL.renderer)


def test_a_european_football_page_keeps_its_title_switch():
    page = 'טבלת בית בינלאומי כדורגל 2015/16'
    text = ("{{#switch: {{{1|}}}\n|כותרת=ליגת האלופות - בית ז'\n|#default={{טבלת ליגת כדורגל\n|מספר יורדות=0\n|טבלה=x\n}}\n}}")
    [assignment] = assignments_today(FOOTBALL, '2015/16', '', {page: text}, {}, ORDER)
    assert (assignment.competition, assignment.title) == ('ליגת האלופות', "ליגת האלופות - בית ז'")
    filled = with_fields(text, assignment, FOOTBALL.renderer)
    assert filled.startswith("{{#switch: {{{1|}}}\n|כותרת=ליגת האלופות - בית ז'\n|#default={{טבלת ליגת כדורגל\n|עונה=2015/16\n")


@pytest.mark.parametrize('sport', SPORTS.values(), ids=lambda sport: sport.name)
def test_season_templates_show_the_category_and_refuse_a_second_time(sport):
    candidate = season_template_candidate(live(sport), sport)
    assert candidate.count(f'{{{{טבלאות עונה |ענף={sport.name} |') == 1
    assert candidate.count('id="טבלאות דירוג"') == 1
    assert 'טבלת דירוג' not in candidate and '|טבלת הליגה' not in candidate
    # A season with no league table still goes into its tracking category.
    assert f'עונות {sport.name} ללא טבלת ליגה' in candidate
    with pytest.raises(ValueError, match='already'):
        season_template_candidate(candidate, sport)


def test_a_template_that_changed_is_refused():
    with pytest.raises(ValueError, match='changed'):
        season_template_candidate(live(FOOTBALL).replace('טבלת הליגה}}', 'טבלה}}'), FOOTBALL)


def test_renderer_assigns_its_page():
    candidate = renderer_candidate('<includeonly><!--\n\n-->{{#תנאי: x}}</includeonly>', VOLLEYBALL)
    assert '{{שיוך טבלה לעונה |ענף=כדורעף |עונה={{{עונה|}}} |' in candidate
    with pytest.raises(ValueError):
        renderer_candidate(candidate, VOLLEYBALL)


def test_strip_removes_the_old_parameters_and_nothing_else():
    assert without_variable_tables(BASKETBALL_1976) == '{{עונת כדורסל\n|הישגים=הליגה הלאומית^זכיה\n|קפטנים=\n}}'


def test_strip_keeps_the_end_of_the_template_when_it_shares_the_line():
    assert without_variable_tables('{{עונת כדורסל\n|קפטנים=\n|טבלה משתנה1=טבלה א}}') == '{{עונת כדורסל\n|קפטנים=\n}}'


def test_strip_names_a_table_whose_page_was_never_filled():
    title = 'כדורסל:עונת 1976/77'
    filled = '{{טבלת כדורסל\n|עונה=1976/77\n|טבלה=x\n}}'
    tables = {f'תבנית:{CUP}(שלב הבתים)': filled, f'תבנית:{CUP}(בית הגמר)': BASKETBALL_TABLE}
    assert tables_not_taken_over(title, BASKETBALL_1976, tables) == [f'{title}: {CUP}(בית הגמר)']
    tables[f'תבנית:{CUP}(בית הגמר)'] = filled
    assert tables_not_taken_over(title, BASKETBALL_1976, tables) == []


def test_undo_goes_back_to_a_persons_edit_and_not_past_it(tmp_path):
    log = tmp_path / 'log.jsonl'
    rows = [{'title': 'א', 'old': 'ישן', 'new': 'ישן+שדות'}, {'title': 'א', 'result': 'refused'},
            {'title': 'א', 'old': 'אדם', 'new': 'אדם+שדות'}]
    log.write_text('\n'.join(json.dumps(row) for row in rows), encoding='utf-8')
    assert undo_pages(log, {'א': 'אדם+שדות'}) == {'א': ('אדם+שדות', 'אדם')}


def test_category_pages_cover_every_season_and_the_tracking_categories():
    pages = category_pages(basketball_1976())
    assert '[[כדורסל:עונת 1976/77]]' in pages['קטגוריה:טבלאות עונת 1976/77 (כדורסל)']
    assert {'קטגוריה:טבלאות עונות כדורסל', 'קטגוריה:טבלאות ללא שיוך לעונה', 'קטגוריה:טבלאות עם מפעל ללא סדר'} < set(pages)


HELPER = 'תבנית:טבלאות עונה'


def test_only_the_untouched_automatic_category_page_is_replaced():
    title = 'קטגוריה:טבלאות עונות כדורגל'
    auto = ('זהו דף קטגוריה.\nכאן מופיעים כל הדפים בקטגוריה "טבלאות עונות כדורגל", כמו גם כל קטגוריות המשנה של '
            'הקטגוריה "טבלאות עונות כדורגל", אם קיימות.')
    assert is_auto_category(auto, title)
    assert not is_auto_category(auto + '\nהערה של עורך', title)


def rendered(tables, contents=('טבלת הליגה',), anchor='', games='<b>5</b>', categories=(), templates=(HELPER,)):
    lines = ''.join(f'<a href="#{line.replace(" ", "_")}">{line}</a>' for line in ('הישגים', *contents, 'משחקים'))
    section = f'<div class="ranking-tables"{anchor}>\n{tables}\n</div>' if tables else ''
    return Render(f'<div><div class="atom-toc"><div class="atom-toc-dropdown">{lines}</div></div>\n'
                  f'{section}\n<div>{games}</div></div>', set(categories), set(templates))


def new(tables, **changes):
    return rendered(tables, **{'contents': ('טבלאות דירוג',), 'anchor': ' id="טבלאות_דירוג"', **changes})


ONE = ('<div class="table-container"><div class="atom-league-table-container bb-table"><div class="row">מכבי</div>'
       '</div></div>')
TWO = ONE.replace('מכבי', 'הפועל')


def wrong(before, after, sport=BASKETBALL):
    return compare_renders(before, after, sport)[0]


def test_compare_accepts_the_new_contents_line_and_its_anchor():
    assert compare_renders(rendered(ONE), new(ONE), BASKETBALL) == ([], [])


def test_compare_catches_an_order_change_a_lost_table_and_a_change_elsewhere():
    assert wrong(rendered(ONE + TWO), new(TWO + ONE)) == ['the tables differ (2 before, 2 after)']
    assert wrong(rendered(ONE + TWO), new(ONE)) == ['the tables differ (2 before, 1 after)']
    assert wrong(rendered(ONE), new('', contents=(), anchor='')) == ['the tables differ (1 before, 0 after)']
    assert wrong(rendered(ONE), new(ONE, games='<b>6</b>')) == [OUTSIDE]


def test_compare_refuses_a_candidate_that_was_never_applied():
    assert wrong(rendered(ONE), rendered(ONE, templates=())) == ['the candidate was not applied to this render']


def test_compare_catches_a_missing_contents_line_anchor_or_category():
    assert 'the contents line' in wrong(rendered(ONE), new(ONE, contents=()))[0]
    assert 'the contents line' in wrong(rendered(ONE), new(ONE, anchor=''))[0]
    assert 'categories differ' in wrong(rendered(ONE, categories=['עונות_כדורסל']), new(ONE))[0]


def test_a_title_with_no_table_under_it_may_go_away_and_is_said():
    before = rendered('<h3>טבלת הליגה</h3><div class="text"></div>')
    assert compare_renders(before, new('', contents=(), anchor=''), FOOTBALL) == ([], [EMPTY_SECTION_GONE])


def test_tied_names_are_told_apart_from_a_real_change():
    row = '<a href="/{0}">{0}</a><b>{1}</b>'
    before = rendered(ONE, games=row.format('א', 3))
    assert only_tied_names_differ(before, new(ONE, games=row.format('ב', 3)), BASKETBALL)
    assert not only_tied_names_differ(before, new(ONE, games=row.format('א', 4)), BASKETBALL)
    assert not only_tied_names_differ(before, new(ONE, games=''), BASKETBALL)


def test_undo_restores_the_first_text_and_leaves_later_edits_alone(tmp_path):
    log = tmp_path / 'log.jsonl'
    rows = [{'title': 'א', 'old': 'ישן', 'new': 'חדש', 'result': 'about to write'}, {'title': 'א', 'result': 'ok'},
            {'title': 'ב', 'old': 'ישן', 'new': 'חדש', 'result': 'about to write'},
            {'title': 'ג', 'old': None, 'new': 'נוצר', 'result': 'about to write'}]
    log.write_text('\n'.join(json.dumps(row) for row in rows), encoding='utf-8')
    # א timed out or landed, it does not matter: the live text decides. ב was edited by someone since.
    assert undo_pages(log, {'א': 'חדש', 'ב': 'מישהו ערך', 'ג': 'נוצר'}) == {'א': ('חדש', 'ישן')}
