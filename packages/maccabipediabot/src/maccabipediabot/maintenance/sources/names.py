"""Comparing Hebrew names and numbers as different sites write them."""
import re
from datetime import date
from difflib import SequenceMatcher
from html import unescape

# Letters that sites swap when they write the same name.
_SAME_SOUND = str.maketrans({"ף": "ב", "פ": "ב", "ך": "כ", "ק": "כ", "ם": "מ", "ן": "נ", "ץ": "צ", "ט": "ת", "ז": "ס"})
_SAME_START = str.maketrans({"ע": "א", "ו": "ב", "ש": "ס"})
_QUOTES = "\"'׳״`´’"
_PREFIX = "אבו|בן|אל|דה"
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


def _alike(theirs: str, ours: str, *, loosely: bool = False) -> bool:
    a, b = _folded(theirs), _folded(ours)
    x, y = (re.sub("[ויאה]", "", w) for w in (a, b))
    if min(len(x), len(y)) >= 3:
        return SequenceMatcher(None, x, y).ratio() >= _ALIKE
    # Too few consonants for a near match to prove anything: לוי and לוין, אבי and אביב.
    return a == b or (loosely and SequenceMatcher(None, a, b).ratio() > _ALIKE)


def _readings(name: str) -> list[list[str]]:
    """The name's words, with בן and the like joined to the surname. A name that starts with one is
    read both ways: בן is a first name in בן סהר and part of the surname in בן חיים."""
    name = re.sub(rf"(?<=[\s\-–־.])({_PREFIX})[\s\-–־]+(?=\w)", r"\1", name.strip())
    joined = re.sub(rf"^({_PREFIX})[\s\-–־]+(?=\w)", r"\1", name)
    return [[w for w in re.split(r"[\s\-–־]+|(?<=\.)", n) if re.search(r"\w", w)] for n in dict.fromkeys((name, joined))]


def _same_first_name(theirs: str, ours: str) -> bool:
    a, b = _folded(theirs), _folded(ours)
    if len(a) == 1 or len(b) == 1:  # an initial
        return a[:1].translate(_SAME_START) == b[:1].translate(_SAME_START)
    return _alike(theirs, ours)


def same_person(theirs: str, ours: str) -> bool:
    """The surnames sound alike, and so do the first names when both are there."""
    return any(_same_words(a, b) for a in _readings(theirs) for b in _readings(ours))


def _same_words(a: list[str], b: list[str]) -> bool:
    if not a or not b:
        return False
    if len(a) > 1 and len(b) > 1 and not _same_first_name(a[0], b[0]):
        return False
    return any(_alike(a[-1], w) for w in b[1:] or b)


def maybe_same_person(theirs: str, ours: str) -> bool:
    """They share a name, but not enough to call them one person: a nickname, or a brother."""
    return any(_alike(a[-1], w, loosely=True) for a in _readings(theirs) if a for b in _readings(ours) for w in b)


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
