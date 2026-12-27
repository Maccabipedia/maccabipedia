"""wiki_apply: what it refuses, the exact text it writes, and that an undo is byte for byte."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from maccabipediabot.maintenance import wiki_apply as tool

GAME = 'משחק:30-01-2005 מכבי תל אביב נגד בית"ר ירושלים - ליגת העל'
TEXT = """{{קטלוג משחקים
|תאריך המשחק=30-01-2005
|תוצאת משחק מכבי=1
|כמות קהל=13,000
|גוף שידור=\x20
| תקציר וידאו=https://www.youtube.com/watch?v=FLsSQB6_vk8\x20
| משחק מלא=
|כתבה1=[https://sports.walla.co.il/item/663074 סיקור המשחק בWalla sport]
|מדים=צהובה בזק
|אירועי שחקנים=
גל ניר::אין-מספר::הרכב-שוער::0::מכבי

,אורן זיתוני::אין-מספר::כרטיס צהוב::0::מכבי

}}
[[קטגוריה:משחקים]]"""
LINK = "[https://web.archive.org/web/2005/http://www.hamaccabi.com/sikor.asp?ID=1261 סיקור המשחק]"


@pytest.fixture(autouse=True)
def known_fields(monkeypatch):
    fields = {"שופט ראשי", "גוף שידור", "כמות קהל", "במאי", *(f"כתבה{n}" for n in range(1, 11))}
    monkeypatch.setattr(tool, "template_fields", lambda template: fields)


CLIP = "מעריב 31-01-2005 סיקור משחק בית\"ר ירושלים (30-01-2005).jpg"
OLD_SCAN = "דבר 12-03-1950 סיקור משחק הפועל תל אביב (11-03-1950).jpg"
WALLA = "https://sports.walla.co.il/item/663074"
# What the wiki has: each file's page text, and the files the game page shows (its imagelinks).
WIKI_FILES = {
    CLIP: f"{{{{תיוג עיתונים|עיתון=מעריב|שיוך משחק={GAME}}}}}",
    OLD_SCAN: "{{תיוג עיתונים|עיתון=דבר|שיוך משחק=משחק:11-03-1950 מכבי תל אביב נגד הפועל תל אביב - ליגה}}",
    "טבלה.jpg": "{{תיוג עיתונים|עיתון=הארץ}}",
}
SHOWN_BY_PAGE = {"טבלה.jpg"}


def fake_file_status(page, files):
    return {f: tool.NOT_UPLOADED if f not in WIKI_FILES
            else tool.SHOWN if f in SHOWN_BY_PAGE or tool.tags_page(WIKI_FILES[f], page)
            else tool.NOT_SHOWN for f in files}


@pytest.fixture(autouse=True)
def wiki_files(monkeypatch):
    monkeypatch.setattr(tool, "file_status", fake_file_status)


BOOK = "ליגת ההתאחדות לכדורגל בתקופת המנדט הבריטי 1930-1948 (ספר), עמ' 162"


def row(**changes):
    data = {"page": GAME, "field": "כמות קהל", "old": "13,000", "new": "12,000", "evidence": "מעריב 31-01-2005",
            "kind": "change-field", "source_url": WALLA, **changes}
    return {k: v for k, v in data.items() if v is not None}


def plan(*rows, text=TEXT, page=GAME):
    return tool.plan_rows(page, text, [tool.parse_row(r) for r in rows])


@pytest.mark.parametrize("changes, reason", [
    ({"evidence": None}, "missing: evidence"),
    ({"evidence": " "}, "empty: evidence"),
    ({"new": ""}, "empty: new"),
    ({"source": "x"}, "unknown: source"),
    ({"new": 12000}, "must be text: new"),
    ({"kind": "newspaper-clip"}, "upload_newspaper"),
    ({"new": "13,000"}, "the same"),
    ({"old": ""}, "needs the current value"),
    ({"kind": "empty-field"}, "empty now"),
    ({"kind": "article-link", "old": "", "field": "כתבה", "new": "https://x.co"}, "needs a כתבה field"),
    ({"kind": "article-link", "old": "", "field": "כמות קהל", "new": LINK}, "needs a כתבה field"),
    ({"kind": "empty-field", "old": "", "field": "כתבה2", "new": LINK}, "is article-link"),
    ({"field": "תוצאת משחק מכבי", "old": "1", "new": "2"}, "owner's call"),
    ({"field": "נקודות מכבי חצי2", "old": "28", "new": "26"}, "owner's call"),
    ({"field": "שעת המשחק", "old": "20:40", "new": "20:45"}, "owner's call"),
    ({"field": "מערכה1 מכבי", "old": "25", "new": "23"}, "owner's call"),
    ({"field": "מערכת זהב יריבה", "old": "15", "new": "13"}, "owner's call"),
    ({"field": "פנדלים", "old": "כן", "new": "לא"}, "owner's call"),
    ({"field": "הארכה", "old": "כן", "new": "לא"}, "owner's call"),
    ({"field": "טכני", "old": "כן", "new": "לא"}, "owner's call"),
    ({"kind": "article-link", "old": "", "field": "כתבה15", "new": LINK}, "only כתבה1 to כתבה10"),
    ({"field": "1", "old": "", "new": "5", "kind": "empty-field"}, "no name"),
    ({"field": "סיכום משחק", "old": "", "new": "טקסט", "kind": "empty-field"}, "owner's call"),
    ({"source_url": None}, "must show this row's source"),
    ({"source_url": " "}, "must show this row's source"),
    ({"source_file": CLIP}, "one source per row"),
    ({"source_url": "maariv 31-01-2005"}, "not a web address"),
    ({"source_url": None, "source_off_page": "the owner said so"}, "<who>, <date>: <why>"),
    ({"source_url": None, "source_off_page": "12-03-1950 ספר"}, "<who>, <date>: <why>"),
    ({"source_url": None, "source_off_page": "2026-12-26: slots full"}, "<who>, <date>: <why>"),
    ({"source_url": None, "source_off_page": "Roee, 2026-12-26:"}, "<who>, <date>: <why>"),
    ({"kind": "article-link", "old": "", "field": "כתבה", "new": LINK}, "its own source"),
    ({"kind": "book-reference", "old": "", "field": "כתבה", "new": BOOK}, "its own source"),
    ({"source_book": BOOK}, "one source per row"),
    ({"source_url": None, "source_book": "ליגת ההתאחדות (ספר)"}, "a book and its page"),
    ({"kind": "book-reference", "old": "", "new": BOOK, "source_url": None}, "needs a כתבה field"),
    *(({"kind": "book-reference", "old": "", "field": "כתבה", "new": bad, "source_url": None}, "a value like")
      for bad in ("ליגת ההתאחדות (ספר)", "(ספר), עמ' 162", "ליגת ההתאחדות (ספר), עמ' 0", LINK,
                  "https://x.co/book (ספר), עמ' 162", "[[ספר]] (ספר), עמ' 162", "//x.co ספר (ספר), עמ' 1",
                  "'''ספר (ספר), עמ' 1", "*ספר (ספר), עמ' 1", "# ספר (ספר), עמ' 1", "ספר __NOTOC__ (ספר), עמ' 1",
                  "ספר (ספר), עמ' 163-162", "ספר (ספר), עמ' 162,")),
])
def test_a_bad_row_is_refused(changes, reason):
    with pytest.raises(tool.Refused, match=reason):
        tool.parse_row(row(**changes))


def test_the_owners_fields_pass_with_an_approval_and_an_empty_kick_off_needs_none():
    tool.parse_row(row(field="תוצאת משחק מכבי", old="1", new="2", approval="Roee, 2026-12-22"))
    tool.parse_row(row(field="שעת המשחק", old="", new="20:40", kind="empty-field"))


def test_only_the_field_changes_and_its_spacing_stays():
    assert plan(row()).new_text == TEXT.replace("13,000", "12,000")
    video = row(field="תקציר וידאו", old="https://www.youtube.com/watch?v=FLsSQB6_vk8", new="https://youtu.be/x")
    assert plan(video).new_text == TEXT.replace("https://www.youtube.com/watch?v=FLsSQB6_vk8 \n", "https://youtu.be/x \n")


@pytest.mark.parametrize("field, before, after", [
    ("גוף שידור", "|גוף שידור= \n", "|גוף שידור=ערוץ 5\n"),
    ("משחק מלא", "| משחק מלא=\n", "| משחק מלא=ערוץ 5\n"),
])
def test_an_empty_field_is_filled_on_its_own_line(field, before, after):
    assert plan(row(field=field, old="", new="ערוץ 5", kind="empty-field")).new_text == TEXT.replace(before, after)


def test_an_absent_field_goes_last_in_the_game_template():
    new = plan(row(field="שופט ראשי", old="", new="מאיר לוי", kind="empty-field")).new_text
    assert new == TEXT.replace("\n}}\n", "\n|שופט ראשי=מאיר לוי\n}}\n")


def article(link=LINK):
    return row(field="כתבה", old="", new=link, kind="article-link", source_url=None)


def test_an_article_takes_a_new_slot_after_the_last_or_the_first_empty_one():
    article = globals()["article"]()
    first = "|כתבה1=[https://sports.walla.co.il/item/663074 סיקור המשחק בWalla sport]\n"
    assert plan(article).new_text == TEXT.replace(first, f"{first}|כתבה2={LINK}\n")
    with_empty = TEXT.replace(first, f"{first}|כתבה2=\n|כתבה3=\n")
    assert plan(article, text=with_empty).new_text == TEXT.replace(first, f"{first}|כתבה2={LINK}\n|כתבה3=\n")
    without_any = TEXT.replace(first, "")
    assert plan(article, text=without_any).new_text == without_any.replace("|מדים=", f"|כתבה1={LINK}\n|מדים=")


def test_two_articles_take_two_slots():
    other = LINK.replace("1261", "1262")
    new = plan(*(article(n) for n in (LINK, other))).new_text
    assert f"|כתבה2={LINK}\n|כתבה3={other}\n" in new


def test_an_article_already_on_the_page_or_with_no_slot_left():
    article = globals()["article"]()
    assert plan(article, text=TEXT.replace("|מדים=", f"|כתבה2={LINK}\n|מדים=")).changes == []
    full = TEXT.replace("|מדים=", "".join(f"|כתבה{n}=[https://x.co/{n} א]\n" for n in range(2, 11)) + "|מדים=")
    with pytest.raises(tool.Refused, match="slots are taken"):
        plan(article, text=full)


def test_a_value_already_on_the_page_is_skipped():
    result = plan(row(new="13,000", old="12,000"))
    assert result.changes == [] and result.done_before == 1


@pytest.mark.parametrize("changes, text, reason", [
    ({"old": "10,000"}, TEXT, "the page has '13,000', the row expects '10,000'"),
    ({"old": "", "new": "9", "kind": "empty-field"}, TEXT, "the page has '13,000'"),
    ({"field": "אולם"}, TEXT, "not on the page"),
    ({}, None, "no page has exactly this title"),
    ({}, "#הפניה [[משחק:אחר]]", "is a redirect"),
    ({}, TEXT.replace("|גוף שידור", "|כמות קהל=13,000\n|גוף שידור"), "written twice"),
    ({"new": "12,000|x=1"}, TEXT, "breaks the template"),
    ({"new": "12,000}}"}, TEXT, "breaks the template"),
    ({}, TEXT + "\n{{אחר|כמות קהל=13,000}}", "name one in template"),
    ({"page": "עונת 2004/05"}, "no template here", "no template on the page"),
    ({"field": "כמות הקהל", "old": "", "new": "5", "kind": "empty-field"}, TEXT, "does not read a field of that name"),
    ({"old": "", "new": "5", "kind": "empty-field"}, TEXT.replace("|כמות קהל", "|<!--x-->כמות קהל"), "the page has '13,000'"),
])
def test_a_row_that_does_not_fit_the_page_is_refused(changes, text, reason):
    with pytest.raises(tool.Refused, match=reason):
        plan(row(**changes), text=text, page=changes.get("page", GAME))


def test_a_named_template_settles_which_one():
    text = TEXT + "\n{{אחר|כמות קהל=13,000}}"
    assert plan(row(template="אחר"), text=text).new_text == TEXT + "\n{{אחר|כמות קהל=12,000}}"


def test_a_value_may_hold_a_link_and_a_template():
    new = "[[בלומפילד|האצטדיון]] {{הערה|א=ב}}"
    assert f"|כמות קהל={new}\n" in plan(row(new=new)).new_text


def test_the_diff_shows_every_changed_line_and_the_template():
    text = TEXT.replace("13,000", "א\n-- ישן\n--- קו")
    assert plan(row(old="א\n-- ישן\n--- קו", new="א\n++ חדש"), text=text).diff().split("\n") \
        == ["    --- ישן", "    ---- קו", "    +++ חדש"]


@pytest.mark.parametrize("stored, tree, objection", [
    (None, None, None),
    ("something else", None, "store this text differently"),
    (None, "<root>{{קטלוג משחקים</root>", "breaks קטלוג משחקים"),
])
def test_what_the_wiki_objects_to(monkeypatch, stored, tree, objection):
    text = "{{קטלוג משחקים\n|א=1\n| כמות קהל =13,000\n}}"
    healthy = ("<root><template><title>קטלוג משחקים\n</title><part><name>א</name><equals>=</equals><value>1\n</value></part>"
               "<part><name> כמות קהל <comment>x</comment></name><equals>=</equals><value>12,000\n</value></part></template></root>")

    def fake_api(params):
        if params["action"] == "parse":
            return {"parse": {"text": stored or params["text"]}}
        return {"expandtemplates": {"parsetree": tree or healthy}}
    monkeypatch.setattr(tool, "api_get", fake_api)
    answer = tool.server_objection(plan(row(source_url=None, source_file=CLIP), text=text))
    assert answer is None if objection is None else objection in answer


ALL_KINDS = [row(), row(field="שופט ראשי", old="", new="מאיר לוי", kind="empty-field"),
             row(field="גוף שידור", old="", new="ערוץ 5", kind="empty-field"),
             row(field="כתבה", old="", new=LINK, kind="article-link", source_url=None)]


def test_undo_restores_the_exact_text_through_the_log(tmp_path):
    done = plan(*ALL_KINDS)
    assert len(done.changes) == 4
    log = tool.Log(tmp_path / "log.jsonl")
    log.write("start", GAME, base_revision=1, changes=[tool.asdict(c) for c in done.changes])
    log.write("saved", GAME, revision=5, why="a value with \u2028 and \x85 in it")
    logged, unclear = tool.read_log(log.path)
    assert unclear == []
    assert tool.plan_undo(GAME, done.new_text, logged[GAME]).new_text == TEXT
    assert tool.plan_undo(GAME, TEXT, logged[GAME]).changes == []  # the save never happened


def test_undo_keeps_a_later_edit_elsewhere_and_refuses_one_on_the_same_field():
    done = plan(*ALL_KINDS)
    later = done.new_text.replace("30-01-2005", "31-01-2005")
    assert tool.plan_undo(GAME, later, done.changes).new_text == TEXT.replace("30-01-2005", "31-01-2005")
    with pytest.raises(tool.Refused, match="someone changed it since"):
        tool.plan_undo(GAME, done.new_text.replace("12,000", "11,000"), done.changes)


class FakeWiki:
    """Pages with a history, and the ways a save goes wrong."""

    def __init__(self, monkeypatch, pages, wrong=lambda page, text: []):
        self.history = {}
        for title, text in pages.items():
            self.edit(title, "person", text)
        self.saves, self.trouble = [], None
        monkeypatch.setattr(tool, "page_texts", lambda titles: {x: self.pages[x] for x in titles if x in self.pages})
        monkeypatch.setattr(tool, "read_live", lambda page: (self.pages.get(page), len(self.history.get(page, []))))
        monkeypatch.setattr(tool, "save_page", self.save)
        monkeypatch.setattr(tool, "revision_after", self.revision_after)
        monkeypatch.setattr(tool, "server_objection", lambda plan: "~~~~" if "~~~~" in plan.new_text else None)
        monkeypatch.setattr(tool, "shows_wrong", lambda page, base: wrong(page, self.pages[page]))
        monkeypatch.setattr(tool.time, "sleep", lambda s: None)

    def edit(self, page, account, text, summary="", later=timedelta(0)):
        revisions = self.history.setdefault(page, [])
        revisions.append(tool.Revision(len(revisions) + 1, account, summary, datetime.now(timezone.utc) + later, text))

    @property
    def pages(self):
        return {title: revisions[-1].text for title, revisions in self.history.items()}

    def revision_after(self, page, base):
        later = self.history[page][base:]
        return later[0] if later else None

    def save(self, page, text, base, summary):
        if self.trouble == "refused":
            raise tool.Refused("someone edited the page")
        if self.trouble == "dead":
            raise tool.SaveFailed("HTTP 500")
        if self.trouble == "raced":
            self.edit(page, "MaccabiBot", self.pages[page] + "\nanother session's edit")
        self.edit(page, "MaccabiBot", text, summary)
        self.saves.append((page, summary))
        if self.trouble == "lost answer":
            raise tool.SaveFailed("timed out")


OTHER = "משחק:01-05-2004 מכבי תל אביב נגד הפועל חיפה - ליגת העל"


@pytest.fixture
def rows_file(tmp_path):
    def write(*rows):
        path = tmp_path / "rows.jsonl"
        path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows), encoding="utf-8")
        return path
    return write


def test_dry_run_saves_nothing(monkeypatch, rows_file, capsys):
    wiki = FakeWiki(monkeypatch, {GAME: TEXT})
    assert tool.main([str(rows_file(row()))]) == 0
    out = capsys.readouterr().out
    assert wiki.saves == [] and "-|כמות קהל=13,000" in out and "+|כמות קהל=12,000" in out and "מעריב 31-01-2005" in out


def test_canary_then_the_rest_then_undo(monkeypatch, rows_file, capsys):
    before = {GAME: TEXT, OTHER: TEXT}
    wiki = FakeWiki(monkeypatch, before)
    path = rows_file(row(), row(page=OTHER))
    assert tool.main([str(path), "--apply", "--limit", "1", "--summary", "כמות קהל"]) == 0
    assert [p for p, _ in wiki.saves] == [GAME]
    first = next(path.parent.glob("rows.applied-*.jsonl"))
    first = first.rename(first.with_name("first.jsonl"))
    assert tool.main([str(path), "--apply", "--summary", "כמות קהל"]) == 0
    assert [p for p, _ in wiki.saves] == [GAME, OTHER]
    assert tool.main(["--revert", str(first)]) == 0
    assert len(wiki.saves) == 2  # a revert is a dry run too
    assert tool.main(["--revert", str(first), "--apply"]) == 0
    assert wiki.pages == {GAME: TEXT, OTHER: TEXT.replace("13,000", "12,000")}


def test_one_refused_row_holds_back_its_whole_page(monkeypatch, rows_file):
    wiki = FakeWiki(monkeypatch, {GAME: TEXT, OTHER: TEXT})
    path = rows_file(row(), row(field="אולם", old="x", new="y"), row(page=OTHER),
                     row(page=OTHER, field="גוף שידור", old="", new="ערוץ 5", kind="empty-field", evidence=""))
    assert tool.main([str(path), "--apply", "--summary", "כמות קהל"]) == 2
    assert wiki.saves == []


APPLY = ["--apply", "--summary", "כמות קהל"]


def only_log(path):
    return str(next(path.parent.glob("rows.applied-*.jsonl")))


def test_the_run_stops_at_the_first_page_the_edit_made_wrong(monkeypatch, rows_file, capsys):
    wiki = FakeWiki(monkeypatch, {GAME: TEXT, OTHER: TEXT}, wrong=lambda p, text: ["new red link"] * ("12,000" in text))
    assert tool.main([str(rows_file(row(), row(page=OTHER))), *APPLY]) == 1
    assert [p for p, _ in wiki.saves] == [GAME]
    assert "STOPPED" in capsys.readouterr().out


def test_what_was_wrong_before_the_edit_is_said_but_does_not_stop(monkeypatch, rows_file, capsys):
    wiki = FakeWiki(monkeypatch, {GAME: TEXT, OTHER: TEXT}, wrong=lambda p, text: ["image HTTP 404: old.jpg"])
    assert tool.main([str(rows_file(row(), row(page=OTHER))), *APPLY]) == 0
    assert len(wiki.saves) == 2 and "wrong before this edit too: image HTTP 404" in capsys.readouterr().out


def test_a_save_that_went_through_without_an_answer_counts(monkeypatch, rows_file):
    wiki = FakeWiki(monkeypatch, {GAME: TEXT})
    wiki.trouble = "lost answer"
    path = rows_file(row())
    assert tool.main([str(path), *APPLY]) == 0
    wiki.trouble = None
    assert tool.main(["--revert", only_log(path), "--apply"]) == 0
    assert wiki.pages[GAME] == TEXT


@pytest.mark.parametrize("trouble, code", [("dead", 1), ("refused", 2)])
@pytest.mark.parametrize("account, summary, later", [
    ("editor", "כמות קהל", timedelta(0)),
    ("MaccabiBot", "עריכה אחרת", timedelta(0)),
    ("MaccabiBot", "כמות קהל", timedelta(minutes=10)),  # a second run of the same file
])
def test_undo_never_touches_an_edit_this_run_did_not_save(monkeypatch, rows_file, trouble, code, account, summary, later):
    wiki = FakeWiki(monkeypatch, {GAME: TEXT})
    wiki.trouble = trouble
    path = rows_file(row())
    assert tool.main([str(path), *APPLY]) == code
    wiki.trouble = None
    by_hand = TEXT.replace("13,000", "12,000")  # the very same text this run wanted to save
    wiki.edit(GAME, account, by_hand, summary, later)
    assert tool.main(["--revert", only_log(path), "--apply"]) == 0
    assert wiki.pages[GAME] == by_hand and wiki.saves == []


def test_an_edit_that_landed_in_between_stops_the_run(monkeypatch, rows_file, capsys):
    wiki = FakeWiki(monkeypatch, {GAME: TEXT, OTHER: TEXT})
    wiki.trouble = "raced"
    path = rows_file(row(), row(page=OTHER))
    assert tool.main([str(path), *APPLY]) == 1
    assert len(wiki.saves) == 1 and "saved over another edit" in capsys.readouterr().out
    assert tool.main(["--revert", only_log(path), "--apply"]) == 2
    assert len(wiki.saves) == 1 and f"LOOK BY HAND {GAME}" in capsys.readouterr().out


def test_a_text_the_wiki_would_change_is_refused_in_the_dry_run(monkeypatch, rows_file):
    FakeWiki(monkeypatch, {GAME: TEXT})
    assert tool.main([str(rows_file(row(new="~~~~")))]) == 2


def test_a_wiki_that_goes_down_mid_run_ends_with_the_undo_command(monkeypatch, rows_file, capsys):
    FakeWiki(monkeypatch, {GAME: TEXT})
    calls = []

    def shows_wrong(page, base):
        calls.append(page)
        if len(calls) > 1:
            raise RuntimeError("HTTP 508")
        return []
    monkeypatch.setattr(tool, "shows_wrong", shows_wrong)
    assert tool.main([str(rows_file(row())), *APPLY]) == 1
    out = capsys.readouterr().out
    assert "NOT CHECKED" in out and "maintenance.verify_page" in out and "undo: --revert" in out


def test_apply_needs_a_summary(rows_file):
    with pytest.raises(SystemExit):
        tool.main([str(rows_file(row())), "--apply"])


# --- The page shows the source of every value it gets ----------------------------------


def crowd(**source):
    return row(**{"source_url": None, **source})


def test_a_url_already_in_an_article_slot_is_the_source_however_it_is_written():
    assert plan(crowd(source_url=WALLA)).new_text == TEXT.replace("13,000", "12,000")
    assert plan(crowd(source_url="http://www.sports.walla.co.il/item/663074/")).changes


def test_a_url_put_in_a_slot_by_the_same_batch_is_the_source():
    url = "https://web.archive.org/web/2005/http://www.hamaccabi.com/sikor.asp?ID=1261"
    done = plan(crowd(source_url=url), article())
    assert f"|כתבה2={LINK}\n" in done.new_text and "12,000" in done.new_text
    assert plan(crowd(source_url=url), article(), text=TEXT.replace("|כתבה1=", "|כתבה7=")).changes  # any slot


def test_a_url_the_page_will_not_show_is_refused_with_its_whole_page():
    with pytest.raises(tool.Refused, match="not in a כתבה slot"):
        plan(crowd(source_url="https://www.maariv.co.il/sport/1"))
    with pytest.raises(tool.Refused, match="not in a כתבה slot"):  # a link in another field is not a slot
        plan(crowd(source_url="https://tv.co.il/live"), text=TEXT.replace("|גוף שידור= ", "|גוף שידור=https://tv.co.il/live "))
    with pytest.raises(tool.Refused, match="not in a כתבה slot"):  # nor is a tifo clip
        plan(crowd(source_url="https://youtu.be/AAAAAAAAAAA"), text=TEXT.replace("|מדים=", "|סרטון תפאורה1=https://youtu.be/AAAAAAAAAAA\n|מדים="))
    with pytest.raises(tool.Refused, match="not in a כתבה slot"):  # the other row still holds the page back
        plan(row(field="גוף שידור", old="", new="ערוץ 5", kind="empty-field"), crowd(source_url="https://x.co/1"))


@pytest.mark.parametrize("name", [CLIP, f"קובץ:{CLIP}", f"File:{CLIP.replace(' ', '_')}", f"\u200f{CLIP.replace(' ', '  ')}"])
def test_a_newspaper_clip_tagged_for_the_page_is_the_source(name):
    done = plan(crowd(source_file=name))
    assert done.changes and done.waiting == () and done.rows[0].source_file == CLIP


def test_an_old_scan_counts_too_and_so_does_a_file_the_page_already_shows():
    old_game = "משחק:11-03-1950 מכבי תל אביב נגד הפועל תל אביב - ליגה"
    assert plan(crowd(source_file=OLD_SCAN, page=old_game), page=old_game).changes
    assert plan(crowd(source_file="טבלה.jpg")).changes  # untagged, but the page uses it


def test_a_clip_of_another_game_is_refused():
    with pytest.raises(tool.Refused, match="not on this page"):
        plan(crowd(source_file=OLD_SCAN))


def test_a_clip_not_uploaded_yet_waits_in_the_dry_run_and_is_refused_on_apply():
    pending = crowd(source_file="ידיעות אחרונות 31-01-2005 סיקור משחק.jpg")
    done = tool.plan_rows(GAME, TEXT, [tool.parse_row(pending)], uploads_may_wait=True)
    assert done.waiting == ("ידיעות אחרונות 31-01-2005 סיקור משחק.jpg",)
    with pytest.raises(tool.Refused, match="upload it for this page"):
        plan(pending)


def test_the_owners_yes_lets_a_source_the_page_cannot_show_go_up():
    yes = "Roee, 2026-12-26: all ten slots are full"
    assert plan(crowd(source_url="https://www.maariv.co.il/sport/1", source_off_page=yes)).changes
    assert plan(crowd(source_off_page=yes)).changes  # no address, no file
    assert plan(crowd(source_file=OLD_SCAN, source_off_page=yes)).changes


def book(value=BOOK):
    return row(field="כתבה", old="", new=value, kind="book-reference", source_url=None)


def test_a_book_goes_in_the_next_free_slot_once():
    done = plan(book())
    assert f"|כתבה2={BOOK}\n" in done.new_text
    assert plan(book(), text=done.new_text).changes == []


@pytest.mark.parametrize("written, saved", [
    ("ספר טוב, 1930–1948 (ספר), עמ׳ 162–163", "ספר טוב, 1930-1948 (ספר), עמ' 162-163"),
    ("ספר  טוב\u200f (ספר), עמ’ 162, 170", "ספר טוב (ספר), עמ' 162, 170"),
])
def test_one_book_written_two_ways_is_one_line(written, saved):
    done = plan(book(written))
    assert f"|כתבה2={saved}\n" in done.new_text
    by_hand = TEXT.replace("|מדים=", f"|כתבה2={written}\n|מדים=")
    assert plan(book(saved), text=by_hand).changes == []
    assert plan(row(source_url=None, source_book=saved), text=by_hand).changes


def test_a_book_the_page_names_is_the_source():
    by_book = row(source_url=None, source_book=BOOK)
    with pytest.raises(tool.Refused, match="Add a book-reference row"):
        plan(by_book)
    done = plan(by_book, book())
    assert len(done.changes) == 2
    assert plan(row(old="12,000", new="12,500", source_url=None, source_book=BOOK), text=done.new_text).changes
    other_page = BOOK.replace("162", "16")
    with pytest.raises(tool.Refused, match="not in a כתבה slot"):
        plan(row(source_url=None, source_book=other_page), text=TEXT.replace("|מדים=", f"|כתבה2={BOOK}\n|מדים="))
    with pytest.raises(tool.Refused, match="not in a כתבה slot"):
        plan(by_book, text=TEXT.replace("|מדים=", f"|כתבה2=<!--{BOOK}-->\n|מדים="))


def test_a_row_already_on_the_page_needs_no_source_check():
    assert plan(row(new="13,000", old="12,000", source_url="https://x.co/not-on-page")).changes == []


def test_tags_page_reads_the_game_param_of_a_media_tag_written_exactly():
    assert tool.tags_page(f"{{{{תיוג עיתוני כדורסל|שיוך משחק={GAME} }}}}", GAME)
    assert tool.tags_page(f"{{{{תיוג כרזת כדורסל|משחק={GAME}}}}}", GAME)
    # Cargo matches the exact title, so these drop off the gallery and do not show the clip
    assert not tool.tags_page(f"{{{{תיוג עיתוני כדורסל|שיוך משחק={GAME.replace(' ', '_')}}}}}", GAME)
    assert not tool.tags_page(f"{{{{תיוג עיתונים|שיוך משחק=[[{GAME}]]}}}}", GAME)
    assert not tool.tags_page(f"{{{{תיוג עיתונים|<!--שיוך משחק={GAME}-->}}}}", GAME)
    assert not tool.tags_page(f"{{{{תיוג עיתונים|נושא={GAME}}}}}", GAME)
    assert not tool.tags_page(f"{{{{הערה|משחק={GAME}}}}}", GAME)


def test_file_status_asks_the_wiki(monkeypatch):
    texts = {f"קובץ:{CLIP}": WIKI_FILES[CLIP], f"קובץ:{OLD_SCAN}": WIKI_FILES[OLD_SCAN], "קובץ:טבלה.jpg": ""}
    monkeypatch.setattr(tool, "page_texts", lambda titles: {t: texts[t] for t in titles if t in texts})
    monkeypatch.setattr(tool, "api_get", lambda params: {"query": {"pages": [{"images": [{"title": "קובץ:טבלה.jpg"}]}]}})
    files = [CLIP, OLD_SCAN, "טבלה.jpg", "חדש.jpg"]
    assert tool.file_status(GAME, files) == {
        CLIP: tool.SHOWN, OLD_SCAN: tool.NOT_SHOWN, "טבלה.jpg": tool.SHOWN, "חדש.jpg": tool.NOT_UPLOADED}


def test_the_dry_run_lists_a_waiting_clip_and_apply_refuses_its_page(monkeypatch, rows_file, capsys):
    wiki = FakeWiki(monkeypatch, {GAME: TEXT, OTHER: TEXT})
    path = rows_file(crowd(source_file="חדש.jpg"), row(page=OTHER))
    assert tool.main([str(path)]) == 0
    out = capsys.readouterr().out
    assert "WAITS FOR ITS CLIP: upload קובץ:חדש.jpg" in out and "1 source file(s) still to upload" in out
    assert "source_file: חדש.jpg" in out
    assert tool.main([str(path), *APPLY]) == 2
    assert [p for p, _ in wiki.saves] == [OTHER] and "upload it for this page" in capsys.readouterr().out


def test_apply_saves_nothing_whose_source_the_page_will_not_show(monkeypatch, rows_file):
    wiki = FakeWiki(monkeypatch, {GAME: TEXT})
    assert tool.main([str(rows_file(crowd(source_url="https://x.co/1"))), *APPLY]) == 2
    assert wiki.saves == []


@pytest.mark.parametrize("url", ["https://www.youtube.com/watch?v=FLsSQB6_vk8", "https://youtu.be/FLsSQB6_vk8",
                                 "https://m.youtube.com/watch?feature=share&v=FLsSQB6_vk8"])
def test_the_game_video_on_the_page_is_the_source(url):
    assert plan(crowd(source_url=url)).changes  # the page's highlights, however the address is written


@pytest.mark.parametrize("field", ["משחק מלא", "תקציר וידאו2", "וידאו אוהדים3"])
def test_a_game_video_filled_in_the_same_batch_is_the_source(monkeypatch, field):
    monkeypatch.setattr(tool, "template_fields", lambda template: {field})
    video = "https://www.youtube.com/watch?v=BBBBBBBBBBB"
    fill = row(field=field, old="", new=video, kind="empty-field", source_url=None, source_off_page="Roee, 2026-12-26: the video is its own source")
    assert len(plan(crowd(source_url="https://youtu.be/BBBBBBBBBBB"), fill).changes) == 2
    with pytest.raises(tool.Refused, match="video field"):
        plan(crowd(source_url="https://youtu.be/BBBBBBBBBBB"))


def test_an_article_cited_elsewhere_on_the_page_still_gets_its_slot_and_counts():
    url = "https://web.archive.org/web/2005/http://www.hamaccabi.com/sikor.asp?ID=1261"
    cited = TEXT.replace("|מדים=", f"|סיכום משחק=ניצחון. {LINK}\n|מדים=")
    done = plan(crowd(source_url=url), article(), text=cited)
    assert f"|כתבה2={LINK}\n" in done.new_text and "12,000" in done.new_text


def test_a_revert_that_takes_a_book_off_says_so(monkeypatch, rows_file, capsys):
    FakeWiki(monkeypatch, {GAME: TEXT})
    path = rows_file(book(), row(source_url=None, source_book=BOOK))
    assert tool.main([str(path), *APPLY]) == 0
    out = capsys.readouterr().out
    assert f"source_book: {BOOK}" in out and "NOTE" not in out
    assert tool.main(["--revert", only_log(path)]) == 0
    assert f"NOTE: this takes {BOOK} off the page" in capsys.readouterr().out


@pytest.mark.parametrize("slot, source", [
    ("[https://ynet.co.il/a?x=1&amp;y=2 כתבה]", "https://www.ynet.co.il/a?x=1&y=2"),
    ("[https://web.archive.org/web/2005/http://hamaccabi.com:80/s.asp?ID=1 כתבה]", "http://www.hamaccabi.com/s.asp?ID=1"),
])
def test_one_source_written_two_ways_matches(slot, source):
    assert plan(crowd(source_url=source), text=TEXT.replace("|מדים=", f"|כתבה2={slot}\n|מדים=")).changes


def test_a_revert_that_takes_an_article_off_says_so(monkeypatch, rows_file, capsys):
    FakeWiki(monkeypatch, {GAME: TEXT})
    path = rows_file(article())
    assert tool.main([str(path), *APPLY]) == 0
    capsys.readouterr()
    assert tool.main(["--revert", only_log(path)]) == 0
    assert "NOTE: this takes https://web.archive.org/web/2005/" in capsys.readouterr().out


@pytest.mark.parametrize("a, b, same", [
    ("https://www.youtube-nocookie.com/embed/FLsSQB6_vk8", "https://youtu.be/FLsSQB6_vk8", True),
    ("https://www.youtube.com/v/FLsSQB6_vk8", "https://youtu.be/FLsSQB6_vk8", True),
    ("https://www.youtube.com/embed/videoseries?list=PL1", "https://www.youtube.com/embed/videoseries?list=PL2", False),
    ("https://instagram.com/p/AbCdE/", "https://www.instagram.com/p/abcde", False),
    ("HTTPS://WWW.Ynet.co.il/a?x=1&amp;y=2", "https://ynet.co.il/a?x=1&y=2", True),
])
def test_url_keys(a, b, same):
    assert (tool._url_key(a) == tool._url_key(b)) is same


def test_a_revert_that_takes_a_video_off_says_so_and_a_rewritten_address_does_not(monkeypatch, rows_file, capsys):
    monkeypatch.setattr(tool, "template_fields", lambda template: {"משחק מלא"})
    video = "https://www.youtube.com/watch?v=BBBBBBBBBBB"
    yes = "Roee, 2026-12-26: the video is its own source"
    FakeWiki(monkeypatch, {GAME: TEXT})
    path = rows_file(row(field="משחק מלא", old="", new=video, kind="empty-field", source_url=None, source_off_page=yes),
                     row(field="כתבה1", old="[https://sports.walla.co.il/item/663074 סיקור המשחק בWalla sport]",
                         new="[http://www.sports.walla.co.il/item/663074/ סיקור המשחק]", source_url=None, source_off_page=yes))
    assert tool.main([str(path), *APPLY]) == 0
    assert "NOTE" not in capsys.readouterr().out
    assert tool.main(["--revert", only_log(path)]) == 0
    out = capsys.readouterr().out
    assert f"NOTE: this takes {video} off" in out and "walla" not in out.split("NOTE")[1]
