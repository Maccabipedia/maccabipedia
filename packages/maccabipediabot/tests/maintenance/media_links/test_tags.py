from maccabipediabot.maintenance.media_links.tags import (
    find_game_tags,
    game_date,
    normalise_title,
    retag,
)

OLD = "משחק:30-08-1980 מכבי תל אביב נגד בני יהודה - ידידות"
NEW = "משחק:30-08-1980 מכבי תל אביב נגד בני יהודה - גביע לייבו"
PRESS = (
    "{{תיוג עיתונים\n|שם עיתון=ידיעות אחרונות\n|תאריך פרסום=31-08-1980\n|סיווג=סיקור משחק\n"
    f"|שיוך משחק={OLD}\n}}}}\nכתבה על {OLD} בעיתון"
)


def test_finds_press_tag():
    tags = find_game_tags(PRESS)
    assert [(t.param, t.title, t.malformed, t.template) for t in tags] == [("שיוך משחק", OLD, False, "תיוג עיתונים")]


def test_each_tag_gets_its_own_template():
    text = (f"{{{{מידע\n|תיאור=כרזה}}}}\n{{{{תיוג כרזת כדורגל|משחק={OLD}}}}}\n"
            f"{{{{תיוג מדיה ממשחק|משחק={NEW}}}}}")
    assert [t.template for t in find_game_tags(text)] == ["תיוג כרזת כדורגל", "תיוג מדיה ממשחק"]


def test_tag_after_a_closed_inner_template_belongs_to_the_outer_one():
    text = f"{{{{תיוג עיתוני כדורסל|הערה={{{{שם}}}}|שיוך משחק={OLD}}}}}"
    assert [t.template for t in find_game_tags(text)] == ["תיוג עיתוני כדורסל"]


def test_value_on_the_next_line_is_found():
    text = f"{{{{תיוג עיתונים\n|שיוך משחק=\n{OLD}\n}}}}"
    assert [t.title for t in find_game_tags(text)] == [OLD]


def test_retag_of_an_already_right_value_is_not_a_change():
    text = f"{{{{תיוג עיתונים|שיוך משחק={NEW}}}}}"
    assert retag(text, NEW, NEW) == (text, 0)


def test_finds_every_sport_prefix():
    text = ("{{תיוג כרטיס משחק כדורסל|משחק=כדורסל:19-11-1981 מכבי תל אביב נגד גלאטסראיי - גביע אירופה לאלופות}}"
            "{{תיוג עיתוני כדורעף|שיוך משחק=כדורעף:20-12-1975 הפועל המעפיל נגד מכבי תל אביב - הליגה הלאומית}}")
    assert [t.prefix for t in find_game_tags(text)] == ["כדורסל", "כדורעף"]


def test_malformed_forms_normalise_to_the_title():
    spaced = "משחק: 30-08-1980 מכבי תל אביב נגד בני יהודה - ידידות"
    underscored = "משחק:_30-08-1980_מכבי_תל_אביב_נגד_בני_יהודה_-_ידידות"
    linked = f"[[{OLD}|31-08]]"
    marked = "‏" + OLD
    for raw in (spaced, underscored, linked, marked):
        tags = find_game_tags(f"{{{{תיוג מדיה ממשחק|משחק={raw}}}}}")
        assert len(tags) == 1, raw
        assert tags[0].title == OLD, raw
        assert tags[0].malformed, raw


def test_entity_is_unescaped():
    assert normalise_title("משחק:25-10-1930 מכבי תל אביב נגד הפועל ת&quot;א - הליגה הארצית") == \
        'משחק:25-10-1930 מכבי תל אביב נגד הפועל ת"א - הליגה הארצית'


def test_free_text_and_other_params_are_not_tags():
    text = "{{תיוג עיתונים|תאריך פרסום=31-08-1980|שיוך משחק=}}\nמשחק:30-08-1980 בשורה חופשית"
    assert find_game_tags(text) == []


def test_retag_changes_only_the_parameter():
    new_text, count = retag(PRESS, OLD, NEW)
    assert count == 1
    assert f"|שיוך משחק={NEW}\n" in new_text
    assert f"כתבה על {OLD} בעיתון" in new_text  # prose untouched


def test_retag_cleans_a_malformed_value():
    text = "{{תיוג מדיה ממשחק|משחק=משחק: 30-08-1980 מכבי תל אביב נגד בני יהודה - ידידות|סוג=תמונה}}"
    new_text, count = retag(text, OLD, NEW)
    assert count == 1
    assert new_text == f"{{{{תיוג מדיה ממשחק|משחק={NEW}|סוג=תמונה}}}}"


def test_retag_keeps_series_link_and_label():
    text = f"|משחק1=[[{OLD}|3:1]]\n|משחק2=[[משחק:06-09-1980 בני יהודה נגד מכבי תל אביב - ליגה לאומית|0:0]]\n"
    new_text, count = retag(text, OLD, NEW, keep_links=True)
    assert count == 1
    assert f"|משחק1=[[{NEW}|3:1]]\n" in new_text
    assert "|משחק2=[[משחק:06-09-1980 בני יהודה" in new_text


def test_retag_ignores_other_titles():
    text = "{{תיוג עיתונים|שיוך משחק=משחק:06-09-1980 בני יהודה נגד מכבי תל אביב - ליגה לאומית}}"
    assert retag(text, OLD, NEW) == (text, 0)


def test_game_date():
    assert game_date(OLD) == "30-08-1980"
    assert game_date("משחק:ללא תאריך") is None
