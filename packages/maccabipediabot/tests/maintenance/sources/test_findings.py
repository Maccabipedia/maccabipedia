import json

import pytest

from maccabipediabot.maintenance.sources import findings as tool

LINK = {"kind": "article_link", "url": "https://x.co/1", "confidence": "high",
        "game_page": "משחק:30-01-2005 מכבי תל אביב נגד בית&quot;ר ירושלים - ליגת העל", "wikitext": "[https://x.co/1 סיקור]"}


def test_entities_are_unescaped_on_the_way_in():
    assert 'בית"ר' in tool.clean({**LINK, "site": "x"})["game_page"]


@pytest.mark.parametrize("changes, says", [
    ({"kind": "gallery"}, "is not one of"), ({"wikitext": ""}, "missing wikitext"),
    ({"confidence": "sure"}, "confidence"), ({"url": "x.co"}, "not a link"), ({"url": "https://x.co/list"}, "must link to url"),
])
def test_refused(changes, says):
    with pytest.raises(tool.BadFinding, match=says):
        tool.clean({**LINK, "site": "x", **changes})


def test_load_reports_bad_lines_and_keeps_the_rest(tmp_path):
    path = tmp_path / "f.jsonl"
    path.write_text("\n".join(["{", "[]", json.dumps({**LINK, "site": "x"}), ""]), encoding="utf-8")
    rows, problems = tool.load(path)
    assert len(rows) == 1 and [p[:6] for p in problems] == ["line 1", "line 2"]


def test_every_item_is_accounted_for_and_a_second_run_carries_on(tmp_path):
    crawl = tool.Crawl(tmp_path, "x", ["a", "b", "c"])
    crawl.add(**LINK)
    crawl.covered("a")
    crawl.skipped("b", "not about Maccabi")
    crawl.add(**LINK)  # the crash comes here, before the item is closed
    with pytest.raises(ValueError, match="1 items unaccounted"):
        crawl.finish()

    crawl = tool.Crawl(tmp_path, "x", ["a", "b", "c"])
    assert crawl.done("a") and crawl.done("b") and not crawl.done("c")
    crawl.add(**LINK)
    crawl.covered("c")
    assert crawl.finish() == {"site": "x", "total": 3, "covered": 2, "skipped": {"not about Maccabi": 1}, "unaccounted": 0}
    assert len(tool.load(tmp_path / "findings.jsonl")[0]) == 2
    assert json.loads((tmp_path / "progress.json").read_text())["done"] == 3


def test_a_skip_needs_a_reason_and_an_item_is_closed_once(tmp_path):
    crawl = tool.Crawl(tmp_path, "x", ["a"])
    with pytest.raises(ValueError, match="say why"):
        crawl.skipped("a", " ")
    crawl.covered("a")
    with pytest.raises(ValueError, match="already reported"):
        crawl.covered("a")


def test_an_item_that_was_never_listed_cannot_stand_in_for_one_that_was(tmp_path):
    crawl = tool.Crawl(tmp_path, "x", ["a"])
    with pytest.raises(ValueError, match="not one of"):
        crawl.covered("z")
