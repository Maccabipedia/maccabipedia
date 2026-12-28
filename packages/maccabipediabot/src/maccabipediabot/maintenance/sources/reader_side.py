"""Opening a finding's source the way a reader would: it loads, it is about this game, it says
what the finding claims, and the photos of a gallery are really there."""
import hashlib
import io
import math
import re
import time
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from html import unescape
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import requests
from bs4 import BeautifulSoup
from bs4.element import PreformattedString
from PIL import Image, UnidentifiedImageError

from maccabipediabot.maintenance.sources import wayback_gate
from maccabipediabot.maintenance.sources.names import day_in, squash

OK = "ok"
WEAK = "weak"  # it holds up only in part: say so beside the row
FAIL = "fails"  # nothing is there: a dead page, a gallery with no photo
CANNOT_TELL = "NOT CHECKED"  # no answer, or this script cannot see the claim there. Not a no

USER_AGENT = "Mozilla/5.0 (compatible; source link check)"
_SITE_GAP_SECONDS = 1.0
_TRIES = 3
_COLOURS = {"צהוב", "אדום"}
_BESIDE = 60  # characters between a player's name and their minute
_SCORE = re.compile(r"\s*(\d+)\s*[:\-–]\s*(\d+)\s*")
_DATE_OR_TIME = re.compile(r"\d{1,4}[-./]\d\d?[-./]\d{1,4}|\d\d?:\d\d|\d\d? ב?(?:ינואר|פברואר|מרץ|מרס|אפריל|מאי|יוני|יולי|אוגוסט|ספטמבר|אוקטובר|נובמבר|דצמבר)")
_NEAR = 300  # characters between a value and the opponent's name
_MIN_PHOTO_SIDE = 200
_CAPTCHA_PAGE_TEXT = 600
_MAX_PHOTOS = 12  # opened per gallery, spread over it: the archive's pace is about one a second
_ARCHIVE = re.compile(r"(https?://web\.archive\.org/web/\d+)[a-z_]*/")
_GAME = re.compile(r"^[^:]+:(\d\d)-(\d\d)-(\d{4}) (.+?) נגד (.+?) - ")
_IMAGE_LINK = re.compile(r"\.(jpe?g|png|gif)(\?|$)", re.I)
_GALLERY_WORDS = re.compile(r"גלרי|תמונות")
_FINAL_LETTERS = "ךםןףץ"
_COMMON_HEBREW = {"של", "על", "מכבי", "עם", "אחרי"}  # none is a word when read backwards
_WORD = r"(?:[0-9A-Za-z:/.,'\-+%]*[0-9A-Za-z])?"
_LEFT_TO_RIGHT = re.compile(  # a Latin phrase with the number after it, or one number, score or date; read on the turned line
    rf"(?:[0-9]{_WORD} )?[A-Za-z]{_WORD}(?: [A-Za-z]{_WORD})*|[0-9]{_WORD}")
_IN_LINE_TAGS = {"a", "abbr", "b", "bdi", "bdo", "big", "em", "font", "i", "img", "nobr", "s", "small", "span", "strike",
                 "strong", "sub", "sup", "tt", "u"}  # every other tag starts a line of its own
_BRACKETS = str.maketrans("()[]{}<>", ")(][}{><")
_OUR_WORDS = {"דקה", "פנדל", "צהובים"}  # how a crawl words a value, not what the page must say
_COMMON_WORDS = {squash(w) for w in ("הפועל", "מכבי", "בני", "עירוני", "קבוצת", "נבחרת", "תל", "אביב", "fc")}


class Blocked(Exception):
    """The site refuses us. A person decides; nothing works around it."""


@dataclass(frozen=True)
class Verdict:
    status: str
    why: str = ""
    quote: str = ""


class Web:
    """Reads each address once: kept in a folder, at one pace per site."""

    def __init__(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        self._folder = folder
        self._session = requests.Session()
        self._session.headers["User-Agent"] = USER_AGENT
        self._last: dict[str, float] = defaultdict(float)

    def get(self, url: str) -> bytes | None:
        """The body; empty when the address is dead; None when the site did not answer (not kept,
        so the next run asks again)."""
        path = self._folder / (hashlib.sha1(url.encode()).hexdigest() + ".html")
        if not path.exists():
            body = self._fetch(url)
            if body is None:
                return None
            path.write_bytes(body)
        return path.read_bytes()

    def _fetch(self, url: str) -> bytes | None:
        archived = bool(_ARCHIVE.match(url))
        host = urlsplit(url).netloc
        for _ in range(_TRIES):
            if archived:
                wayback_gate.wait_turn()
            else:
                time.sleep(max(0.0, self._last[host] + _SITE_GAP_SECONDS - time.monotonic()))
                self._last[host] = time.monotonic()
            try:
                response = self._session.get(url, timeout=60)
            except requests.ConnectionError:
                if archived:
                    wayback_gate.note_refusal()
                continue
            except requests.RequestException:
                return None
            if response.status_code == 403 or _asks_for_captcha(response.content):
                raise Blocked(f"HTTP {response.status_code} or a captcha at {url}: stop and ask the owner")
            if response.status_code == 429:
                if not archived:
                    return None
                wayback_gate.note_refusal()
                continue
            if response.status_code >= 500:
                return None
            return response.content if response.status_code == 200 else b""
        return None


def _asks_for_captcha(body: bytes) -> bool:
    """The whole page is a captcha. A real page may load one for its comment form."""
    return b"captcha" in body.lower() and len(text_of(_html(body))) < _CAPTCHA_PAGE_TEXT


def as_captured(url: str, kind: str = "id_") -> str:
    """The archive's copy without its toolbar (``id_``), or as an image (``im_``)."""
    return _ARCHIVE.sub(rf"\1{kind}/", url, count=1)


def _html(body: bytes) -> str:
    for encoding in ("utf-8", "windows-1255"):
        try:
            return body.decode(encoding)
        except UnicodeDecodeError:
            continue
    return body.decode("utf-8", "replace")


def text_of(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "noscript"]):
        tag.decompose()
    text = unescape(soup.get_text("\n"))
    if _is_backwards(text):
        text = "\n".join(_turned(line) if re.search("[א-ת]", line) else line for line in _drawn_lines(soup))
    return re.sub(r"\s+", " ", text).strip()


def _is_backwards(text: str) -> bool:
    """Sites from before about 2005 stored each Hebrew line in the order it is drawn, so מכבי תל אביב is
    written ביבא לת יבכמ. No Hebrew word starts with a final letter, so words that do, and the commonest
    words reversed, give it away, also on a page of a few words. One answer for the whole page: on a page that mixes both, the smaller part
    is not matched."""
    words = re.findall("[א-ת]{2,}(?![א-ת\"״])", text)  # not the לע of לע"מ, a photo credit
    backwards = [word for word in words if word[0] in _FINAL_LETTERS or word[::-1] in _COMMON_HEBREW]
    forwards = sum(word[-1] in _FINAL_LETTERS or word in _COMMON_HEBREW for word in words)
    return len(set(backwards)) > 1 and len(backwards) > forwards


def _drawn_lines(soup: BeautifulSoup) -> list[str]:
    """The page's lines as a browser breaks them. A line has to be whole before it is turned: turning
    the pieces around a <font> one by one swaps who replaced whom."""
    for piece in soup.find_all(string=True):
        if not isinstance(piece, PreformattedString) and not piece.find_parent("pre"):  # a comment stays hidden
            piece.replace_with(re.sub(r"\s+", " ", piece))
    for tag in soup.find_all(lambda tag: tag.name not in _IN_LINE_TAGS):
        tag.insert_before("\n")
        tag.insert_after("\n")
    return [re.sub(r"\s+", " ", line).strip() for line in unescape(soup.get_text("")).split("\n")]


def _turned(line: str) -> str:
    """One line in reading order. Numbers, scores, dates and Latin words were stored the right way already."""
    return _LEFT_TO_RIGHT.sub(lambda run: run[0][::-1], line[::-1].translate(_BRACKETS))


def _game(finding: dict) -> tuple[date | None, str]:
    """(day, opponent) of the game the finding is about."""
    if match := _GAME.match(finding.get("game_page", "")):
        day, month, year, home, away = match.groups()
        return date(int(year), int(month), int(day)), away if "מכבי תל אביב" in home else home
    return day_in(finding.get("date")), str(finding.get("opponent", ""))


def says_date(text: str, day: date | None, *, exactly: bool = False) -> bool:
    """The day itself or, unless ``exactly``, the one after it, when the report is printed."""
    if not day:
        return False
    for near in (day,) if exactly else (day, day + timedelta(days=1)):
        year = rf"(?:{near.year}|{near.year % 100:02d})"
        if re.search(rf"(?<!\d)0?{near.day}[-./]0?{near.month}[-./]{year}(?!\d)|(?<!\d){near.isoformat()}(?!\d)", text):
            return True
    return False


def names_opponent(text: str, opponent: str) -> bool:
    words = [squash(w) for w in re.split(r"[\s\-]+", opponent)]
    telling = [w for w in words if len(w) >= 3 and w not in _COMMON_WORDS] or [squash(opponent)]
    squashed = squash(text)
    return any(w and w in squashed for w in telling)


def _number(number: str) -> str:
    """A pattern for a number as sites write it: 13000, 13,000, 13.000."""
    head, tail = number[:len(number) % 3], re.findall("...", number[len(number) % 3:])
    return rf"(?<!\d){'[,. ]?'.join(filter(None, [head, *tail]))}(?!\d)"


def _places(text: str, value: str) -> list[int]:
    """Where the page states the value; empty when this script cannot see all of it there."""
    if day := day_in(value):
        return [0] if says_date(text, day, exactly=True) else []
    if score := _SCORE.fullmatch(value):
        a, b = score.groups()
        return [m.start() for m in re.finditer(rf"(?<!\d)(?<!\d[:.\-]){a}\s*[:\-–]\s*{b}(?!\d|[:.\-]\d)", text)]
    text = _DATE_OR_TIME.sub(lambda m: " " * len(m[0]), text)  # the 30 of 30.1.2005 is not a minute
    numbers = [n.replace(",", "") for n in re.findall(r"\d{1,3}(?:,\d{3})+|\d+", value)]
    words = [w for w in re.findall(r"[א-תa-z][א-תa-z'\"׳״]*", value, re.I) if len(squash(w)) >= 2 and w not in _OUR_WORDS]
    spoken = [[m.start() for m in re.finditer(re.escape(w), text)] for w in words]
    counted = [[m.start() for m in re.finditer(_number(n), text)] for n in numbers]
    names = [found for word, found in zip(words, spoken) if word not in _COLOURS]
    if names:  # a number says something only beside the name it belongs to
        counted = [[p for p in places if any(abs(p - w) <= _BESIDE for found in names for w in found)] for places in counted]
    found = counted + spoken
    return found[0] if found and all(found) else []


def _name_and_number(value: str) -> bool:
    """Beside a name is not proof that the number is that player's: lists put the next one there too."""
    return bool(re.search(r"\d", value) and re.search("[א-תa-z]", value, re.I))


def _other_way_round(value: str) -> str:
    score = _SCORE.fullmatch(value)
    return f"{score[2]}:{score[1]}" if score else ""


def _quote(text: str, place: int) -> str:
    return "…" + text[max(place - 90, 0):place + 110].strip() + "…"


def images_of(finding: dict, html: str) -> list[str] | None:
    """A gallery's photos: the ones the crawl listed, or the image files the page links to. None
    when the finding is not a gallery."""
    if finding.get("images"):
        return list(finding["images"])
    if not _GALLERY_WORDS.search(str(finding.get("wikitext", ""))):
        return None
    links = [a["href"] for a in BeautifulSoup(html, "html.parser").find_all("a", href=True) if _IMAGE_LINK.search(a["href"])]
    base = as_captured(finding["url"], "")
    return list(dict.fromkeys(_archived(urljoin(_ARCHIVE.sub("", base), link), base) for link in links))


def _archived(image: str, page: str) -> str:
    prefix = _ARCHIVE.match(page)
    return f"{prefix[1]}/{image}" if prefix and not _ARCHIVE.match(image) else image


def _is_photo(body: bytes) -> bool:
    try:
        with Image.open(io.BytesIO(body)) as image:
            image.load()
            return max(image.size) >= _MIN_PHOTO_SIDE
    except (UnidentifiedImageError, OSError):
        return False


def _gallery(images: list[str], web: Web) -> Verdict:
    if not images:
        return Verdict(CANNOT_TELL, "a gallery with no photo addresses: list them in the finding's images")
    tried = images[::math.ceil(len(images) / _MAX_PHOTOS)]
    bodies = [web.get(as_captured(url, "im_")) for url in tried]
    good, silent = sum(bool(b) and _is_photo(b) for b in bodies), bodies.count(None)
    if silent and not good:
        return Verdict(CANNOT_TELL, f"{silent} of the {len(tried)} photos tried did not answer")
    said = f"{good} of the {len(tried)} photos tried load, the gallery has {len(images)}"
    return Verdict(OK if good == len(tried) else WEAK if good else FAIL, said)


def check(finding: dict, web: Web, wiki_score: str = "", *, score_agrees: bool = False) -> Verdict:
    """``wiki_score`` is the game's score on the wiki: a report of the game states it. Many sites write
    it the other way round, so that form counts only when the crawl read the score there and it agrees."""
    body = web.get(as_captured(finding["url"]))
    if body is None:
        return Verdict(CANNOT_TELL, "the site did not answer")
    html = _html(body)
    text = text_of(html)
    if not text:
        return Verdict(FAIL, "the page is dead or empty")
    images = images_of(finding, html)
    photos = _gallery(images, web) if images is not None else Verdict(OK)
    if photos.status in (FAIL, CANNOT_TELL):
        return photos
    if finding["kind"] not in ("field", "article_link", "missing_game"):
        return Verdict(WEAK, "the page loads; what it says was not checked", text[:200])
    day, opponent = _game(finding)
    dated, named = says_date(text, day), names_opponent(text, opponent)
    seen = f"the page {'names' if named else 'does not name'} the opponent and {'gives' if dated else 'does not give'} the date"
    seen = "; ".join(filter(None, (seen, photos.why)))
    value = str(finding.get("site_value") or finding.get("score") or "")
    places = _places(text, value) if value else []
    turned = not places and _places(text, _other_way_round(value)) if value else []
    if turned:
        places, seen = turned, f"the page writes the score the other way round: check who won; {seen}"
    if value and not places:
        return Verdict(CANNOT_TELL, f"{value!r} was not found on the page, look by eye; {seen}")
    quote = _quote(text, places[0]) if places else text[:200]
    if not (dated or named):
        return Verdict(CANNOT_TELL, f"{seen}: another game, or another language?", quote)
    near = not value or any(names_opponent(text[max(p - _NEAR, 0):p + _NEAR], opponent) for p in places)
    if finding["kind"] == "article_link" and not photos.why and not (wiki_score and _places(text, wiki_score)):
        if not (wiki_score and _places(text, _other_way_round(wiki_score))):
            return Verdict(WEAK, f"it does not state the game's score, is it about this game? {seen}", quote)
        if not score_agrees:
            return Verdict(WEAK, f"it states the score the other way round, is it about this game? {seen}", quote)
    if _name_and_number(value):
        return Verdict(WEAK, f"the number is near the name, check that it belongs to it; {seen}", quote)
    if dated and named and near and not turned and photos.status == OK:
        return Verdict(OK, seen, quote)
    return Verdict(WEAK, seen if near else f"{seen}; the value is far from the opponent's name", quote)
