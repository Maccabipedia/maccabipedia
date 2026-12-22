"""Comparing Hebrew names and numbers as different sites write them."""
import re
from datetime import date
from difflib import SequenceMatcher
from html import unescape

# Letters that sites swap when they write the same name.
_SAME_SOUND = str.maketrans({"ף": "ב", "פ": "ב", "ך": "כ", "ק": "כ", "ם": "מ", "ן": "נ", "ץ": "צ", "ט": "ת", "ז": "ס"})
_SAME_START = str.maketrans({"ע": "א", "ו": "ב", "ש": "ס"})
_QUOTES = "\"'׳״`´’"
_ALIKE = 0.75
_ROUNDING = 0.02


def squash(value: object) -> str:
    """Without spaces, quotes, punctuation and the vowel letters ו and י."""
    return re.sub(rf"[\s/|,:.\-–־(){_QUOTES}וי]", "", str(value or "")).lower()


def _folded(word: str) -> str:
    """One spelling for letters and pairs that sound the same, without quotes."""
    word = re.sub(r"[׳`´’]", "'", word)
    for written, heard in (("ג'", "ז"), ("ז'", "ז"), ("צ'", "צ"), ("וו", "ב")):
        word = word.replace(written, heard)
    return re.sub(rf"[{_QUOTES}.\-–־()]", "", word.translate(_SAME_SOUND))


def _alike(theirs: str, ours: str) -> bool:
    a, b = _folded(theirs), _folded(ours)
    x, y = (re.sub("[ויאה]", "", w) for w in (a, b))
    if min(len(x), len(y)) >= 3:
        return SequenceMatcher(None, x, y).ratio() >= _ALIKE
    # Too few consonants to tell לוי from אלי: the vowel letters count too.
    return SequenceMatcher(None, a, b).ratio() > _ALIKE


def _words(name: str) -> list[str]:
    name = re.sub(r"(?<!\w)(אבו|בן|אל|דה)[\s\-–־]+(?=\w)", r"\1", name)  # part of the surname
    return [w for w in re.split(r"[\s\-–־]+|(?<=\.)", name) if re.search(r"\w", w)]


def _same_first_name(theirs: str, ours: str) -> bool:
    a, b = _folded(theirs), _folded(ours)
    if len(a) == 1 or len(b) == 1:  # an initial
        return a[:1].translate(_SAME_START) == b[:1].translate(_SAME_START)
    return _alike(theirs, ours)


def same_person(theirs: str, ours: str) -> bool:
    """The surnames sound alike, and so do the first names when both are there."""
    a, b = _words(theirs), _words(ours)
    if not a or not b:
        return False
    if len(a) > 1 and len(b) > 1 and not _same_first_name(a[0], b[0]):
        return False
    return any(_alike(a[-1], w) for w in b[1:] or b)


def maybe_same_person(theirs: str, ours: str) -> bool:
    """They share a name, but not enough to call them one person: a nickname, or a brother."""
    a, b = _words(theirs), _words(ours)
    return bool(a and b) and any(_alike(a[-1], w) for w in b)


def unescape_entities(text: str) -> str:
    """``&quot;`` and the like. Not ``html.unescape``: it also turns ``&section=2`` in an address into ``§ion=2``."""
    return re.sub(r"&(?:#\d+|#x[\da-f]+|\w+);", lambda m: unescape(m[0]), text, flags=re.I)


def day_in(value: object) -> date | None:
    """The full date a text gives, year first or day first."""
    value = str(value or "")
    if m := re.search(r"(\d{4})-(\d\d?)-(\d\d?)", value):
        year, month, day = map(int, m.groups())
    elif m := re.search(r"(\d\d?)[-./](\d\d?)[-./](\d{4})", value):
        day, month, year = map(int, m.groups())
    else:
        return None
    try:
        return date(year, month, day)
    except ValueError:
        return None


def digits(value: object) -> str:
    return re.sub(r"\D", "", str(value or ""))


def same_number(theirs: str, ours: str) -> bool:
    """Equal, or one is the other rounded to hundreds or more (16,500 for 16,472)."""
    a, b = digits(theirs), digits(ours)
    if not a or not b:
        return False
    x, y = int(a), int(b)
    rounded = any(n % 100 == 0 for n in (x, y)) and abs(x - y) <= _ROUNDING * max(x, y)
    return x == y or rounded
