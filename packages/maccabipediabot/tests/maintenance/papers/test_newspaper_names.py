from datetime import date

import pytest

from maccabipediabot.maintenance.papers.newspaper_names import (
    NewspaperClip, NewspaperClipError, NoGameClip, TableRound, check_cap, counted_for_cap, game_opponents, game_page_title,
)
from maccabipediabot.maintenance.tickets.ticket_names import Sport

RED_STAR = dict(
    paper="ידיעות אחרונות", publish_date=date(1998, 10, 30), classification="סיקור משחק",
    sport=Sport.BASKETBALL, opponent="הכוכב האדום בלגרד", game_date=date(1998, 10, 29),
    game_page="כדורסל:29-10-1998 הכוכב האדום בלגרד נגד מכבי תל אביב - פיבא יורוליג",
)


def clip(**changes):
    return NewspaperClip(**{**RED_STAR, **changes})


def test_file_name_is_built_from_the_params():
    assert clip().file_name == "ידיעות אחרונות 30-10-1998 סיקור משחק כדורסל הכוכב האדום בלגרד (29.10.1998).jpg"


def test_football_name_has_no_sport_competition_or_venue():
    friendly = clip(paper="חדשות הספורט", publish_date=date(1958, 3, 5), sport=Sport.FOOTBALL,
                    opponent="IFK גטבורג", game_date=date(1958, 3, 4),
                    game_page="משחק:04-03-1958 מכבי תל אביב נגד IFK גטבורג - ידידות")
    assert friendly.file_name == "חדשות הספורט 05-03-1958 סיקור משחק IFK גטבורג (04.03.1958).jpg"


def test_second_piece_gets_its_description_after_the_game_date():
    assert clip(description="תגובות קטש").file_name.endswith("(29.10.1998) תגובות קטש.jpg")


def test_page_text_uses_the_sports_template_and_exact_game_page():
    assert clip().page_text == (
        "{{תיוג עיתוני כדורסל\n|שם עיתון=ידיעות אחרונות\n|תאריך פרסום=30-10-1998\n"
        "|סיווג=סיקור משחק\n|שיוך משחק=" + RED_STAR["game_page"] + "\n}}")


@pytest.mark.parametrize("description", ["(2)", "2", "עיתון2", "עמוד 68", "reactions"])
def test_numbered_or_non_hebrew_description_is_refused(description):
    with pytest.raises(NewspaperClipError):
        clip(description=description)


@pytest.mark.parametrize("changes", [
    {"paper": "ידיעות אחרונת"},                       # typo of a known paper
    {"classification": "תגובות"},                      # not a template value
    {"opponent": 'צסק"א מוסקבה'},                      # quote mark in a file name
    {"opponent": "הכוכב האדום"},                       # only part of the name in the title
    {"publish_date": date(1998, 12, 30)},              # report two months after the game
    {"classification": "לקראת משחק"},                  # preview published after the game
    {"game_date": date(1998, 10, 28)},                 # game page is on another date
    {"game_page": "משחק:29-10-1998 הכוכב האדום בלגרד נגד מכבי תל אביב"},  # football prefix
])
def test_broken_params_are_refused(changes):
    with pytest.raises(NewspaperClipError):
        clip(**changes)


@pytest.mark.parametrize("classification", ["סיקור משחק", "רגע ממשחק"])
def test_pendel_may_print_a_game_long_after_it(classification):
    late = clip(paper="פנדל", publish_date=date(2001, 4, 1), classification=classification)
    assert late.file_name.startswith(f"פנדל 01-04-2001 {classification}")


@pytest.mark.parametrize("changes", [
    {"publish_date": date(1998, 10, 28)},                                        # before the game
    {"publish_date": date(1998, 12, 30), "classification": "לקראת משחק"},        # late preview
])
def test_pendel_keeps_the_other_date_limits(changes):
    with pytest.raises(NewspaperClipError, match="days"):
        clip(paper="פנדל", **changes)


def test_quoted_team_is_written_without_quotes():
    assert game_opponents('משחק:17-02-2003 בית"ר ירושלים נגד מכבי תל אביב - ליגת העל') == {"ביתר ירושלים"}


@pytest.mark.parametrize("title, opponent", [
    ("כדורעף:13-11-1976 סט. מור נגד מכבי תל אביב - ליגת האלופות", "סט. מור"),
    ("כדורעף:20-10-2010 בודנס נגד מכבי תל אביב- CEV CUP", "בודנס"),
    ("כדורעף:01-02-1980 מכבי תל-אביב נגד הפועל כפר סבא", "הפועל כפר סבא"),
])
def test_unusual_titles_still_give_the_opponent(title, opponent):
    assert game_opponents(title) == {opponent}


def test_html_escaped_title_is_refused():
    with pytest.raises(NewspaperClipError, match="escaped"):
        clip(game_page="כדורסל:29-10-1998 הכוכב &quot;האדום&quot; בלגרד נגד מכבי תל אביב - פיבא יורוליג")


def test_cargo_title_is_unescaped():
    assert game_page_title("משחק:17-02-2003 בית&quot;ר ירושלים נגד מכבי תל אביב") == \
        'משחק:17-02-2003 בית"ר ירושלים נגד מכבי תל אביב'


def test_too_long_file_name_is_refused():
    with pytest.raises(NewspaperClipError, match="bytes"):
        clip(description=" ".join(["תגובות"] * 20))


def test_cup_and_football_tables_are_refused():
    with pytest.raises(NewspaperClipError, match="league tables only"):
        clip(classification="טבלת גביע")
    with pytest.raises(NewspaperClipError, match="table round"):
        clip(classification="טבלת ליגה", sport=Sport.FOOTBALL, opponent="IFK גטבורג",
             game_page="משחק:29-10-1998 מכבי תל אביב נגד IFK גטבורג - ידידות")


FOOTBALL_TABLE = dict(
    paper="The Palestine Post", publish_date=date(1948, 3, 17), classification="טבלת ליגה",
    sport=Sport.FOOTBALL, opponent="הפועל פתח תקווה", game_date=date(1948, 3, 13),
    game_page="משחק:13-03-1948 מכבי תל אביב נגד הפועל פתח תקווה - ליגת החירום",
)


@pytest.mark.parametrize("sport, competition, stage, season, name", [
    (Sport.FOOTBALL, "ליגת החירום", "מחזור 1", "1947/48", "טבלת ליגת החירום לאחר מחזור 1 עונת 1947-48 (כדורגל).jpg"),
    (Sport.FOOTBALL, "גביע הטוטו", "שלב הבתים - מחזור 6", "2004/05",
     "טבלת גביע הטוטו לאחר שלב הבתים - מחזור 6 עונת 2004-05 (כדורגל).jpg"),
    (Sport.BASKETBALL, "הליגה הלאומית", "מחזור 26", "1967/68", "טבלת הליגה הלאומית לאחר מחזור 26 עונת 1967-68 (כדורסל).jpg"),
    (Sport.BASKETBALL, "הליגה הלאומית", "מחזור 22", "1960", "טבלת הליגה הלאומית לאחר מחזור 22 עונת 1960 (כדורסל).jpg"),
    (Sport.BASKETBALL, "גביע קוראץ'", "שלב הבתים - מחזור 6", "1993/94",
     "טבלת גביע קוראץ' לאחר שלב הבתים - מחזור 6 עונת 1993-94 (כדורסל).jpg"),
    (Sport.VOLLEYBALL, "ליגת העל", "בית עליון מחזור 3", "2009/10",
     "טבלת ליגת העל לאחר בית עליון מחזור 3 עונת 2009-10 (כדורעף).jpg"),
])
def test_a_table_is_named_the_same_way_in_every_sport(sport, competition, stage, season, name):
    """The game templates build this exact name; another one is a table no page shows."""
    assert TableRound(competition, stage, season).file_name(sport) == name


@pytest.mark.parametrize("competition, stage, season", [
    ("", "מחזור 1", "1953/54"), ("ליגה לאומית", "", "1953/54"), ("ליגה לאומית", "מחזור 1", ""),
    ("ליגה לאומית", "מחזור 1", "53/54"), ('ליגה "א"', "מחזור 1", "1953/54"),
    ("גביע הטוטו", "רבע גמר - משחק 2", "2016/17"), ("גביע הטוטו", "חצי גמר", "2016/17"),
    ("גביע הטוטו", "שלב הבתים", "2016/17"),
])
def test_a_table_the_game_page_cannot_name_is_refused(competition, stage, season):
    with pytest.raises(NewspaperClipError):
        TableRound(competition, stage, season)


def test_a_table_links_its_game_and_is_outside_the_cap():
    table_clip = NewspaperClip(**FOOTBALL_TABLE, table_round=TableRound("ליגת החירום", "מחזור 1", "1947/48"))
    assert "|סיווג=טבלת ליגה\n|שיוך משחק=משחק:13-03-1948" in table_clip.page_text
    assert counted_for_cap(table_clip, ["קובץ:דבר 14-03-1948 סיקור משחק א (13.03.1948).jpg"]) == []


@pytest.mark.parametrize("sport_clip", [FOOTBALL_TABLE, dict(classification="טבלת ליגה")])
def test_a_table_needs_its_round(sport_clip):
    with pytest.raises(NewspaperClipError, match="table round"):
        clip(**sport_clip)


def test_a_report_takes_no_table_round_and_its_cap_skips_tables():
    report = {**FOOTBALL_TABLE, "classification": "סיקור משחק"}
    with pytest.raises(NewspaperClipError, match="table round"):
        NewspaperClip(**report, table_round=TableRound("ליגה לאומית", "מחזור 1", "1953/54"))
    linked = ["קובץ:דבר 14-03-1948 סיקור משחק א (13.03.1948).jpg", "קובץ:טבלת ליגה לאומית לאחר מחזור 1 עונת 1953-54 (כדורגל).jpg"]
    assert counted_for_cap(NewspaperClip(**report), linked) == linked[:1]


HOLON_TABLE = dict(
    paper="ידיעות אחרונות", publish_date=date(1990, 10, 17), classification="טבלת ליגה",
    sport=Sport.VOLLEYBALL, opponent="אליצור חולון", game_date=date(1990, 10, 16),
    game_page="כדורעף:16-10-1990 מכבי תל אביב נגד אליצור חולון - הליגה הלאומית",
    table_round=TableRound("הליגה הלאומית", "מחזור 1", "1990/91"),
)


def table(**changes):
    return NewspaperClip(**{**HOLON_TABLE, **changes})


@pytest.mark.parametrize("published, ok", [(16, False), (17, True), (23, True), (24, False)])
def test_table_runs_one_to_seven_days_after_the_game(published, ok):
    if ok:
        table(publish_date=date(1990, 10, published))
        return
    with pytest.raises(NewspaperClipError, match="1-7 days"):
        table(publish_date=date(1990, 10, published))


def test_a_late_table_is_refused_in_pendel_too():
    with pytest.raises(NewspaperClipError, match="1-7 days"):
        table(paper="פנדל", publish_date=date(1990, 10, 24))


def test_a_final_table_may_be_printed_late_but_never_before_the_next_day():
    late = table(publish_date=date(1991, 11, 6), final_table_because="all clubs played 22")
    assert late.file_name == table().file_name
    with pytest.raises(NewspaperClipError, match="1-7 days"):
        table(publish_date=date(1990, 10, 16), final_table_because="all clubs played 22")


def test_only_a_table_can_be_final():
    with pytest.raises(NewspaperClipError, match="only a league table"):
        clip(final_table_because="all clubs played 22")


def test_a_clip_the_press_gallery_would_hide_is_refused():
    with pytest.raises(NewspaperClipError, match="press galleries"):
        clip(description="ניתוח טבלת הליגה")


def test_table_takes_no_description():
    with pytest.raises(NewspaperClipError, match="drop --description"):
        table(description="טבלה שנייה")


def test_cap_skips_tables_and_never_caps_a_table():
    linked = ["קובץ:א.jpg", "קובץ:טבלה לאחר משחק כדורעף 16-10-1990.jpg",
              "קובץ:טבלת הליגה הלאומית לאחר מחזור 3 עונת 1960 (כדורסל).jpg"]
    assert counted_for_cap(clip(), linked) == ["קובץ:א.jpg"]
    assert counted_for_cap(table(), ["קובץ:א.jpg", "קובץ:ב.jpg", "קובץ:ג.jpg"]) == []


def test_foreign_press_has_its_own_cap_outside_the_tier():
    swiss = "קובץ:Die Tat 31-07-1978 סיקור משחק פ.צ. ציריך (29.07.1978).jpg"
    linked = [f"קובץ:{n}.jpg" for n in range(11)] + [swiss]
    assert counted_for_cap(clip(paper="Thuner Tagblatt"), linked) == [swiss]
    assert swiss not in counted_for_cap(clip(), linked)
    check_cap([swiss] * 5, 1, "regular", foreign=True)
    with pytest.raises(NewspaperClipError, match="opponent's press takes up to 6"):
        check_cap([swiss] * 6, 1, "regular", foreign=True)


def test_slash_in_a_team_name_is_written_as_a_dash():
    assert game_opponents("כדורעף:01-03-1990 הפועל מטה אשר/עכו נגד מכבי תל אביב - ליגה") == {"הפועל מטה אשר-עכו"}


@pytest.mark.parametrize("description", ["תגובות~~~", "תגובות\tהמאמן", "תגובות‏המאמן", "תגובות המאמן"])
def test_invisible_or_wiki_special_characters_are_refused(description):
    with pytest.raises(NewspaperClipError):
        clip(description=description)


@pytest.mark.parametrize("tier, cap", [("regular", 3), ("iconic", 6), ("legendary", 9), ("old-international", 10)])
def test_cap_counts_existing_files_by_tier(tier, cap):
    check_cap([f"קובץ:{n}.jpg" for n in range(cap - 1)], 1, tier)
    with pytest.raises(NewspaperClipError, match=f"up to {cap}"):
        check_cap([f"קובץ:{n}.jpg" for n in range(cap)], 1, tier)


SHIMON = dict(paper="חדשות הספורט", publish_date=date(1961, 6, 26), sport=Sport.FOOTBALL,
              description="קבוצת הילדים מכבי שמעון זוכה בתואר המשולש", about_page='מכבי "שמעון"')


def no_game(**changes):
    return NoGameClip(**{**SHIMON, **changes})


def test_no_game_clip_is_named_by_paper_date_and_description():
    assert no_game().file_name == "חדשות הספורט 26-06-1961 אחר קבוצת הילדים מכבי שמעון זוכה בתואר המשולש.jpg"


def test_no_game_page_uses_the_template_opt_out_and_links_its_subject():
    assert no_game().page_text == (
        "{{תיוג עיתונים\n|שם עיתון=חדשות הספורט\n|תאריך פרסום=26-06-1961\n|סיווג=אחר\n|ללא משחק=כן\n}}\n"
        'נושא: [[מכבי "שמעון"]]')
    assert "שיוך משחק" not in no_game().page_text and "[[קטגוריה:" not in no_game().page_text


@pytest.mark.parametrize("sport", [Sport.BASKETBALL, Sport.VOLLEYBALL])
def test_no_game_clip_waits_for_the_other_templates(sport):
    with pytest.raises(NewspaperClipError, match="has no 'ללא משחק' parameter yet"):
        no_game(sport=sport)


@pytest.mark.parametrize("changes, message", [
    (dict(classification="סיקור משחק"), "describes a game"),
    (dict(description=""), "named by its --description"),
    (dict(description="2"), "is a number"),
    (dict(description='מכבי "שמעון"'), "can't hold"),
    (dict(about_page='[[מכבי "שמעון"]]'), "plain title"),
    (dict(paper="ידיעות אחרונת"), "unknown paper"),
])
def test_no_game_clip_refuses_bad_params(changes, message):
    with pytest.raises(NewspaperClipError, match=message):
        no_game(**changes)


@pytest.mark.parametrize("paper", ["l'Unità", "The Glasgow Herald", "Milliyet", "Der Bund", "Neue Zürcher Zeitung"])
def test_new_opponent_papers_count_outside_the_tier_cap(paper):
    foreign = clip(paper=paper).file_name
    linked = [f"קובץ:{n}.jpg" for n in range(11)] + [f"קובץ:{foreign}"]
    assert counted_for_cap(clip(paper=paper), linked) == [f"קובץ:{foreign}"]


def test_a_lowercase_paper_is_named_and_counted_as_the_wiki_stores_it():
    unita = clip(paper="l'Unità")
    assert unita.file_name.startswith("L'Unità ")
    from_wiki = f"קובץ:L'Unità 30-08-1954 סיקור משחק לאציו (29.08.1954).jpg"
    linked = [f"קובץ:{n}.jpg" for n in range(11)] + [from_wiki]
    assert counted_for_cap(unita, linked) == [from_wiki]
    assert from_wiki not in counted_for_cap(clip(), linked)
