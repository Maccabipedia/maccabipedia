"""From findings to outcomes, cards and the rows wiki_apply gets."""
import json

import pytest

from maccabipediabot.maintenance import wiki_apply
from maccabipediabot.maintenance.sources import cards, check, reader_side, wiki_side

GAME = 'משחק:30-01-2005 מכבי תל אביב נגד בית"ר ירושלים - ליגת העל'
OTHER = "משחק:06-02-2005 הפועל חיפה נגד מכבי תל אביב - ליגת העל"
TEXT = "{{קטלוג משחקים\n|כמות קהל=\n|שעת המשחק=20:40\n|אירועי שחקנים=\nאורן זיתוני::1::כרטיס צהוב::0::מכבי\n}}"
COMMON = {"site": "old", "confidence": "high", "note": ""}


def link(url, page=GAME):
    return {**COMMON, "kind": "article_link", "url": url, "game_page": page, "wikitext": f"|כתבהN=[{url} סיקור המשחק]"}


def field(name, value, claim="", page=GAME, **more):
    return {**COMMON, "kind": "field", "url": "https://old.co.il/1", "game_page": page, "field": name, "site_value": value, "wiki_value": claim, **more}


@pytest.fixture
def folder(tmp_path, monkeypatch):
    monkeypatch.setattr(wiki_side, "load_pages", lambda titles: {t: wiki_side.Page(t, TEXT, ["קובץ:clip.jpg"]) for t in titles})
    monkeypatch.setattr(reader_side, "check", lambda finding, web, score="", **_: reader_side.Verdict(
        reader_side.WEAK if "weak" in finding["url"] else reader_side.FAIL if "dead" in finding["url"] else reader_side.OK, "", "הציטוט"))
    return tmp_path


def paper(says, verdict="agrees"):
    return {"verdict": verdict, "says": says, "images": ["clip.jpg"]}


def run(folder, *rows, press=None):
    (folder / "clip.jpg").write_bytes(b"x")
    (folder / "findings.jsonl").write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    (folder / "crawl.json").write_text(json.dumps({"site": "old", "items": ["a"]}))
    (folder / "items.jsonl").write_text(json.dumps({"item": "a", "skipped": ""}))
    if press:
        (folder / "press.json").write_text(json.dumps(press))
    code = check.main([str(folder)])
    return code, [json.loads(line) for line in (folder / "checked.jsonl").read_text().splitlines()]


def answer(folder, choices):
    path = folder / "answers.jsonl"
    path.write_text("\n".join(json.dumps({"id": k, "data": {"choice": None, "note": "", "at": "2026-12-22T20:00Z", **v}})
                              for k, v in choices.items()), encoding="utf-8")
    cards.main([str(folder), "--answers", str(path)])
    return [json.loads(line) for line in (folder / "approved.jsonl").read_text().splitlines()]


def card_ids(folder):
    """{(page, add or change): card id} and the accept-all's id."""
    shown = json.loads((folder / "cards" / "rows.json").read_text())
    return {(rows[0]["wiki_page"], card_id.split("-")[-1]): card_id for card_id, rows in shown["cards"].items()}, shown["accept_all"]


def test_outcomes(folder, capsys):
    crowd = field("Crowd", "6,000")
    code, rows = run(folder, link("https://old.co.il/1"), link("https://old.co.il/1"), link("https://old.co.il/dead"),
                     field("card", "אורן זיתוני", claim="0 cards on wiki"), field("Crowd", "5,000"),
                     crowd, field("whole page", "x"),
                     press={check.row_id(crowd): paper("מעריב 31.1.2005: 6,000")})
    assert code == 0
    assert [r["outcome"] for r in rows] == [check.DECIDE, check.DROP, check.DROP, check.DROP, check.NEEDS_PRESS, check.DECIDE, check.NOT_CHECKED]
    said = capsys.readouterr().out
    assert "1 items, 1 covered" in said
    assert '1 rows say the wiki has nothing where it has something (1 on pages with a " in the name)' in said


def test_lines_or_items_unaccounted_for_fail_the_run(folder, capsys):
    assert run(folder, {"kind": "link"})[0] == 1
    (folder / "items.jsonl").write_text("")
    assert check.main([str(folder)]) == 1
    assert "UNACCOUNTED 1" in capsys.readouterr().out


def test_a_source_read_in_part_fails_the_run_until_somebody_says_why(folder, capsys):
    assert run(folder, link("https://old.co.il/1"))[0] == 0
    page = "https://www.facebook.com/some.page"
    (folder / "crawl.json").write_text(json.dumps({"site": "fb", "items": [page]}))
    closed = {"item": page, "skipped": ""}
    (folder / "items.jsonl").write_text(json.dumps(closed))
    assert check.main([str(folder)]) == 1
    assert "comments: 0 of ?, OPEN" in capsys.readouterr().out
    reading = {"posts": {"read": 45, "of": 45, "why": ""}, "comments": {"read": 0, "of": None, "why": "closed to us"}}
    (folder / "items.jsonl").write_text(json.dumps(closed | {"reading": reading}))
    assert check.main([str(folder)]) == 0
    said = capsys.readouterr().out
    assert "comments: 0 of ?, closed to us" in said and "posts" not in said


def test_wiki_only_never_reads_as_checked(folder):
    (folder / "findings.jsonl").write_text(json.dumps(link("https://old.co.il/1")), encoding="utf-8")
    check.main([str(folder), "--wiki-only"])
    assert json.loads((folder / "checked.jsonl").read_text())["outcome"] == check.NOT_CHECKED


def test_a_card_per_page_and_change_with_its_proof(folder):
    hour = field("Hour", "20:00")
    _, rows = run(folder, link("https://old.co.il/1"), hour, link("https://old.co.il/weak", OTHER),
                  press={check.row_id(hour): paper("מעריב: 20:00")})
    cards.main([str(folder)])
    found = {p.stem: json.loads(p.read_text()) for p in (folder / "cards" / "decisions").glob("*.json")}
    ids, _ = card_ids(folder)
    assert set(ids) == {(GAME, "add"), (GAME, "change"), (OTHER, "add")} and set(ids.values()) == set(found)
    card = found[ids[GAME, "change"]]
    assert card["title"] == f"לתקן: {GAME}" and "במקור 20:00, בוויקי 20:40" in card["why"]
    assert "בעיתונות (מסכים עם המקור): מעריב: 20:00" in card["why"]
    assert (folder / "cards" / card["imgs"][0]).read_bytes() == b"x"
    assert any("clip.jpg" in item["u"] for item in card["links"])  # what the page already has
    with pytest.raises(SystemExit, match="not empty"):
        cards.main([str(folder)])


def three_cards(folder):
    hour = field("Hour", "20:00")
    run(folder, link("https://old.co.il/1"), hour, link("https://old.co.il/2", OTHER), press={check.row_id(hour): paper("מעריב: 20:00")})
    cards.main([str(folder)])
    return card_ids(folder)


def test_only_a_yes_becomes_an_edit_and_wiki_apply_takes_it(folder):
    ids, accept_all = three_cards(folder)
    assert answer(folder, {}) == []
    assert answer(folder, {ids[GAME, "add"]: {"choice": cards.NO}, ids[GAME, "change"]: {"note": "why?"}}) == []
    assert len(answer(folder, {accept_all: {"choice": cards.YES}})) == 2  # never the change
    edits = answer(folder, {accept_all: {"choice": cards.YES}, ids[OTHER, "add"]: {"choice": cards.NO}, ids[GAME, "change"]: {"choice": cards.YES}})
    parsed = [wiki_apply.parse_row(e) for e in edits]
    assert [(p.field, p.old, p.new, p.kind) for p in parsed] == [
        ("כתבה", "", "[https://old.co.il/1 סיקור המשחק]", "article-link"), ("שעת המשחק", "20:40", "20:00", "change-field")]
    assert "the owner, decisions page card" in parsed[0].approval
    assert parsed[1].source_url == "https://old.co.il/1" and not parsed[0].source_url  # the change names its site


def test_a_note_without_an_answer_is_not_accepted_with_the_rest(folder):
    ids, accept_all = three_cards(folder)
    edits = answer(folder, {accept_all: {"choice": cards.YES}, ids[GAME, "add"]: {"note": "wait"}})
    assert [e["page"] for e in edits] == [OTHER]


def test_a_yes_to_another_batch_is_not_a_yes_to_this_one(folder):
    _, earlier = three_cards(folder)
    (folder / "cards").rename(folder / "cards-1")
    run(folder, link("https://old.co.il/3"), link("https://old.co.il/4", OTHER))
    cards.main([str(folder)])
    assert answer(folder, {earlier: {"choice": cards.YES}}) == []


def test_an_answer_is_about_the_rows_that_were_shown(folder, monkeypatch):
    ids, _ = three_cards(folder)
    moved = TEXT.replace("20:40", "19:15")
    monkeypatch.setattr(wiki_side, "load_pages", lambda titles: {t: wiki_side.Page(t, moved) for t in titles})
    hour, coach = field("Hour", "20:00"), field("coach_maccabi", "ניר קלינגר")
    run(folder, hour, coach, press={check.row_id(r): paper("מעריב") for r in (hour, coach)})
    edits = answer(folder, {ids[GAME, "change"]: {"choice": cards.YES}})
    assert [(e["field"], e["old"]) for e in edits] == [("שעת המשחק", "20:40")]  # wiki_apply refuses it: the page moved on


def test_what_wiki_apply_cannot_write_is_listed(folder, capsys):
    card = field("card", "ברוך דגו")
    run(folder, card, press={check.row_id(card): paper("מעריב: דגו צהוב")})
    cards.main([str(folder)])
    assert answer(folder, {i: {"choice": cards.YES} for i in card_ids(folder)[0].values()}) == []
    assert "needs its own tool" in capsys.readouterr().out


@pytest.mark.parametrize("note, says", [
    ({"says": "לא נמצא"}, "verdict"), ({"verdict": "agrees", "says": "מעריב: 5,000"}, "needs the clip"),
    ({"verdict": "agrees", "says": "מעריב", "images": ["gone.jpg"]}, "no such file"),
])
def test_press_support_is_a_verdict_and_a_clip(folder, note, says):
    crowd = field("Crowd", "5,000")
    with pytest.raises(SystemExit, match=says):
        run(folder, crowd, press={check.row_id(crowd): note})


def test_a_crawls_own_word_or_a_search_that_found_nothing_is_not_press_support(folder):
    crowd = field("Crowd", "5,000", press="agrees")
    nothing = {"verdict": "nothing", "says": "לא נמצא בידיעות ובמעריב"}
    assert run(folder, crowd)[1][0]["outcome"] == check.NEEDS_PRESS
    assert run(folder, crowd, press={check.row_id(crowd): nothing})[1][0]["outcome"] == check.NEEDS_PRESS


def test_the_second_capture_counts_when_the_first_is_dead(folder, monkeypatch):
    dead = "https://web.archive.org/web/2005/http://old.co.il/7"  # one page, two captures
    alive = "https://web.archive.org/web/2006/http://old.co.il/7"
    monkeypatch.setattr(reader_side, "check", lambda finding, web, score="", **_: reader_side.Verdict(reader_side.FAIL if "/2005/" in finding["url"] else reader_side.OK))
    _, rows = run(folder, link(dead), link(alive), link(alive))
    assert [r["outcome"] for r in rows] == [check.DROP, check.DECIDE, check.DROP]


def test_a_block_keeps_what_was_checked_and_asks_no_more(folder, monkeypatch, capsys):
    asked = []

    def blocks(finding, web, score, **_):
        asked.append(finding["url"])
        if len(asked) == 2:
            raise reader_side.Blocked("HTTP 403")
        return reader_side.Verdict(reader_side.OK)
    monkeypatch.setattr(reader_side, "check", blocks)
    code, rows = run(folder, *(link(f"https://old.co.il/{n}") for n in range(4)))
    assert code == 2 and len(asked) == 2
    assert [r["outcome"] for r in rows] == [check.DECIDE, *[check.NOT_CHECKED] * 3]


def test_two_sports_on_one_day_are_two_rows():
    game = {"kind": "missing_game", "url": "https://x.co", "date": "1970-01-01", "opponent": "הפועל חיפה"}
    assert check.row_id({**game, "sport": "כדורגל"}) != check.row_id({**game, "sport": "כדורסל"})


def test_a_missing_game_with_no_score_gets_a_card(folder):
    row = {"id": "a", "outcome": check.DECIDE, "wiki_page": "", "page_sources": [], "wiki": {"status": wiki_side.MISSING, "wiki_now": "", "why": ""},
           "source": {"status": reader_side.OK, "why": "", "quote": ""}, "press": paper("מעריב"),
           "finding": {**COMMON, "kind": "missing_game", "url": "https://x.co", "date": "1970-01-01", "opponent": "הפועל חיפה"}}
    (folder / "clip.jpg").write_bytes(b"x")
    (folder / "checked.jsonl").write_text(json.dumps(row))
    cards.main([str(folder)])
    card = json.loads(next((folder / "cards" / "decisions").glob("*.json")).read_text())
    assert card["title"] == "להוסיף: משחק חסר: 1970-01-01 הפועל חיפה"


def test_a_failure_leaves_no_half_made_cards(folder):
    (folder / "checked.jsonl").write_text(json.dumps({"id": "a", "outcome": check.DECIDE, "wiki_page": "x"}))
    with pytest.raises(KeyError):
        cards.main([str(folder)])
    assert not (folder / "cards").exists()


def test_a_parser_that_reads_the_wrong_thing_is_called_out(folder, capsys):
    run(folder, *(field("Hour", f"1{n}:00") for n in range(5)))
    assert "Hour: 5 values differ from the wiki and only 0 agree" in capsys.readouterr().out


def test_a_crawl_that_did_not_look_at_the_wiki_claims_nothing(folder):
    looked = field("Hour", "20:00")
    silent = {k: v for k, v in looked.items() if k != "wiki_value"}
    assert [r["false_claim"] for r in run(folder, looked)[1] + run(folder, silent)[1]] == [True, False]


@pytest.mark.parametrize("score", ["3:0", "1:2"])  # another game, and the same numbers reversed
def test_a_link_is_doubted_when_the_same_article_gives_another_score(folder, monkeypatch, score):
    text = TEXT.replace("|שעת", "|תוצאת משחק מכבי=2\n|תוצאת משחק יריבה=1\n|שעת")
    monkeypatch.setattr(wiki_side, "load_pages", lambda titles: {t: wiki_side.Page(t, text) for t in titles})
    _, rows = run(folder, link("https://old.co.il/1"), field("score", score), link("https://old.co.il/2"))
    assert [r["source"]["status"] for r in rows if r["finding"]["kind"] == "article_link"] == [reader_side.WEAK, reader_side.OK]


def test_the_summary_says_how_many_items_are_leads_and_which_never_said_theirs(tmp_path):
    (tmp_path / "crawl.json").write_text(json.dumps({"site": "x", "items": ["a", "b"]}))
    (tmp_path / "items.jsonl").write_text('{"item": "a", "skipped": ""}\n{"item": "b", "skipped": "", "leads": ["c"]}\n')
    said, complete = check.summary(tmp_path, [], [])
    assert "1 of the items are leads" in said and "Leads: NOT CHECKED for 1 items" in said
    assert "UNACCOUNTED 1" in said and not complete
