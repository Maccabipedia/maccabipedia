"""Comparing Hebrew names and numbers as different sites write them."""
import re
from difflib import SequenceMatcher

# Letters that sites swap when they write the same name.
_SAME_SOUND = str.maketrans({"ף": "ב", "פ": "ב", "ך": "כ", "ק": "כ", "ם": "מ", "ן": "נ", "ץ": "צ", "ט": "ת", "ז": "ס"})
_SAME_START = str.maketrans({"ע": "א", "ו": "ב", "ש": "ס"})
_QUOTES = "\"'׳״`´’"
_ALIKE = 0.75
_ROUNDING = 0.02


def squash(value: object) -> str:
    """Without spaces, quotes, punctuation and the vowel letters ו and י."""
    return re.sub(rf"[\s/|,:.\-–־(){_QUOTES}וי]", "", str(value or "")).lower()


def _sound(word: str) -> str:
    word = re.sub(r"[׳`´’]", "'", word).replace("ג'", "ז").replace("ז'", "ז").replace("צ'", "צ").replace("וו", "ב")
    return re.sub(rf"[{_QUOTES}.\-–־()ויאה]", "", word.translate(_SAME_SOUND))


def _start(word: str) -> str:
    return re.sub(rf"[{_QUOTES}.]", "", word)[:1].translate(_SAME_SOUND).translate(_SAME_START)


def _words(name: str) -> list[str]:
    return [w for w in re.split(r"[\s\-–־]+|(?<=\.)", name) if re.search(r"\w", w)]


def same_person(theirs: str, ours: str) -> bool:
    """The surnames sound alike, and so do the first letters of the first names when both are there."""
    a, b = _words(theirs), _words(ours)
    if not a or not b:
        return False
    # ז'אן and ג'אן are one name, so initials are compared only when neither has a geresh.
    if len(a) > 1 and len(b) > 1 and not any(re.search(r"^.[׳'`]", w) for w in (a[0], b[0])) and _start(a[0]) != _start(b[0]):
        return False
    last, words = _sound(a[-1]), [_sound(w) for w in b]
    if any(last == w or (min(len(last), len(w)) >= 3 and SequenceMatcher(None, last, w).ratio() >= _ALIKE)
           for w in words if last and w):
        return True
    rest = "".join(_sound(w) for w in a[1:] or a)
    return len(rest) >= 3 and rest in "".join(words)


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
