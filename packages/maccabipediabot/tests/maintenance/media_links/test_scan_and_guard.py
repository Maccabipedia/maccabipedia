from dataclasses import replace

from maccabipediabot.maintenance.media_links import find_broken_media_links as fbml
from maccabipediabot.maintenance.media_links import wiki_api
from maccabipediabot.maintenance.media_links.find_broken_media_links import follow_moves
from maccabipediabot.maintenance.media_links.guard import decide, file_dates, teams
from maccabipediabot.maintenance.media_links.scan import (
    CATEGORIES_ONLY,
    GALLERY_BROKEN,
    MALFORMED,
    MISSING,
    REDIRECT,
    classify,
    collect_tags,
)
from maccabipediabot.maintenance.media_links.wiki_api import Resolution

LIBO_OLD = "משחק:30-08-1980 מכבי תל אביב נגד בני יהודה - ידידות"
LIBO_NEW = "משחק:30-08-1980 מכבי תל אביב נגד בני יהודה - גביע לייבו"
LIBO_FILE = "קובץ:ידיעות 31-08-1980 סיקור משחק גביע לייבו בני יהודה (נ) (30-08-1980).jpg"
OK = "משחק:06-09-1980 בני יהודה נגד מכבי תל אביב - ליגה לאומית"
TYPO = "כדורעף:28-03-1931 מכבי תל אביב נגד הפועל שער העמקים - הליגה הלאומית"


def _press(game: str) -> str:
    return f"{{{{תיוג עיתונים\n|שם עיתון=ידיעות אחרונות\n|שיוך משחק={game}\n}}}}"


def _find(pages, resolutions):
    return classify(collect_tags(pages), resolutions)


def test_classify_redirect_missing_malformed_and_ok():
    spaced_ok = OK.replace(":", ": ", 1)
    pages = [
        (LIBO_FILE, _press(LIBO_OLD)),
        ("קובץ:טבלה לאחר משחק כדורעף 28-03-1981.jpg", f"{{{{תיוג עיתוני כדורעף|שיוך משחק={TYPO}}}}}"),
        ("קובץ:ok.jpg", _press(OK)),
        ("קובץ:spaced.jpg", _press(spaced_ok)),
    ]
    resolutions = {
        LIBO_OLD: Resolution(exists=True, redirect_to=LIBO_NEW, fragment=False),
        TYPO: Resolution(exists=False, redirect_to=None, fragment=False),
        OK: Resolution(exists=True, redirect_to=None, fragment=False),
    }
    found = {f.file: f for f in _find(pages, resolutions)}
    assert set(found) == {LIBO_FILE, "קובץ:טבלה לאחר משחק כדורעף 28-03-1981.jpg", "קובץ:spaced.jpg"}
    assert (found[LIBO_FILE].kind, found[LIBO_FILE].target, found[LIBO_FILE].severity) == \
        (REDIRECT, LIBO_NEW, GALLERY_BROKEN)
    assert found["קובץ:טבלה לאחר משחק כדורעף 28-03-1981.jpg"].kind == MISSING
    assert (found["קובץ:spaced.jpg"].kind, found["קובץ:spaced.jpg"].target) == (MALFORMED, OK)


def test_spaced_basketball_press_is_tolerated_but_other_forms_are_not():
    title = "כדורסל:01-04-1955 הפועל משמר העמק נגד מכבי תל אביב - הליגה הארצית"
    spaced = title.replace(":", ": ", 1)
    underscored = title.replace(" ", "_")
    pages = [
        ("קובץ:bb-press.jpg", f"{{{{תיוג עיתוני כדורסל|שיוך משחק={spaced}}}}}"),
        ("קובץ:bb-press-underscore.jpg", f"{{{{תיוג עיתוני כדורסל|שיוך משחק={underscored}}}}}"),
        ("קובץ:bb-ticket.jpg", f"{{{{תיוג כרטיס משחק כדורסל|משחק={spaced}}}}}"),
    ]
    vb_title = "כדורעף:30-01-1981 מכבי תל אביב נגד הפועל סער עברון - הליגה הלאומית"
    pages.append(("קובץ:vb-press.jpg", f"{{{{תיוג עיתוני כדורעף|שיוך משחק={vb_title.replace(':', ': ', 1)}}}}}"))
    resolutions = {title: Resolution(True, None, False), vb_title: Resolution(True, None, False)}
    found = {f.file for f in _find(pages, resolutions)}
    # Volleyball press keeps the space in its lookup, so a spaced value breaks it.
    assert found == {"קובץ:bb-press-underscore.jpg", "קובץ:bb-ticket.jpg", "קובץ:vb-press.jpg"}


def test_redirect_to_a_section_has_no_target():
    pages = [(LIBO_FILE, _press(LIBO_OLD))]
    found = _find(pages, {LIBO_OLD: Resolution(exists=True, redirect_to=LIBO_NEW, fragment=True)})
    assert found[0].target is None


def test_severity_by_sport_and_template():
    old = "כדורעף:30-01-1980 מכבי תל אביב נגד הפועל סער עברון - הליגה הלאומית"
    new = "כדורעף:30-01-1981 מכבי תל אביב נגד הפועל סער עברון - הליגה הלאומית"
    same_date_old = "כדורעף:18-02-2009 מכבי תל אביב נגד הפועל מטה אשר- גביע המדינה"
    same_date_new = "כדורעף:18-02-2009 מכבי תל אביב נגד הפועל מטה אשר - גביע המדינה"
    poster_old = 'משחק:25-10-1930 מכבי תל אביב נגד הפועל ת"א - הליגה הארצית'
    pages = [
        ("קובץ:a.jpg", f"{{{{תיוג עיתוני כדורעף|שיוך משחק={old}}}}}"),
        ("קובץ:b.jpg", f"{{{{תיוג עיתוני כדורעף|שיוך משחק={same_date_old}}}}}"),
        ("קובץ:c.jpg", f"{{{{תיוג כרזת כדורגל|משחק={poster_old}}}}}"),
    ]
    resolutions = {
        old: Resolution(True, new, False),
        same_date_old: Resolution(True, same_date_new, False),
        poster_old: Resolution(True, 'משחק:25-10-1930 הפועל ת"א נגד מכבי תל אביב - הליגה הארצית', False),
    }
    found = {f.file: f.severity for f in _find(pages, resolutions)}
    assert found == {"קובץ:a.jpg": GALLERY_BROKEN, "קובץ:b.jpg": CATEGORIES_ONLY, "קובץ:c.jpg": CATEGORIES_ONLY}


def _redirect(file: str, old: str, new: str):
    return _find([(file, _press(old))], {old: Resolution(True, new, False)})[0]


def test_guard_passes_a_competition_rename():
    assert decide(_redirect(LIBO_FILE, LIBO_OLD, LIBO_NEW), moved_to=[LIBO_NEW], target_rows=1).auto


def test_guard_passes_a_home_away_swap():
    old = "משחק:06-05-1961 צ'לסי נגד מכבי תל אביב - ידידות"
    new = "משחק:06-05-1961 מכבי תל אביב נגד צ'לסי - ידידות"
    assert decide(_redirect("קובץ:x.jpg", old, new), moved_to=[new], target_rows=1).auto


def test_guard_refuses_a_hand_made_redirect():
    decision = decide(_redirect(LIBO_FILE, LIBO_OLD, LIBO_NEW), moved_to=[], target_rows=1)
    assert not decision.auto and "hand-made" in decision.reason


def test_guard_refuses_other_teams_and_bad_row_counts():
    old = "משחק:18-07-1993 מכבי תל אביב נגד לייפציג - גביע האינטרטוטו"
    new = "משחק:18-07-1993 מכבי תל אביב נגד לוקומוטיב לייפציג - גביע האינטרטוטו"
    assert not decide(_redirect("קובץ:x.jpg", old, new), moved_to=[new], target_rows=1).auto
    assert not decide(_redirect(LIBO_FILE, LIBO_OLD, LIBO_NEW), moved_to=[LIBO_NEW], target_rows=2).auto


def test_guard_date_change_needs_the_file_name_to_agree():
    old = "משחק:06-03-1954 מכבי תל אביב נגד הפועל בלפוריה - ליגה לאומית"
    new = "משחק:13-03-1954 מכבי תל אביב נגד הפועל בלפוריה - ליגה לאומית"
    agrees = "קובץ:חרות 14-03-1954 סיקור משחק ליגה הפועל בלפוריה (ב) (13.03.1954).jpg"
    disagrees = "קובץ:חרות 07-03-1954 סיקור משחק ליגה הפועל בלפוריה (ב) (06.03.1954).jpg"
    assert decide(_redirect(agrees, old, new), moved_to=[new], target_rows=1).auto
    assert not decide(_redirect(disagrees, old, new), moved_to=[new], target_rows=1).auto


def test_guard_refuses_a_file_named_for_the_sibling_leg():
    old = "משחק:18-08-2016 מכבי תל אביב נגד חיידוק ספליט - מוקדמות הליגה האירופית"
    new = "משחק:18-08-2016 מכבי תל אביב נגד חיידוק ספליט - הליגה האירופית"
    programme = "קובץ:תוכניית משחק 25-08-2016.jpg"
    decision = decide(_redirect(programme, old, new), moved_to=[new], target_rows=1)
    assert not decision.auto and "25-08-2016" in decision.reason


def test_guard_refuses_when_the_move_log_leads_elsewhere():
    decision = decide(_redirect(LIBO_FILE, LIBO_OLD, LIBO_NEW), moved_to=["משחק:אחר"], target_rows=1)
    assert not decision.auto and "leads elsewhere" in decision.reason


def test_guard_refuses_missing_and_passes_malformed():
    typo = _find([("קובץ:t.jpg", f"{{{{תיוג עיתוני כדורעף|שיוך משחק={TYPO}}}}}")],
                 {TYPO: Resolution(False, None, False)})[0]
    assert not decide(typo, moved_to=[], target_rows=0).auto
    spaced = _find([("קובץ:s.jpg", _press(OK.replace(":", ": ", 1)))], {OK: Resolution(True, None, False)})[0]
    assert decide(spaced, moved_to=[], target_rows=1).auto


def test_guard_judges_a_renamed_page_with_a_deleted_redirect_like_a_redirect():
    old = "משחק:30-08-1980 מכבי תל אביב נגד בני יהודה - ידידות"
    missing = _find([(LIBO_FILE, _press(old))], {old: Resolution(False, None, False)})[0]
    assert missing.kind == MISSING
    renamed = replace(missing, target=LIBO_NEW)
    assert decide(renamed, moved_to=[LIBO_NEW], target_rows=1).auto
    # An opponent rename still goes to a person, now with the target to check.
    ticket_old = "כדורסל:16-01-1997 מכבי תל אביב נגד ולוניה - פיבא יורוליג"
    ticket_new = "כדורסל:16-01-1997 מכבי תל אביב נגד שרלרואה - פיבא יורוליג"
    ticket = _find([("קובץ:כרטיס משחק כדורסל 16-01-1997.jpg",
                     f"{{{{תיוג כרטיס משחק כדורסל|משחק={ticket_old}}}}}")],
                   {ticket_old: Resolution(False, None, False)})[0]
    decision = decide(replace(ticket, target=ticket_new), moved_to=[ticket_new], target_rows=1)
    assert not decision.auto and "teams differ" in decision.reason


def test_follow_moves_walks_the_log_to_a_live_page():
    a, b, c = "כדורסל:A", "כדורסל:B", "כדורסל:C"
    log = {a: [b], b: [c]}
    alive = {c: Resolution(True, None, False)}
    assert follow_moves(a, log.get, lambda t: {t[0]: alive.get(t[0], Resolution(False, None, False))}) == ([b, c], c)
    assert follow_moves(c, log.get, alive.get) == ([], None)  # never moved: a real typo
    gone = {b: Resolution(False, None, False)}
    assert follow_moves(a, {a: [b]}.get, lambda t: {t[0]: gone[t[0]]}) == ([b], None)  # trail ends at a deleted page
    loop = {a: [b], b: [a]}  # moved back and forth: stop at the start, judge the last hop
    assert follow_moves(a, loop.get, lambda t: {t[0]: Resolution(t[0] == b, None, False)}) == ([b], b)


def test_with_verdict_retargets_a_page_moved_without_a_redirect(monkeypatch):
    ticket_old = "כדורסל:16-01-1997 מכבי תל אביב נגד שרלרואה - פיבא יורוליג"
    ticket_new = "כדורסל:16-01-1997 מכבי תל אביב נגד שרלרואה - יורוליג"
    hop2 = "כדורסל:16-01-1997 מכבי תל אביב נגד שרלרואה - הליגה האירופית"
    log = {ticket_old: [ticket_new]}
    monkeypatch.setattr(wiki_api, "moved_from", lambda t: log.get(t, []))
    monkeypatch.setattr(wiki_api, "resolve_titles", lambda ts: {t: Resolution(True, None, False) for t in ts})
    monkeypatch.setattr(wiki_api, "games_rows", lambda t: 1)
    finding = _find([("קובץ:כרטיס משחק כדורסל 16-01-1997.jpg",
                      f"{{{{תיוג כרטיס משחק כדורסל|משחק={ticket_old}}}}}")],
                    {ticket_old: Resolution(False, None, False)})[0]
    verdict = fbml.with_verdict(finding, {})
    assert verdict["target"] == ticket_new and verdict["auto"], verdict
    # A chain (moved twice) goes to a person, as it would for a redirect.
    log[ticket_new] = [hop2]
    verdict = fbml.with_verdict(finding, {})
    assert verdict["target"] == hop2 and not verdict["auto"] and "leads elsewhere" in verdict["reason"]
    # Severity is recomputed with the target: a basketball press tag on the same date only loses categories.
    press = _find([("קובץ:p.jpg", f"{{{{תיוג עיתוני כדורסל|שיוך משחק={ticket_old}}}}}")],
                  {ticket_old: Resolution(False, None, False)})[0]
    del log[ticket_new]
    assert press.severity == GALLERY_BROKEN
    assert fbml.with_verdict(press, {})["severity"] == CATEGORIES_ONLY


def test_helpers():
    assert teams(LIBO_OLD) == frozenset({"מכבי תל אביב", "בני יהודה"})
    assert teams("כדורעף:13-11-2007 מכבי תל אביב נגד הפועל מטה אשר- ליגת העל") == \
        frozenset({"מכבי תל אביב", "הפועל מטה אשר"})
    assert file_dates(LIBO_FILE) == {"31-08-1980", "30-08-1980"}
