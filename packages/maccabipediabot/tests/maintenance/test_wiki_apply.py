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


def row(**changes):
    data = {"page": GAME, "field": "כמות קהל", "old": "13,000", "new": "12,000", "evidence": "מעריב 31-01-2005",
            "kind": "change-field", **changes}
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


def test_an_article_takes_a_new_slot_after_the_last_or_the_first_empty_one():
    article = row(field="כתבה", old="", new=LINK, kind="article-link")
    first = "|כתבה1=[https://sports.walla.co.il/item/663074 סיקור המשחק בWalla sport]\n"
    assert plan(article).new_text == TEXT.replace(first, f"{first}|כתבה2={LINK}\n")
    with_empty = TEXT.replace(first, f"{first}|כתבה2=\n|כתבה3=\n")
    assert plan(article, text=with_empty).new_text == TEXT.replace(first, f"{first}|כתבה2={LINK}\n|כתבה3=\n")
    without_any = TEXT.replace(first, "")
    assert plan(article, text=without_any).new_text == without_any.replace("|מדים=", f"|כתבה1={LINK}\n|מדים=")


def test_two_articles_take_two_slots():
    other = LINK.replace("1261", "1262")
    new = plan(*(row(field="כתבה", old="", new=n, kind="article-link") for n in (LINK, other))).new_text
    assert f"|כתבה2={LINK}\n|כתבה3={other}\n" in new


def test_an_article_already_on_the_page_or_with_no_slot_left():
    article = row(field="כתבה", old="", new=LINK, kind="article-link")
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
    answer = tool.server_objection(plan(row(), text=text))
    assert answer is None if objection is None else objection in answer


ALL_KINDS = [row(), row(field="שופט ראשי", old="", new="מאיר לוי", kind="empty-field"),
             row(field="גוף שידור", old="", new="ערוץ 5", kind="empty-field"),
             row(field="כתבה", old="", new=LINK, kind="article-link")]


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
