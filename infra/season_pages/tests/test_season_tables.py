"""Season tables: which fields a table page gets, the rebuilt templates, and what `compare` catches.

fixtures/season_templates/ holds the three season templates as they were on production on 2026-12-23.
"""
from pathlib import Path

import pytest

from season_tables import (OUTSIDE, SPORTS, Assignment, assignments_today, category_pages, compare_renders,
                           order_problems, ranks, renderer_candidate, season_template_candidate, sort_key,
                           with_fields, with_stages, without_variable_tables)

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
    assert candidate.count('id="טבלאות"') == 1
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


def test_category_pages_cover_every_season_and_the_tracking_categories():
    pages = category_pages(basketball_1976())
    assert '[[כדורסל:עונת 1976/77]]' in pages['קטגוריה:טבלאות עונת 1976/77 (כדורסל)']
    assert {'קטגוריה:טבלאות עונות כדורסל', 'קטגוריה:טבלאות ללא שיוך לעונה', 'קטגוריה:טבלאות עם מפעל ללא סדר'} < set(pages)


def rendered(tables, contents='טבלת הליגה', anchor='', games='5'):
    return (f'<div><div class="atom-toc"><div class="atom-toc-dropdown"><a>{contents}</a></div></div>\n'
            f'<div class="ranking-tables"{anchor}>\n{tables}\n</div>\n<div>{games}</div></div>')


ONE = '<div class="table-container"><div class="atom-league-table-container"><div class="row">מכבי</div></div></div>'
TWO = ONE.replace('מכבי', 'הפועל')


def test_compare_ignores_the_contents_list_and_the_anchor():
    assert compare_renders(rendered(ONE), rendered(ONE, 'טבלאות', ' id="טבלאות"'), BASKETBALL) == []


def test_compare_catches_an_order_change_a_lost_table_and_a_change_elsewhere():
    before = rendered(ONE + TWO)
    assert compare_renders(before, rendered(TWO + ONE), BASKETBALL) == ['the tables differ']
    assert compare_renders(before, rendered(ONE), BASKETBALL) == ['the tables differ']
    assert compare_renders(before, '<div><div>5</div></div>', BASKETBALL)[0] == 'the tables differ'
    assert compare_renders(before, rendered(ONE + TWO, games='6'), BASKETBALL) == [OUTSIDE]


def test_a_title_with_no_table_under_it_may_go_away():
    before = rendered('<h3>טבלת הליגה</h3><div class="text"></div>')
    assert compare_renders(before, '<div><div class="atom-toc"></div><div>5</div></div>', FOOTBALL) == []
