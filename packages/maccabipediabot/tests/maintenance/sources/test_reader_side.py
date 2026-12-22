"""Opening a source: does it load, is it about this game, are a gallery's photos there."""
import io

import pytest
import requests
from PIL import Image

from maccabipediabot.maintenance.sources import reader_side as tool

GAME = "משחק:30-01-2005 מכבי תל אביב נגד הפועל חיפה - ליגת העל"
URL = "https://web.archive.org/web/20050209231347/http://www.old.co.il/game.asp?id=1"
REPORT = "<html><script>9,999</script>מכבי ניצחה את הפועל חיפה 0:1 ביום 30.1.2005 לעיני 13,000 צופים</html>"


class FakeWeb:
    def __init__(self, bodies):
        self.bodies, self.asked = bodies, []

    def get(self, url):
        self.asked.append(url)
        return next((body for part, body in self.bodies.items() if part in url), None)


def photo(side=400):
    file = io.BytesIO()
    Image.new("RGB", (side, side // 2)).save(file, "PNG")
    return file.getvalue()


def field(value, body=REPORT):
    return tool.check({"kind": "field", "url": URL, "game_page": GAME, "site_value": value}, FakeWeb({"game.asp": body.encode()}))


def test_a_value_on_a_page_about_the_game():
    verdict = field("13,000")
    assert verdict.status == tool.OK and "13,000 צופים" in verdict.quote


@pytest.mark.parametrize("value, body, status", [
    ("9,999", REPORT, tool.FAIL),  # only in a script
    ("13,000", "מכבי נתניה 13,000 צופים", tool.WEAK),
    ("13,000", "", tool.FAIL),
    ("13,000", "13,000 צופים" + " מילים" * 200 + "הפועל חיפה 30.1.2005", tool.WEAK),  # far from the opponent
])
def test_a_value_that_does_not_hold_up(value, body, status):
    assert field(value, body).status == status


def test_a_link_to_another_game_fails():
    link = {"kind": "article_link", "url": URL, "game_page": GAME, "wikitext": f"[{URL} סיקור]"}
    assert tool.check(link, FakeWeb({"game.asp": REPORT.encode()})).status == tool.OK
    assert tool.check(link, FakeWeb({"game.asp": "הפועל באר שבע 1.1.2001".encode()})).status == tool.FAIL
    assert tool.check(link, FakeWeb({})).status == tool.CANNOT_OPEN


@pytest.mark.parametrize("bodies, status", [
    ({"a.jpg": photo(), "b.jpg": photo()}, tool.OK),
    ({"a.jpg": photo(), "b.jpg": b""}, tool.WEAK),
    ({"a.jpg": b"<html>404", "b.jpg": b""}, tool.FAIL),
    ({"a.jpg": photo(40), "b.jpg": photo(40)}, tool.FAIL),  # placeholders
    ({}, tool.CANNOT_OPEN),
])
def test_a_gallery_is_only_as_good_as_its_photos(bodies, status):
    page = REPORT.replace("</html>", '<a href="/pics/a.jpg">1</a><a href="/pics/b.jpg">2</a></html>')
    web = FakeWeb({"game.asp": page.encode(), **bodies})
    gallery = {"kind": "article_link", "url": URL, "game_page": GAME, "wikitext": f"[{URL} גלריית תמונות מהמשחק]"}
    assert tool.check(gallery, web).status == status
    assert web.asked[1] == "https://web.archive.org/web/20050209231347im_/http://www.old.co.il/pics/a.jpg"


def test_a_gallery_with_no_photo_addresses_is_not_checked():
    gallery = {"kind": "article_link", "url": URL, "game_page": GAME, "wikitext": f"[{URL} גלריית תמונות]"}
    assert tool.check(gallery, FakeWeb({"game.asp": REPORT.encode()})).status == tool.CANNOT_OPEN


class Answer:
    def __init__(self, status, content=b"x"):
        self.status_code, self.content = status, content


def web_with(tmp_path, monkeypatch, *answers):
    web, left = tool.Web(tmp_path), list(answers)
    refusals = []
    monkeypatch.setattr(tool.wayback_gate, "wait_turn", lambda: None)
    monkeypatch.setattr(tool.wayback_gate, "note_refusal", lambda: refusals.append(1))

    def get(url, timeout):
        answer = left.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return answer
    monkeypatch.setattr(web._session, "get", get)
    return web, refusals


def test_web_keeps_pages_and_dead_links_but_not_silence(tmp_path, monkeypatch):
    web, _ = web_with(tmp_path, monkeypatch, Answer(200, b"hello"), Answer(404), Answer(503), Answer(200, b"back"))
    assert web.get(URL) == web.get(URL) == b"hello"
    assert web.get(URL + "2") == web.get(URL + "2") == b""
    assert web.get(URL + "3") is None
    assert web.get(URL + "3") == b"back"


def test_web_tells_the_gate_about_a_refusal_and_stops_at_a_block(tmp_path, monkeypatch):
    web, refusals = web_with(tmp_path, monkeypatch, requests.ConnectionError(), Answer(429), Answer(200, b"ok"), Answer(403))
    assert web.get(URL) == b"ok" and len(refusals) == 2
    with pytest.raises(tool.Blocked):
        web.get(URL + "2")
