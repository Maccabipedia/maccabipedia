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
    crawl.covered("a", leads=[])
    crawl.skipped("b", "not about Maccabi")
    crawl.add(**LINK)  # the crash comes here, before the item is closed
    with pytest.raises(ValueError, match="1 items unaccounted"):
        crawl.finish()

    crawl = tool.Crawl(tmp_path, "x", ["a", "b", "c"])
    assert crawl.done("a") and crawl.done("b") and not crawl.done("c")
    crawl.add(**LINK)
    crawl.covered("c", leads=[])
    assert crawl.finish() == {"site": "x", "total": 3, "covered": 2, "skipped": {"not about Maccabi": 1}, "unaccounted": 0,
                              "from_leads": 0, "leads_not_asked": 0}
    assert len(tool.load(tmp_path / "findings.jsonl")[0]) == 2
    assert json.loads((tmp_path / "progress.json").read_text())["done"] == 3


def test_an_item_is_not_covered_without_saying_its_leads(tmp_path):
    crawl = tool.Crawl(tmp_path, "x", ["article"])
    with pytest.raises(tool.BadFinding, match="say which leads"):
        crawl.covered("article")
    with pytest.raises(tool.BadFinding, match="list of links or lines"):
        crawl.covered("article", leads="https://x.co/ref")
    with pytest.raises(tool.BadFinding, match="list of links or lines"):
        crawl.covered("article", leads=[" "])
    assert not crawl.done("article")


def test_a_lead_becomes_an_item_and_its_own_leads_do_too(tmp_path):
    crawl = tool.Crawl(tmp_path, "x", ["article"])
    crawl.covered("article", leads=["https://x.co/ref", "book: a title, p. 12", "https://x.co/ref", "article"])
    assert crawl.open_items() == ["https://x.co/ref", "book: a title, p. 12"]
    with pytest.raises(ValueError, match="2 items unaccounted"):
        crawl.finish()

    crawl = tool.Crawl(tmp_path, "x", ["article"])  # a second run still knows the leads
    assert crawl.open_items() == ["https://x.co/ref", "book: a title, p. 12"]
    crawl.covered("https://x.co/ref", leads=["https://x.co/deeper"])
    crawl.skipped("book: a title, p. 12", "not on our Drive, noted for the owner")
    with pytest.raises(ValueError, match="1 items unaccounted"):
        crawl.finish()
    crawl.covered("https://x.co/deeper", leads=["https://x.co/ref"])  # points back: nothing new
    result = crawl.finish()
    assert (result["total"], result["covered"], result["from_leads"], result["unaccounted"]) == (4, 3, 3, 0)
    assert json.loads((tmp_path / "progress.json").read_text())["total"] == 4


def test_items_covered_before_leads_were_asked_are_counted_and_can_say_them_later(tmp_path):
    (tmp_path / "crawl.json").write_text(json.dumps({"site": "x", "items": ["a", "b"]}))
    (tmp_path / "items.jsonl").write_text('{"item": "a", "skipped": ""}\n{"item": "b", "skipped": "empty"}\n')
    assert tool.totals(tmp_path)["leads_not_asked"] == 1
    crawl = tool.Crawl(tmp_path, "x", ["a", "b"])
    with pytest.raises(ValueError, match="still owes its leads"):
        crawl.leads_of("b", [])  # skipped: it was not read, so it gave nothing
    crawl.leads_of("a", ["ref"])
    with pytest.raises(ValueError, match="still owes its leads"):
        crawl.leads_of("a", [])
    assert tool.totals(tmp_path)["leads_not_asked"] == 0 and crawl.open_items() == ["ref"]
    with pytest.raises(ValueError, match="1 items unaccounted"):
        crawl.finish()


def test_a_lead_survives_a_second_crawl_open_on_the_same_folder(tmp_path):
    first, second = tool.Crawl(tmp_path, "x", ["p", "q"]), tool.Crawl(tmp_path, "x", ["p", "q"])
    first.covered("p", leads=["from p"])
    second.covered("q", leads=["from q"])
    for crawl in (first, second):
        with pytest.raises(ValueError, match="2 items unaccounted"):
            crawl.finish()
    second.covered("from p", leads=[])  # a lead the other one gave
    second.covered("from q", leads=[])
    assert second.finish()["from_leads"] == 2


def test_a_lead_given_on_a_first_partial_reading_stays_an_item(tmp_path):
    crawl = tool.Crawl(tmp_path, "x", [PAGE])
    crawl.covered(PAGE, ALL_READ | {"comments": {"read": 0, "of": None}}, leads=["a commenter"])
    crawl.covered(PAGE, ALL_READ, leads=[])
    with pytest.raises(ValueError, match="1 items unaccounted"):
        crawl.finish()
    assert tool.totals(tmp_path)["from_leads"] == 1


def test_a_skip_needs_a_reason_and_an_item_is_closed_once(tmp_path):
    crawl = tool.Crawl(tmp_path, "x", ["a"])
    with pytest.raises(ValueError, match="say why"):
        crawl.skipped("a", " ")
    crawl.covered("a", leads=[])
    with pytest.raises(ValueError, match="already reported"):
        crawl.covered("a", leads=[])


def test_an_item_that_was_never_listed_cannot_stand_in_for_one_that_was(tmp_path):
    crawl = tool.Crawl(tmp_path, "x", ["a"])
    with pytest.raises(ValueError, match="not one of"):
        crawl.covered("z", leads=[])


PAGE = "https://www.facebook.com/some.page"
ALL_READ = {part: {"read": 2, "of": 2} for part in tool.PARTS}
SOURCE = {"kind": "new_source", "url": PAGE, "confidence": "high", "title": "t", "what": "w", "why_useful": "y"}


def test_a_social_page_is_not_covered_without_saying_what_was_read(tmp_path):
    crawl = tool.Crawl(tmp_path, "fb", [PAGE])
    with pytest.raises(tool.BadFinding, match="posts, comments"):
        crawl.covered(PAGE, leads=[])
    with pytest.raises(tool.BadFinding, match="its comments$"):
        crawl.covered(PAGE, {part: account for part, account in ALL_READ.items() if part != "comments"}, leads=[])
    assert not crawl.done(PAGE)
    crawl.covered(PAGE, ALL_READ, leads=[])
    assert crawl.finish()["covered"] == 1 and not tool.partly_read(tmp_path)


def test_a_part_left_unread_keeps_the_source_open_until_it_is_read_or_explained(tmp_path):
    crawl = tool.Crawl(tmp_path, "fb", [PAGE])
    crawl.add(**LINK)
    crawl.covered(PAGE, ALL_READ | {"comments": {"read": 0, "of": None}}, leads=[])
    assert not crawl.done(PAGE)
    with pytest.raises(ValueError, match="say why not: .*some.page: comments"):
        crawl.finish()

    crawl = tool.Crawl(tmp_path, "fb", [PAGE])
    assert not crawl.done(PAGE)
    with pytest.raises(ValueError, match="read in part"):
        crawl.skipped(PAGE, "did not load")
    crawl.add(**{**LINK, "note": "worded otherwise"})
    crawl.add(**{**LINK, "url": "https://x.co/2", "wikitext": "[https://x.co/2 תגובה]"})
    crawl.covered(PAGE, ALL_READ | {"comments": {"read": 0, "of": None, "why": "closed to us"}}, leads=[])
    assert crawl.done(PAGE) and crawl.finish()["covered"] == 1
    assert list(tool.partly_read(tmp_path)) == [PAGE]
    assert len(tool.load(tmp_path / "findings.jsonl")[0]) == 2


@pytest.mark.parametrize("account", [
    {"read": 1}, {"read": 3, "of": 2}, {"read": -1, "of": 2}, {"read": True, "of": 1}, {"read": "all", "of": None}, "all",
    {"read": 1, "of": 2, "wy": "typo"},
])
def test_an_account_that_is_not_one_is_refused(account):
    with pytest.raises(tool.BadFinding, match="comments"):
        tool.clean_reading(PAGE, ALL_READ | {"comments": account})


def test_a_new_source_says_how_far_it_was_read(tmp_path):
    with pytest.raises(tool.BadFinding, match="missing reading"):
        tool.clean({**SOURCE, "site": "x"})
    with pytest.raises(tool.BadFinding, match="albums"):
        tool.clean({**SOURCE, "site": "x", "reading": {"posts": {"read": 1, "of": 9}}})
    crawl = tool.Crawl(tmp_path, "x", ["a"])
    archive = {**SOURCE, "url": "https://archive.example"}
    with pytest.raises(tool.BadFinding, match="say why .*issues"):
        crawl.add(**archive, reading={"issues": {"read": 3, "of": 40}})
    crawl.add(**archive, reading={"issues": {"read": 3, "of": 40, "why": "gets its own session"}})
    crawl.covered("a", leads=[])
    crawl.finish()
    assert list(tool.partly_read(tmp_path)) == ["https://archive.example"]


def test_a_new_source_from_before_the_account_still_loads(tmp_path):
    path = tmp_path / "findings.jsonl"
    path.write_text(json.dumps({**SOURCE, "site": "x"}), encoding="utf-8")
    rows, problems = tool.load(path)
    assert not problems and "NOT CHECKED" in rows[0]["reading"]["comments"]["why"]


def test_a_finding_from_a_social_page_brings_the_page_with_it(tmp_path):
    crawl = tool.Crawl(tmp_path, "fb", ["search: maccabi"])
    crawl.add(kind="other", url=PAGE + "/posts/1", confidence="high", title="t", what="w", why_useful="y")
    with pytest.raises(tool.BadFinding, match="Make that page an item"):
        crawl.covered("search: maccabi", leads=[])
    crawl.add(**SOURCE, reading=ALL_READ)
    crawl.covered("search: maccabi", leads=[])
    crawl.finish()


@pytest.mark.parametrize("url, social", [
    ("https://www.facebook.com/a", True), ("https://m.facebook.com/a", True), ("https://x.com/a", True),
    ("https://netflix.com/a", False), ("https://notfacebook.com/a", False), ("a", False),
    ("www.facebook.com/a", True), ("[1] a title", False),
])
def test_which_sites_are_social(url, social):
    assert tool.is_social(url) == social
