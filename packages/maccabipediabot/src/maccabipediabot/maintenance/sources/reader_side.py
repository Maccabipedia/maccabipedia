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
from PIL import Image, UnidentifiedImageError

from maccabipediabot.maintenance.sources import wayback_gate
from maccabipediabot.maintenance.sources.names import digits, squash

OK = "ok"
WEAK = "weak"  # it loads, but does not clearly name this game
FAIL = "fails"
CANNOT_OPEN = "NOT CHECKED"

USER_AGENT = "Mozilla/5.0 (compatible; source link check)"
_SITE_GAP_SECONDS = 1.0
_TRIES = 3
_NEAR = 300  # characters between a value and the opponent's name
_MIN_PHOTO_SIDE = 200
_MAX_PHOTOS = 12  # opened per gallery, spread over it: the archive's pace is about one a second
_ARCHIVE = re.compile(r"(https?://web\.archive\.org/web/\d+)[a-z_]*/")
_GAME = re.compile(r"^[^:]+:(\d\d)-(\d\d)-(\d{4}) (.+?) נגד (.+?) - ")
_IMAGE_LINK = re.compile(r"\.(jpe?g|png|gif)(\?|$)", re.I)
_GALLERY_WORDS = re.compile(r"גלרי|תמונות")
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
            if response.status_code == 403 or b"captcha" in response.content[:5000].lower():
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
    return re.sub(r"\s+", " ", unescape(soup.get_text(" "))).strip()


def _game(finding: dict) -> tuple[date | None, str]:
    """(day, opponent) of the game the finding is about."""
    if match := _GAME.match(finding.get("game_page", "")):
        day, month, year, home, away = match.groups()
        return date(int(year), int(month), int(day)), away if "מכבי תל אביב" in home else home
    match = re.search(r"(\d{4})-(\d\d)-(\d\d)", str(finding.get("date", "")))
    return date(*map(int, match.groups())) if match else None, str(finding.get("opponent", ""))


def says_date(text: str, day: date | None) -> bool:
    """The day itself or the one after it, when the report is printed."""
    if not day:
        return False
    for near in (day, day + timedelta(days=1)):
        year = rf"(?:{near.year}|{near.year % 100:02d})"
        if re.search(rf"(?<!\d)0?{near.day}[-./]0?{near.month}[-./]{year}(?!\d)|(?<!\d){near.isoformat()}(?!\d)", text):
            return True
    return False


def names_opponent(text: str, opponent: str) -> bool:
    words = [squash(w) for w in re.split(r"[\s\-]+", opponent)]
    telling = [w for w in words if len(w) >= 3 and w not in _COMMON_WORDS] or [squash(opponent)]
    squashed = squash(text)
    return any(w and w in squashed for w in telling)


def _places(text: str, value: str) -> list[int]:
    """Where the page states the value: its number, or every word of it that is a name."""
    number = digits(value)
    if len(number) >= 3 and not re.search(r"[א-תa-z]", value, re.I):
        pattern = r"[,.: ]?".join(number)
        return [m.start() for m in re.finditer(rf"(?<!\d){pattern}(?!\d)", text)]
    words = [w for w in re.findall(r"[א-תa-z][א-תa-z'\"׳״]*", value, re.I) if len(squash(w)) >= 2]
    found = [text.find(w) for w in words]
    return [min(found)] if words and min(found) >= 0 else []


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
        return Verdict(CANNOT_OPEN, "a gallery with no photo addresses: list them in the finding's images")
    tried = images[::math.ceil(len(images) / _MAX_PHOTOS)]
    bodies = [web.get(as_captured(url, "im_")) for url in tried]
    good, silent = sum(bool(b) and _is_photo(b) for b in bodies), bodies.count(None)
    if silent and not good:
        return Verdict(CANNOT_OPEN, f"{silent} of the {len(tried)} photos tried did not answer")
    said = f"{good} of the {len(tried)} photos tried load, the gallery has {len(images)}"
    return Verdict(OK if good == len(tried) else WEAK if good else FAIL, said)


def check(finding: dict, web: Web) -> Verdict:
    body = web.get(as_captured(finding["url"]))
    if body is None:
        return Verdict(CANNOT_OPEN, "the site did not answer")
    html = _html(body)
    text = text_of(html)
    if not text:
        return Verdict(FAIL, "the page is dead or empty")
    images = images_of(finding, html)
    photos = _gallery(images, web) if images is not None else Verdict(OK)
    if photos.status in (FAIL, CANNOT_OPEN):
        return photos
    if finding["kind"] not in ("field", "article_link", "missing_game"):
        return Verdict(OK, "the page loads; what it says was not checked")
    day, opponent = _game(finding)
    dated, named = says_date(text, day), names_opponent(text, opponent)
    seen = f"the page {'names' if named else 'does not name'} the opponent and {'gives' if dated else 'does not give'} the date"
    seen = "; ".join(filter(None, (seen, photos.why)))
    value = str(finding.get("site_value") or finding.get("score") or "")
    places = _places(text, value) if value else []
    if value and not places:
        return Verdict(FAIL, f"{value!r} is not on the page; {seen}")
    quote = _quote(text, places[0]) if places else text[:200]
    near = not value or any(names_opponent(text[max(p - _NEAR, 0):p + _NEAR], opponent) for p in places)
    if not (dated or named):
        return Verdict(FAIL if not value else WEAK, seen, quote)
    if dated and named and near and photos.status == OK:
        return Verdict(OK, seen, quote)
    return Verdict(WEAK, seen if near else f"{seen}; the value is far from the opponent's name", quote)
