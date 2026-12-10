"""Find the game a media file is tagged with, and rewrite that tag.

A file names its game in a template parameter: ``שיוך משחק=`` for press,
``משחק=`` for posters, photos, programmes and scarves, ``שם עמוד המשחק=`` for tifo.
Game pages and their galleries look the file up by an exact title in Cargo, so the
value must be the game page's current title, written exactly. A value that names a
redirect, or is written with a stray space, underscore, ``[[...]]``, an HTML entity
or an invisible direction mark, drops the file off the game page without any error.
"""
import html
import re
from dataclasses import dataclass

GAME_PREFIXES = ("משחק", "כדורסל", "כדורעף")

# Invisible direction marks that editors paste in from Hebrew text.
_DIRECTION_MARKS = "‎‏‪‫‬‭‮"
_PREFIX = "|".join(GAME_PREFIXES)
# A parameter whose value is a game title, in any of the forms editors have written:
# bare, wrapped in [[...]] (with or without a label), with spaces or underscores after
# the colon, or behind direction marks. The value ends at the next | } or newline,
# except inside [[...]], where it runs to the closing ]].
_TAG_RE = re.compile(
    r"\|(?P<param>[^=|{}\n]*?)=\s*(?P<value>"
    rf"\[\[[{_DIRECTION_MARKS}\s]*(?:{_PREFIX})[\s_]*:[^\]\n]*\]\]"
    rf"|[{_DIRECTION_MARKS}]*(?:{_PREFIX})[\s_]*:[\s_]*\d[^|}}\n]*"
    r")"
)
_LINK_RE = re.compile(r"^\[\[([^|\]]*)(?:\|[^\]]*)?\]\]$")
_DATE_RE = re.compile(r":(\d{2})-(\d{2})-(\d{4}) ")


@dataclass(frozen=True)
class GameTag:
    param: str
    raw: str  # the value exactly as written
    title: str  # the value normalised to the title it is meant to name
    template: str = ""  # the template the parameter belongs to

    @property
    def prefix(self) -> str:
        return self.title.split(":", 1)[0]

    @property
    def malformed(self) -> bool:
        """True when the value is not written the way Cargo can match it, even if
        the normalised title is a real page."""
        return self.raw != self.title


def normalise_title(raw: str) -> str:
    """The page title a raw tag value is meant to name.

    Drops [[...]] and a label, direction marks, HTML entities, underscores, and the
    whitespace around the prefix colon; collapses runs of spaces.
    """
    value = raw.strip()
    link = _LINK_RE.match(value)
    if link:
        value = link.group(1)
    value = html.unescape(value)
    value = value.translate({ord(c): None for c in _DIRECTION_MARKS})
    value = value.replace("_", " ")
    value = re.sub(r"\s+", " ", value).strip()
    prefix, sep, rest = value.partition(":")
    return f"{prefix.strip()}{sep}{rest.strip()}"


def find_game_tags(text: str) -> list[GameTag]:
    """Every template parameter in ``text`` whose value names a game page."""
    tags = []
    for match in _TAG_RE.finditer(text):
        raw = match.group("value").rstrip()
        tags.append(GameTag(param=match.group("param").strip(), raw=raw, title=normalise_title(raw),
                            template=_open_template_at(text, match.start())))
    return tags


def _open_template_at(text: str, position: int) -> str:
    """The innermost template still open at ``position`` ("" if none)."""
    stack: list[str] = []
    for token in _BRACES_RE.finditer(text, 0, position):
        if token.group(0) == "}}":
            if stack:
                stack.pop()
        else:
            stack.append((token.group("name") or "").strip())
    return stack[-1] if stack else ""


_BRACES_RE = re.compile(r"\{\{\s*(?P<name>[^|}\n]*)|\}\}")


def game_date(title: str) -> str | None:
    """``DD-MM-YYYY`` from a game title, or None if the title has no date."""
    match = _DATE_RE.search(title)
    return "-".join(match.groups()) if match else None


def retag(text: str, old_title: str, new_title: str, *, keep_links: bool = False) -> tuple[str, int]:
    """Point every game tag in ``text`` that names ``old_title`` at ``new_title``.

    Only the parameter value changes, and only when it names ``old_title`` after
    normalisation, so free text that mentions the old title is never touched. A
    malformed value (spaced, underscored, ...) is rewritten in the clean form.

    ``keep_links`` is for series links on game pages (football ``משחק1=[[title|label]]``),
    where the [[...]] and its label are wanted: only the title inside changes. Media
    tags need a bare title, so by default a [[...]] value becomes bare.
    Returns the new text and how many tags changed.
    """
    count = 0

    def replace(match: re.Match) -> str:
        nonlocal count
        raw = match.group("value").rstrip()
        if normalise_title(raw) != old_title:
            return match.group(0)
        value = new_title
        link = _LINK_RE.match(raw)
        if keep_links and link:
            value = "[[" + new_title + raw[2 + len(link.group(1)):]
        if value == raw:
            return match.group(0)  # already right: not a change
        count += 1
        start = match.start("value") - match.start(0)
        return match.group(0)[:start] + value + match.group(0)[start + len(raw):]

    return _TAG_RE.sub(replace, text), count


# A wiki link, with or without a label: [[target]] or [[target|label]].
# The label may hold single-bracket groups ("[2:1]", "[http://x y]") but no "[[", so that
# a link inside a file's caption ([[קובץ:x.jpg|thumb|ראו [[game]]]]) is matched on its
# own, not swallowed by the file link.
_WIKILINK_RE = re.compile(
    r"\[\[(?P<colon>\s*:)?(?P<target>[^|\]\[#\n]+)(?P<anchor>#[^|\]\[\n]*)?"
    r"(?P<rest>(?:\|(?:[^\[\]\n]|\[[^\[\]\n]*\])*)?\]\])")


def relink(text: str, old_titles: set[str], new_title: str) -> tuple[str, int]:
    """Point every [[link]] whose target is one of ``old_titles`` at ``new_title``,
    keeping its leading colon, section anchor and label. Covers prose links, series
    links, links in captions and ``#הפניה [[...]]``. A label-less link gets no label,
    so it then shows the new title. Returns the new text and how many links changed."""
    olds = {normalise_title(t) for t in old_titles}
    count = 0

    def replace(match: re.Match) -> str:
        nonlocal count
        target = match.group("target")
        if target.strip() == new_title or normalise_title(target) not in olds:
            return match.group(0)
        count += 1
        return f"[[{':' if match.group('colon') else ''}{new_title}{match.group('anchor') or ''}{match.group('rest')}"

    return _WIKILINK_RE.sub(replace, text), count


def rewrite_references(text: str, old_titles: set[str], new_title: str, *, keep_links: bool) -> tuple[str, int]:
    """Point every game tag and every [[link]] naming one of ``old_titles`` at ``new_title``
    (see ``retag`` for ``keep_links``). Returns the new text and how many places changed."""
    total = 0
    for old in sorted({normalise_title(t) for t in old_titles}):
        text, count = retag(text, old, new_title, keep_links=keep_links)
        total += count
    text, count = relink(text, old_titles, new_title)
    return text, total + count


# The game catalogue fields that hold the opponent's name.
OPPONENT_PARAMS = ("שם יריבה", "קבוצה1", "קבוצה2")
_PARAM_LINE_RE = re.compile(r"^(?P<head>\|\s*(?P<param>[^=|\n]+?)\s*=)(?P<value>[^\n]*)$", re.MULTILINE)


def opponent_of(text: str) -> str | None:
    """The ``|שם יריבה=`` value of a game page, or None if it has none."""
    for match in _PARAM_LINE_RE.finditer(text):
        if match.group("param") == OPPONENT_PARAMS[0]:
            return match.group("value").strip() or None
    return None


def replace_opponent(text: str, old: str, new: str) -> tuple[str, int]:
    """Set every opponent field (``שם יריבה``, ``קבוצה1``, ``קבוצה2``) whose value is exactly
    ``old`` to ``new``. A field naming something else (Maccabi, a stadium) is left alone.
    Returns the new text and how many fields changed."""
    count = 0

    def replace(match: re.Match) -> str:
        nonlocal count
        if match.group("param") not in OPPONENT_PARAMS or match.group("value").strip() != old:
            return match.group(0)
        count += 1
        return f"{match.group('head')}{new}"

    return _PARAM_LINE_RE.sub(replace, text), count
