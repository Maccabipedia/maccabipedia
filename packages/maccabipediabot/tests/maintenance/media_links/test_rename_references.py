import pytest

from maccabipediabot.maintenance.media_links.move_game_page import REDIRECT_RE, Move, parse_moves
from maccabipediabot.maintenance.media_links.tags import opponent_of, relink, replace_opponent, rewrite_references

OLD = "משחק:09-02-2025 הפועל קרית שמונה נגד מכבי תל אביב - ליגת העל"
NEW = "משחק:09-02-2025 עירוני קריית שמונה נגד מכבי תל אביב - ליגת העל"
SPACED = "משחק: 09-02-2025 הפועל קרית שמונה נגד מכבי תל אביב - ליגת העל"
SPELLING = "משחק:09-02-2025 הפועל קריית שמונה נגד מכבי תל אביב - ליגת העל"
OTHER = "משחק:03-02-2025 מכבי תל אביב נגד בית\"ר ירושלים - ליגת העל"

GAME_PAGE = """{{קטלוג משחקים
|תאריך המשחק=09-02-2025
|שם יריבה=הפועל קרית שמונה
|קבוצה1=הפועל קרית שמונה
|קבוצה2=מכבי תל אביב
|אצטדיון=אצטדיון עירוני קריית שמונה
|סיכום משחק=ניצחון ב[[%s|קרית שמונה]] אחרי ההפסד ב[[%s]].
}}""" % (OLD, OTHER)


def test_relink_keeps_label_and_leaves_other_links():
    text, count = relink(GAME_PAGE, {OLD}, NEW)
    assert count == 1
    assert f"[[{NEW}|קרית שמונה]]" in text
    assert f"[[{OTHER}]]" in text


def test_relink_follows_aliases_and_fixes_redirect_pages():
    text, count = relink(f"#הפניה [[{SPACED}]]", {OLD, SPACED, SPELLING}, NEW)
    assert (text, count) == (f"#הפניה [[{NEW}]]", 1)
    text, count = relink(f"ראו [[{SPELLING}|כאן]] ו[[{OLD.replace(' ', '_')}]]", {OLD, SPELLING}, NEW)
    assert count == 2
    assert text == f"ראו [[{NEW}|כאן]] ו[[{NEW}]]"


@pytest.mark.parametrize("before, after", [
    (f"[[:{OLD}]]", f"[[:{NEW}]]"),
    (f"[[{OLD}#שערים|השערים]]", f"[[{NEW}#שערים|השערים]]"),
    (f"#הפניה [[{OLD}#שערים]]", f"#הפניה [[{NEW}#שערים]]"),
    (f"[[קובץ:א.jpg|ממוזער|ראו [[{OLD}|המשחק]]]]", f"[[קובץ:א.jpg|ממוזער|ראו [[{NEW}|המשחק]]]]"),
    (f"[[{OLD}|ניצחון [2:1]]]", f"[[{NEW}|ניצחון [2:1]]]"),
    (f"[[{OLD}|ראו [http://x.co y]]]", f"[[{NEW}|ראו [http://x.co y]]]"),
])
def test_relink_keeps_colon_anchor_and_finds_links_in_captions(before, after):
    assert relink(before, {OLD}, NEW) == (after, 1)


def test_unnormalised_alias_still_matches():
    spaced_spelling = "משחק: 09-02-2025 הפועל קריית שמונה נגד מכבי תל אביב - ליגת העל"
    assert relink(f"[[{SPELLING}]]", {spaced_spelling}, NEW) == (f"[[{NEW}]]", 1)


def test_relink_leaves_the_new_title_alone():
    assert relink(f"[[{NEW}]]", {OLD}, NEW) == (f"[[{NEW}]]", 0)


def test_rewrite_references_covers_tags_and_links():
    page = f"{{{{עיתון|שיוך משחק={SPACED}}}}}\nראו [[{OLD}]]\n|משחק1=[[{OLD}|הקודם]]"
    text, count = rewrite_references(page, {OLD, SPACED}, NEW, keep_links=True)
    assert count == 3
    assert text == f"{{{{עיתון|שיוך משחק={NEW}}}}}\nראו [[{NEW}]]\n|משחק1=[[{NEW}|הקודם]]"


def test_media_tag_in_brackets_becomes_bare():
    text, count = rewrite_references(f"|שיוך משחק=[[{OLD}]]\n", {OLD}, NEW, keep_links=False)
    assert (text, count) == (f"|שיוך משחק={NEW}\n", 1)


def test_opponent_fields_change_and_the_stadium_does_not():
    assert opponent_of(GAME_PAGE) == "הפועל קרית שמונה"
    text, count = replace_opponent(GAME_PAGE, "הפועל קרית שמונה", "עירוני קריית שמונה")
    assert count == 2
    assert "|שם יריבה=עירוני קריית שמונה\n|קבוצה1=עירוני קריית שמונה\n|קבוצה2=מכבי תל אביב" in text
    assert "|אצטדיון=אצטדיון עירוני קריית שמונה" in text
    assert "ניצחון ב[[" in text  # prose untouched


def test_opponent_of_missing():
    assert opponent_of("{{קטלוג משחקים|שם יריבה=x}}") is None  # one-line pages are refused, not guessed


def test_parse_moves_with_opponent():
    assert parse_moves(f"{OLD}\t{NEW}\tשם היריבה\tעירוני קריית שמונה") == [
        Move(OLD, NEW, "שם היריבה", "עירוני קריית שמונה")]
    with pytest.raises(ValueError):
        parse_moves(f"{OLD}\t{NEW}\tשם היריבה\tמכבי חיפה")  # the new title does not name it


@pytest.mark.parametrize("text, target", [
    (f"#הפניה [[{OLD}]]", OLD),
    (f"#REDIRECT [[{OLD}#שערים]]", OLD),
    (f"#redirect[[{OLD}|x]]", OLD),
])
def test_redirect_re(text, target):
    assert REDIRECT_RE.match(text).group(1) == target
