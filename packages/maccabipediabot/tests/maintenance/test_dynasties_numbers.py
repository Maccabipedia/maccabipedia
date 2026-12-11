import datetime

import pytest

from maccabipediabot.maintenance.dynasties_numbers import (
    FamilyNumbers, PageStructureError, PersonRecord, family_members, family_numbers, refresh_page, update_tile,
    years_text,
)

TODAY = datetime.date(2026, 12, 11)
SEASON_START = "2026-08-20"
STARTS = {"כדורגל": SEASON_START}

BRUMER = "{{שושלת\n|אנשים=[[גדי ברומר]] ו[[אלון ברומר]]\n|קשר=תאומים\n|מדד=500 הופעות\n|שנים=1991–2004\n}}"
MERIMOVICH = "{{שושלת\n|אנשים=[[מנחם מרימוביץ']] ו[[יוסף מרימוביץ'|יוסל'ה מרימוביץ']]\n}}"
TURIKA = "{{שושלת\n|אנשים=[[אברהם טוריקה]] ופנחס טוריקה\n|ללא דף=פנחס טוריקה\n}}"
LAMPERT = "{{שושלת\n|אנשים=דוד למפרט, דב למפרט ומשה למפרט\n}}"
BLATT = "{{שושלת\n|אנשים=[[כדורסל: דייוויד בלאט|דיוויד בלאט]] ובנו [[כדורסל:תמיר בלאט|תמיר בלאט]]\n}}"

FOOTBALL = {
    "גדי ברומר": PersonRecord(games=300, first="1991-08-01", last="2004-05-01"),
    "אלון ברומר": PersonRecord(games=245, first="1992-08-01", last="2003-05-01"),
    "מנחם מרימוביץ'": PersonRecord(games=100, first="1934-01-01", last="1950-01-01"),
    "יוסף מרימוביץ'": PersonRecord(games=72, first="1940-01-01", last="1988-01-01"),
    "אברהם טוריקה": PersonRecord(games=59, first="1944-01-01", last="1956-01-01"),
    "פנחס טוריקה": PersonRecord(games=13, first="1939-10-28", last="1944-09-30"),
}


def page(*tiles: str, sport: str = "כדורגל") -> str:
    return ("{{פרק\n|כותרת=" + sport + "\n|טקסט=<h4 class=\"dynasty-group\">אחים</h4>"
            + '<div class="dynasty-grid">' + "".join(tiles) + "</div>\n}}"
            + '<div class="dynasty-footnote">הנתונים מחושבים, נכון לנובמבר 2026.</div>')


def test_members_are_link_targets_without_the_sport_namespace():
    assert family_members(BLATT) == ["דייוויד בלאט", "תמיר בלאט"]
    assert family_members(MERIMOVICH) == ["מנחם מרימוביץ'", "יוסף מרימוביץ'"]


def test_members_include_the_unlinked_names():
    assert family_members(TURIKA) == ["אברהם טוריקה", "פנחס טוריקה"]


def test_a_family_with_no_records_has_no_numbers():
    assert family_numbers(family_members(LAMPERT), FOOTBALL, SEASON_START) is None


def test_family_numbers_sum_games_and_span_the_years():
    numbers = family_numbers(family_members(TURIKA), FOOTBALL, SEASON_START)
    assert numbers == FamilyNumbers(games=72, first="1939-10-28", last="1956-01-01", active=False)


def test_years_read_from_first_to_last_and_from_for_an_active_family():
    assert years_text(FamilyNumbers(1, "1934-01-01", "1988-01-01", active=False)) == "1934–1988"
    assert years_text(FamilyNumbers(1, "1947-04-26", "1947-05-31", active=False)) == "1947"
    assert years_text(FamilyNumbers(1, "1972-01-01", "2026-11-30", active=True)) == "מ-1972"


def test_update_tile_adds_the_numbers_after_the_names():
    tile = update_tile(MERIMOVICH, FamilyNumbers(172, "1934-01-01", "1988-01-01", active=False))
    assert tile == ("{{שושלת\n|אנשים=[[מנחם מרימוביץ']] ו[[יוסף מרימוביץ'|יוסל'ה מרימוביץ']]\n"
                    "|מדד=172 הופעות\n|שנים=1934–1988\n}}")


def test_update_tile_removes_the_numbers_when_there_are_no_records():
    assert update_tile(LAMPERT.replace("}}", "|מדד=3 הופעות\n}}"), None) == "{{שושלת\n|אנשים=דוד למפרט, דב למפרט ומשה למפרט\n}}"


def test_refresh_sorts_by_games_puts_unrecorded_last_and_keeps_the_rest():
    refreshed = refresh_page(page(LAMPERT, TURIKA, MERIMOVICH, BRUMER), {"כדורגל": FOOTBALL}, STARTS, TODAY)
    order = [refreshed.index(name) for name in ("גדי ברומר", "מנחם מרימוביץ'", "אברהם טוריקה", "דוד למפרט")]
    assert order == sorted(order)
    assert "|מדד=545 הופעות\n|שנים=1991–2004" in refreshed
    assert "|קשר=תאומים" in refreshed
    assert "|ללא דף=פנחס טוריקה" in refreshed


def test_refresh_updates_the_as_of_date():
    assert "נכון לדצמבר 2026" in refresh_page(page(BRUMER), {"כדורגל": FOOTBALL}, STARTS, TODAY)


def test_refresh_does_not_use_another_sports_records():
    refreshed = refresh_page(page(BRUMER, sport="כדורסל"), {"כדורגל": FOOTBALL}, STARTS, TODAY)
    assert "|מדד=500 הופעות" in refreshed


def test_refresh_is_stable_when_nothing_changed():
    once = refresh_page(page(LAMPERT, TURIKA, MERIMOVICH, BRUMER), {"כדורגל": FOOTBALL}, STARTS, TODAY)
    assert refresh_page(once, {"כדורגל": FOOTBALL}, STARTS, TODAY) == once


def test_grids_of_a_sport_without_records_are_left_as_they_are():
    handball = page(LAMPERT, BRUMER, sport="כדוריד")
    assert refresh_page(handball, {"כדורגל": FOOTBALL}, STARTS, TODAY) == handball.replace("לנובמבר", "לדצמבר")


@pytest.mark.parametrize("broken", [
    page(BRUMER).replace("}}</div>", "}}\n</div>"),
    page(BRUMER, TURIKA).replace("}}{{שושלת", "}}\n{{שושלת"),
    page(BRUMER.replace("|קשר=תאומים", "|קשר=<ref>{{מקור\n|שם=x\n}}</ref>")),
])
def test_a_page_whose_grids_are_not_plain_tiles_is_refused(broken):
    with pytest.raises(PageStructureError):
        refresh_page(broken, {"כדורגל": FOOTBALL}, STARTS, TODAY)


def test_a_family_that_loses_its_records_is_refused_not_wiped():
    with pytest.raises(PageStructureError):
        refresh_page(page(BRUMER), {"כדורגל": {"מנחם מרימוביץ'": FOOTBALL["מנחם מרימוביץ'"]}}, STARTS, TODAY)
