"""verify_page against a fake wiki: each thing it must fail on, and what must only be a note."""
import pytest
import requests

from maccabipediabot.maintenance import verify_page as tool

GAME = "כדורסל:01-02-2018 ז'לגיריס קובנה נגד מכבי תל אביב - יורוליג"
WITH_PRESS = [{"category": "משחקי_כדורסל_עם_עיתונות"}]
THUMB = "/images/thumb/a/ab/Clip.jpg/53px-Clip.jpg"


def red(title):
    return f'<a href="/index.php?title={title}&amp;action=edit&amp;redlink=1" class="new" title="x">x</a>'


class FakeImages:
    def __init__(self, broken=()):
        self.broken, self.asked = set(broken), []

    def problem(self, src):
        self.asked.append(src)
        return "HTTP 404" if src in self.broken else None


@pytest.fixture
def check(monkeypatch):
    """Run check_page on ``html``; ``before`` is the page as the edit found it."""
    def run(html, *, title="דף", namespace=0, base=5, before="", categories=(), broken=(), **kwargs):
        def fake_api(params):
            if params["action"] == "parse":
                text = before if "oldid" in params else html
                return {"parse": {"text": text, "categories": list(categories)}}
            if params.get("prop") == "imageinfo":
                return {"query": {"pages": [{"imageinfo": [{"url": "/images/a/ab/Clip.jpg"}]}]}}
            raise AssertionError(f"unexpected call {params}")
        monkeypatch.setattr(tool, "api_get", fake_api)
        info = tool.PageInfo(title=title, namespace=namespace, exists=True, is_redirect=False, base_revision=base)
        return tool.check_page(info, FakeImages(broken), {"עמודים עם ניווט עמודים ללא קישורים"}, **kwargs)
    return run


@pytest.mark.parametrize("html, wanted", [
    ('[[<div class="error">Error: unclosed string literal.</div>]]', "Error: unclosed string literal."),
    ('<strong class="error">שגיאה <b>בביטוי</b></strong> after', "error text: שגיאה בביטוי"),
    ('<strong class="error"><span class="scribunto-error" id="1">שגיאת לואה</span></strong>', "שגיאת לואה"),
    ("<p>Error: unclosed string literal.</p>", "unclosed string literal"),
    ("<p>{{קטלוג משחקים |תאריך=1</p>", "raw template text"),
    ('<div class="error"></div>', "an empty error box"),
])
def test_error_text_fails(check, html, wanted):
    result = check(html)
    assert len(result.failures) == 1 and wanted in result.failures[0]


def test_clean_page_passes(check):
    result = check('<p>2:1<br>text<img src="/images/a.png"></p><script>x = "{{"</script><pre>{{example}}</pre>')
    assert result.failures == [] and result.line() == "ok   דף"


def test_void_tags_do_not_stretch_an_error_box(check):
    assert check('<div class="error">bad<br><img src="/a.png">thing</div> fine').failures == ["error text: badthing"]


def test_braces_are_allowed_where_syntax_is_shown(check):
    assert check("<p>{{שיר}}</p>", namespace=10).failures == []


def test_only_a_red_link_the_edit_added_fails(check):
    result = check(red("%D7%99%D7%A9%D7%9F") + red("Added_page"), before=red("%D7%99%D7%A9%D7%9F"))
    assert result.failures == ["new red link: Added page"]
    assert result.notes == ["red links from before: ישן"]


def test_every_red_link_of_a_new_page_fails(check):
    assert check(red("A"), base=0).failures == ["new red link: A"]


def test_red_links_are_a_note_when_the_caller_did_not_edit(check):
    result = check(red("A"), base=None)
    assert result.failures == [] and result.notes == ["red links from before: A"]


def test_red_link_to_a_missing_file_is_named(check):
    link = '<a href="/index.php?title=Special:Upload&amp;wpDestFile=My_clip.jpg" class="new">x</a>'
    assert check(link, base=0).failures == ["new red link: My clip.jpg"]


def test_a_broken_thumbnail_fails_at_each_width(check):
    double = "/images/thumb/a/ab/Clip.jpg/106px-Clip.jpg"
    result = check(f'<img src="{THUMB}" srcset="{double} 2x">', broken=[double])
    assert result.failures == ["image HTTP 404: 106px-Clip.jpg"]


def test_a_file_page_checks_the_file_itself(check):
    assert check("", title="קובץ:Clip.jpg", namespace=6, broken=["/images/a/ab/Clip.jpg"]).failures \
        == ["image HTTP 404: Clip.jpg"]


@pytest.mark.parametrize("category", [
    "עמודים_עם_ניווט_עמודים_ללא_קישורים",  # known only from the live tree
    "משחקים_המכילים_אירוע_לא_תקין",
    "קטעי_עיתונות_עם_שיוך_לא_תקין_למשחק",
])
def test_an_error_category_fails(check, category):
    result = check("", categories=[{"category": category, "hidden": True}])
    assert result.failures == [f"error category: {category.replace('_', ' ')}"]


def test_tracking_categories_are_a_note(check):
    categories = [{"category": "משחקים_ללא_סיכום_משחק", "hidden": True}, {"category": "משחקים_רשמיים"},
                  {"category": "Pages_using_DynamicPageList3_parser_function", "hidden": True}]
    assert check("", categories=categories).notes == ["1 tracking categories"]
    assert check("", categories=categories, verbose=True).notes == ["tracking: משחקים ללא סיכום משחק"]


@pytest.mark.parametrize("category, has_media", [
    ("משחקי_כדורסל_עם_עיתונות", True), ("משחקים_עם_עיתון_המשחק", True), ("משחקי_כדורסל_עם_המשחק_המלא", True),
    ("משחקים_עם_תקציר_וידאו", True),
    ("משחקי_כדורסל_ללא_עיתונות", False), ("משחקים_ללא_וידאו_המשחק_המלא", False), ("משחקי_כדורסל_עם_כרזה", False),
])
def test_media_of_a_game_page(check, category, has_media):
    result = check("", title=GAME, base=0, categories=[{"category": category}])
    assert (result.failures == []) is has_media


def test_an_old_game_without_media_is_a_note_unless_required(check):
    assert check("", title=GAME).failures == []
    assert check("", title=GAME, require_media=True).failures == ["no newspaper clip and no video"]
    assert check("", title=GAME, require_media=True, categories=WITH_PRESS).failures == []
    assert check("", title="כדורסל:יד אליהו (אולם)", require_media=True).failures == []


class Reply:
    def __init__(self, status, content_type="image/png"):
        self.status_code, self.headers = status, {"Content-Type": content_type}


class FakeSession:
    def __init__(self, *replies):
        self.replies, self.asked = list(replies), []

    def head(self, url, **_):
        self.asked.append(url)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply


@pytest.mark.parametrize("replies, problem", [
    ([Reply(200)], None),
    ([Reply(404)], "HTTP 404"),
    ([Reply(200, "text/html")], "answers text/html"),
    ([Reply(508), Reply(200)], None),
    ([Reply(508)] * 3, "HTTP 508"),
    ([requests.ConnectionError()] * 3, "ConnectionError"),
])
def test_image_checker(monkeypatch, replies, problem):
    monkeypatch.setattr(tool.time, "sleep", lambda s: None)
    session = FakeSession(*replies)
    images = tool.ImageChecker("https://www.maccabipedia.co.il/api.php", session)
    assert images.problem(THUMB) == problem
    assert images.problem(THUMB) == problem  # asked once per run
    assert set(session.asked) == {f"https://www.maccabipedia.co.il{THUMB}"} and session.replies == []
    assert images.problem("https://img.youtube.com/x.jpg") is None


def test_load_infos_keeps_the_order_and_names_the_edit_before(monkeypatch):
    pages = [{"title": "חדש", "ns": 0, "revisions": [{"revid": 9, "parentid": 0}]},
             {"title": "ישן", "ns": 0, "revisions": [{"revid": 8, "parentid": 7}]},
             {"title": "אין", "ns": 0, "missing": True}]
    monkeypatch.setattr(tool, "api_get", lambda params: {"query": {"pages": pages}})
    infos = tool.load_infos(["ישן", "אין", "חדש"])
    assert [(i.title, i.exists, i.base_revision) for i in infos] \
        == [("ישן", True, 7), ("אין", False, None), ("חדש", True, 0)]
    assert [i.base_revision for i in tool.load_infos(["ישן", "חדש"], {"ישן": 3, "חדש": None})] == [3, None]


def test_edited_since_starts_from_the_first_edit_and_follows_pages(monkeypatch):
    answers = [{"query": {"usercontribs": [{"title": "א", "parentid": 30}, {"title": "ב", "parentid": 0}]},
                "continue": {"uccontinue": "x"}},
               {"query": {"usercontribs": [{"title": "א", "parentid": 20}]}}]
    monkeypatch.setattr(tool, "api_get", lambda params: answers.pop(0))
    assert tool.edited_since(3) == {"א": 20, "ב": 0}


@pytest.mark.parametrize("failures, code", [([], 0), (["bad"], 1)])
def test_exit_code(monkeypatch, capsys, failures, code):
    monkeypatch.setattr(tool, "error_category_names", set)
    monkeypatch.setattr(tool, "load_infos", lambda titles, bases: [tool.PageInfo("דף", 0, True, False, 1)])
    monkeypatch.setattr(tool, "check_page", lambda info, *a, **k: tool.Result(info.title, failures=list(failures)))
    assert tool.main(["דף"]) == code
    assert f"1 page(s), {1 - code} ok, {code} failed" in capsys.readouterr().out


def test_exit_code_when_the_wiki_does_not_answer(monkeypatch):
    def down(*_):
        raise requests.ConnectionError("down")
    monkeypatch.setattr(tool, "load_infos", down)
    assert tool.main(["דף"]) == 2
