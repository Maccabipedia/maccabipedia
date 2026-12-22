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
    monkeypatch.setattr(reader_side, "check", lambda finding, web: reader_side.Verdict(
        reader_side.WEAK if "weak" in finding["url"] else reader_side.FAIL if "dead" in finding["url"] else reader_side.OK, "", "הציטוט"))
    return tmp_path


def run(folder, *rows, press=None):
    (folder / "findings.jsonl").write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")
    (folder / "crawl.json").write_text(json.dumps({"site": "old", "total": 1}))
    (folder / "items.jsonl").write_text(json.dumps({"item": "a", "skipped": ""}))
    if press:
        (folder / "press.json").write_text(json.dumps(press))
    code = check.main([str(folder)])
    return code, [json.loads(line) for line in (folder / "checked.jsonl").read_text().splitlines()]


def answer(folder, **choices):
    path = folder / "answers.jsonl"
    path.write_text("\n".join(json.dumps({"id": k.replace("_", "-"), "data": {"choice": None, "note": "", "at": "2026-12-22T20:00Z", **v}})
                              for k, v in choices.items()), encoding="utf-8")
    cards.main([str(folder), "--answers", str(path)])
    return [json.loads(line) for line in (folder / "approved.jsonl").read_text().splitlines()]


def test_outcomes(folder, capsys):
    code, rows = run(folder, link("https://old.co.il/1"), link("https://old.co.il/1"), link("https://old.co.il/dead"),
                     field("card", "אורן זיתוני", claim="0 cards on wiki"), field("Crowd", "5,000"),
                     field("Crowd", "6,000", press="מעריב 31.1.2005: 6,000"), field("whole page", "x"))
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


def test_wiki_only_never_reads_as_checked(folder):
    (folder / "findings.jsonl").write_text(json.dumps(link("https://old.co.il/1")), encoding="utf-8")
    check.main([str(folder), "--wiki-only"])
    assert json.loads((folder / "checked.jsonl").read_text())["outcome"] == check.NOT_CHECKED


def test_a_card_per_page_and_change_with_its_proof(folder):
    hour = field("Hour", "20:00")
    (folder / "clip.jpg").write_bytes(b"x")
    _, rows = run(folder, link("https://old.co.il/1"), hour, link("https://old.co.il/weak", OTHER),
                  press={check.row_id(hour): {"says": "מעריב: 20:00", "images": ["clip.jpg"]}})
    cards.main([str(folder)])
    found = {p.stem: json.loads(p.read_text()) for p in (folder / "cards").glob("*.json")}
    assert set(found) == {f"{rows[0]['id']}-add", f"{rows[1]['id']}-change", f"{rows[2]['id']}-add"}
    card = found[f"{rows[1]['id']}-change"]
    assert card["title"] == f"לתקן: {GAME}" and "במקור 20:00, בוויקי 20:40" in card["why"] and "מעריב: 20:00" in card["why"]
    assert (folder / "cards" / card["imgs"][0]).read_bytes() == b"x"
    assert any("clip.jpg" in item["u"] for item in card["links"])  # what the page already has
    with pytest.raises(SystemExit, match="not empty"):
        cards.main([str(folder)])


def test_only_a_yes_becomes_an_edit_and_wiki_apply_takes_it(folder):
    hour = field("Hour", "20:00", press="מעריב: 20:00")
    _, rows = run(folder, link("https://old.co.il/1"), hour, link("https://old.co.il/2", OTHER))
    cards.main([str(folder)])
    assert json.loads((folder / "cards" / "accept-all.json").read_text())["covers"] == [f"{rows[0]['id']}-add", f"{rows[2]['id']}-add"]
    ids = [f"{r['id']}_{kind}" for r, kind in zip(rows, ("add", "change", "add"))]
    assert answer(folder) == []
    assert answer(folder, **{ids[0]: {"choice": cards.NO}, ids[1]: {"note": "why?"}}) == []
    edits = answer(folder, accept_all={"choice": cards.YES}, **{ids[2]: {"choice": cards.NO}, ids[1]: {"choice": cards.YES}})
    parsed = [wiki_apply.parse_row(e) for e in edits]
    assert [(p.field, p.old, p.new, p.kind) for p in parsed] == [
        ("כתבה", "", "[https://old.co.il/1 סיקור המשחק]", "article-link"), ("שעת המשחק", "20:40", "20:00", "change-field")]
    assert "the owner, decisions page card" in parsed[0].approval


def test_a_note_without_an_answer_is_not_accepted_with_the_rest(folder):
    _, rows = run(folder, link("https://old.co.il/1"), link("https://old.co.il/2", OTHER))
    cards.main([str(folder)])
    edits = answer(folder, accept_all={"choice": cards.YES}, **{f"{rows[0]['id']}_add": {"note": "wait"}})
    assert [e["page"] for e in edits] == [OTHER]


def test_what_wiki_apply_cannot_write_is_listed(folder, capsys):
    run(folder, field("card", "ברוך דגו", press="מעריב: דגו צהוב"))
    cards.main([str(folder)])
    card = next((folder / "cards").glob("*.json")).stem
    assert answer(folder, **{card.replace("-", "_"): {"choice": cards.YES}}) == []
    assert "needs its own tool" in capsys.readouterr().out


def test_answers_do_not_carry_over_to_rows_checked_again(folder):
    run(folder, link("https://old.co.il/1"))
    cards.main([str(folder)])
    run(folder, link("https://old.co.il/2"))
    with pytest.raises(SystemExit, match="changed after the cards"):
        answer(folder)
