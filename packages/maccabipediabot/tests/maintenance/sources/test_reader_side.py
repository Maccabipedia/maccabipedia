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
    ("9,999", REPORT, tool.CANNOT_TELL),  # only in a script
    ("9,000 צופים", REPORT, tool.CANNOT_TELL),  # the word is there, the number is not
    ("13,000", "מכבי נתניה 13,000 צופים", tool.CANNOT_TELL),
    ("13,000", "", tool.FAIL),
    ("13,000", "13,000 צופים" + " מילים" * 200 + "הפועל חיפה 30.1.2005", tool.WEAK),  # far from the opponent
])
def test_a_value_that_does_not_hold_up(value, body, status):
    assert field(value, body).status == status


def test_a_link_that_does_not_name_the_game_is_neither_passed_nor_dropped():
    link = {"kind": "article_link", "url": URL, "game_page": GAME, "wikitext": f"[{URL} סיקור]"}
    report = REPORT + " תוצאה 2:1"
    web = FakeWeb({"game.asp": report.encode()})
    assert tool.check(link, web, "2:1").status == tool.OK
    assert tool.check(link, web, "1:2").status == tool.WEAK  # a preview may quote an older game
    assert tool.check(link, web, "1:2", score_agrees=True).status == tool.OK
    for text, score in ((REPORT, "1:2"), (report, "3:0"), (report, "")):  # a round-up names the opponent and the date too
        assert tool.check(link, FakeWeb({"game.asp": text.encode()}), score).status == tool.WEAK
    assert tool.check(link, FakeWeb({"game.asp": "הפועל באר שבע 1.1.2001".encode()})).status == tool.CANNOT_TELL
    assert tool.check(link, FakeWeb({})).status == tool.CANNOT_TELL


@pytest.mark.parametrize("bodies, status", [
    ({"a.jpg": photo(), "b.jpg": photo()}, tool.OK),
    ({"a.jpg": photo(), "b.jpg": b""}, tool.WEAK),
    ({"a.jpg": b"<html>404", "b.jpg": b""}, tool.FAIL),
    ({"a.jpg": photo(40), "b.jpg": photo(40)}, tool.FAIL),  # placeholders
    ({}, tool.CANNOT_TELL),
])
def test_a_gallery_is_only_as_good_as_its_photos(bodies, status):
    page = REPORT.replace("</html>", '<a href="/pics/a.jpg">1</a><a href="/pics/b.jpg">2</a></html>')
    web = FakeWeb({"game.asp": page.encode(), **bodies})
    gallery = {"kind": "article_link", "url": URL, "game_page": GAME, "wikitext": f"[{URL} גלריית תמונות מהמשחק]"}
    assert tool.check(gallery, web).status == status
    assert web.asked[1] == "https://web.archive.org/web/20050209231347im_/http://www.old.co.il/pics/a.jpg"


def test_a_gallery_with_no_photo_addresses_is_not_checked():
    gallery = {"kind": "article_link", "url": URL, "game_page": GAME, "wikitext": f"[{URL} גלריית תמונות]"}
    assert tool.check(gallery, FakeWeb({"game.asp": REPORT.encode()})).status == tool.CANNOT_TELL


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


@pytest.mark.parametrize("value, says", [
    ("1:0", "תוצאה 1:0"), ("98:62", "98-62"), ("98:62", "98 : 62"), ("2005-01-30", ""), ("80", "80 צופים"), ("13000", "13,000"),
    ("1:0", "ניצחה 1:0. בדקה הראשונה פיגרה 0:1 ועוד"), ("1:0", "ניצחה 1:0."),
])
def test_a_value_is_found_however_the_site_writes_it(value, says):
    assert field(value, f"הפועל חיפה 30.1.2005 {says}").status == tool.OK


@pytest.mark.parametrize("value, says", [("1:0", "11:0"), ("1:0", "21:00"), ("80", "1980"), ("2005-01-30", "31.1.2005"), ("זיתוני - דקה 32", "זיתוני 29"), ("זיתוני - דקה 30", "זיתוני 29"), ("זיתוני - דקה 45", "זיתוני 29, בשעה 20:45")])
def test_a_value_that_only_looks_like_it(value, says):
    text = f"הפועל חיפה {says}" + ("" if value.startswith("2005") else " 30.1.2005")
    assert field(value, text).status == tool.CANNOT_TELL


def test_a_missing_game_with_half_a_date_does_not_stop_the_run():
    game = {"kind": "missing_game", "url": URL, "date": "1968-00-00", "opponent": "הפועל חיפה", "score": "2:1"}
    assert tool.check(game, FakeWeb({"game.asp": "הפועל חיפה 2:1".encode()})).status == tool.WEAK


def test_a_page_that_loads_a_captcha_script_is_not_a_block(tmp_path, monkeypatch):
    real = b"<script src=recaptcha/api.js></script>" + b"report " * 200
    web, _ = web_with(tmp_path, monkeypatch, Answer(200, real), Answer(200, b"please solve the captcha"))
    assert web.get(URL) == real
    with pytest.raises(tool.Blocked):
        web.get(URL + "2")


def test_a_score_the_other_way_round_is_left_to_a_person():
    verdict = field("3:1", "הפועל חיפה 30.1.2005 מכבי הפסידה 1:3")
    assert verdict.status == tool.WEAK and "who won" in verdict.why


@pytest.mark.parametrize("value, says, status", [
    ("זיתוני - דקה 26", "זיתוני הבקיע (26)", tool.WEAK),
    ("זיתוני - 30", "שערים: זיתוני 29, אלי כהן 30", tool.WEAK),  # the next player's minute
    ("אורן זיתוני - צהוב 33", "אורן זיתוני הצטיין מאוד לאורך כל המשחק והיה השחקן הטוב על המגרש. ברוך דגו קיבל כרטיס צהוב בדקה 33", tool.CANNOT_TELL),
])
def test_a_number_beside_a_name_is_never_a_full_pass(value, says, status):
    assert field(value, f"הפועל חיפה 30.1.2005 {says}").status == status


def test_a_page_stored_in_drawing_order_is_read_like_any_other():
    page = "<html><p>30.1.2005 םויב הפיח לעופה לע 3-1 החצינ יבכמ</p><p>םיפוצ 13,000 יניעל (רצק) יבכמ לש</p></html>"
    assert tool.text_of(page) == "מכבי ניצחה 3-1 על הפועל חיפה ביום 30.1.2005 של מכבי (קצר) לעיני 13,000 צופים"
    assert field("13,000", page).status == tool.OK


def test_a_drawn_line_is_turned_whole_across_its_tags_and_source_newlines():
    page = """<html><p>יבכמ לש קחשמה חוד</p><table><tr><td><b>.66-ה הקדב</b> ןהכ ןועמש
        תא <font color="blue">ףילחה</font> יול ןד</td></tr></table>רצ<br>west side ultras תריש</html>"""
    assert tool.text_of(page) == "דוח המשחק של מכבי דן לוי החליף את שמעון כהן בדקה ה-66. צר שירת west side ultras"


def _drawn(body: str) -> str:
    return f"<html><p>יבכמ לש קחשמה חוד</p>{body}</html>"


@pytest.mark.parametrize("body, reads", [
    ("<!-- 13,000 --><p>ףוס</p>", "סוף"),
    ("<select><option>1</option><option>2</option></select>", "1 2"),
    ("<pre>הנושאר הרוש\nהינש הרוש</pre>", "שורה ראשונה שורה שניה"),
    ("<p>ל Euro 2004 תומדקומ</p>", "מוקדמות Euro 2004 ל"),
])
def test_what_a_drawn_page_must_not_mix_up(body, reads):
    assert tool.text_of(_drawn(body)) == f"דוח המשחק של מכבי {reads}"


@pytest.mark.parametrize("page", ['<p>גלריה: מכבי חיפה 1969</p><p>לע"מ</p><p>לע"מ</p>', "<p>מכבי חיפה 1969</p><p>לע</p><p>לע</p><p>לע</p>"])
def test_a_repeated_photo_credit_does_not_turn_a_page(page):
    assert "מכבי חיפה 1969" in tool.text_of(page)


def test_a_short_page_with_none_of_the_common_words_is_turned_too():
    page = "<html><p>2001 תונומת</p><p>ןהכ ןריל</p><p>ןמגרות רימע</p></html>"
    assert tool.text_of(page) == "תמונות 2001 לירן כהן עמיר תורגמן"


def test_one_word_that_also_reads_backwards_does_not_turn_a_page():
    assert "הפועל חיפה 3-1" in tool.text_of("<p>תא 12 שורה 5, תא 13, 30.1.2005 הפועל חיפה 3-1</p>")
