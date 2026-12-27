"""Apply a list of field edits to wiki pages, with a dry run, a log and an exact undo.

    uv run python -m maccabipediabot.maintenance.wiki_apply rows.jsonl                    dry run: the exact diff
    uv run python -m maccabipediabot.maintenance.wiki_apply rows.jsonl --apply --limit 1 --summary "..."
    uv run python -m maccabipediabot.maintenance.wiki_apply rows.jsonl --apply --summary "..."
    uv run python -m maccabipediabot.maintenance.wiki_apply --revert rows.applied-<time>.jsonl [--apply]

One JSON object per line, all values as text:

    {"page": "כדורסל:07-12-1972 ...", "field": "כמות קהל", "old": "", "new": "5000",
     "evidence": "ידיעות אחרונות 08-12-1972, עמ' 2", "kind": "empty-field"}

``old`` is what the page has now ("" for an empty or absent field); a row whose ``old`` is not
the live value is refused. ``kind`` is the row of the table in CLAUDE.md section 0.1:

* ``article-link``: field ``כתבה`` (or ``כתבה3``), old "", new ``[https://... text]``. Plain
  ``כתבה`` takes the first free slot.
* ``book-reference``: the same fields, old "", new ``<title> (ספר), עמ' 162``: a printed book,
  with the page (``עמ' 162-163`` or ``עמ' 162, 170`` for more). It shows as a line among the page's outside articles.
  Give the title as the book's own cover has it. Never upload the book itself.
* ``empty-field``: old is "".
* ``change-field``: old is not "".

Scores, dates, times and prose are the owner's call, so those rows also need ``approval``: who
said yes, and when. ``template`` names the template when more than one has the field.

A row that fills or changes a field names its source, and the page must show it once the edit is
saved (CLAUDE.md 0.1: an edit and its evidence go up together). ``evidence`` alone is not enough:
nobody reading the page sees it.

* ``source_url``: the outside article or the game's video. After the edit it must be in one of
  the page's כתבה slots or video fields (highlights, full game, fans): already there, or put
  there by a row for the same page in this file (an ``article-link`` row, or one that fills the
  video field).
* ``source_file``: a file on the wiki, such as a newspaper clip, an old scan or a modern paper.
  It must be shown on the page: its tag names the page (``שיוך משחק=`` / ``משחק=``), or the page
  uses it. A clip not uploaded yet is listed as waiting in the dry run; upload it for the page
  with upload_newspaper, and ``--apply`` refuses the page until then.
* ``source_book``: a printed book, written exactly like the ``book-reference`` value. After the
  edit that line must be in one of the page's כתבה slots: already there, or put there by a
  ``book-reference`` row for the same page in this file.
* ``source_off_page``: when the source cannot go on the page (the slots are full), the
  owner's yes to that: who, when (a date) and why. With it the row goes up without the check.

All rows of a page are one edit: if one row is refused, the page is left alone, so a score never
changes without its halves. A row whose new value is already on the page is skipped, so the same
file can be run for one page, then five, then all. A new field is written only if the template
reads it, so a misspelt name is refused. After each save the page is read back and checked with
``verify_page``; the run stops at the first page that shows something wrong it did not show before.

Exit code: 0 fine, 1 stopped at a page that is not right, 2 something was refused.
"""
from __future__ import annotations

import argparse
import html
import difflib
import hashlib
import json
import re
import shlex
import sys
import time
import xml.etree.ElementTree as ElementTree
from collections.abc import Iterable, Iterator
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

import mwparserfromhell as mw
import pywikibot as pw
import requests
from mwparserfromhell.nodes import Template
from mwparserfromhell.nodes.extras import Parameter

from maccabipediabot.common.wiki_login import get_site
from maccabipediabot.maintenance.media_links import wiki_api
from maccabipediabot.maintenance.media_links.tags import find_game_tags
from maccabipediabot.maintenance.media_links.wiki_api import api_get, page_texts
from maccabipediabot.maintenance.verify_page import BOT_ACCOUNT, ImageChecker, check_page, error_category_names, load_infos
from maccabipediabot.maintenance.videos.sport_templates import SPORT_TEMPLATES, sport_for_page

# The host answers 508 when saves come back to back.
SAVE_PAUSE_SECONDS = 3
_READ_BACK_TRIES = 4
# A save with no answer landed within this time of being sent, or it is somebody else's edit.
_LANDS_WITHIN = timedelta(minutes=2)

ARTICLE_LINK, BOOK_REFERENCE, EMPTY_FIELD, CHANGE_FIELD = "article-link", "book-reference", "empty-field", "change-field"
KINDS = (ARTICLE_LINK, BOOK_REFERENCE, EMPTY_FIELD, CHANGE_FIELD)
_SLOT_KINDS = (ARTICLE_LINK, BOOK_REFERENCE)  # they fill a כתבה slot, and are their own source
_REQUIRED = ("page", "field", "old", "new", "evidence", "kind")
_OPTIONAL = ("approval", "template", "source_url", "source_file", "source_book", "source_off_page")

_ARTICLE_FIELD = re.compile(r"כתבה(\d*)")
# The video of the game itself: highlights, the full game, fans footage. Not a tifo clip (סרטון תפאורה).
_VIDEO_FIELD = re.compile(r"(?:תקציר וידאו|משחק מלא|וידאו אוהדים)\d*")
_YOUTUBE_ID = re.compile(r"(?:youtube(?:-nocookie)?\.com/(?:watch\?(?:.*&)?v=|embed/|shorts/|live/|v/)|youtu\.be/)"
                         r"(?!videoseries)([\w-]{11})(?![\w-])")
_ARCHIVE = re.compile(r"^https?://web\.archive\.org/web/\d+[a-z_]*/", re.I)
_ARTICLE_VALUE = re.compile(r"\[(https?://\S+) [^\[\]]+\]")
# A printed book, by title and page: "ליגת ההתאחדות ... (ספר), עמ' 162". No address and no wiki markup:
# the slot is a list item, so a title that opens with * # : ; would start a list inside it.
_BOOK_VALUE = re.compile(r"(?![*#:;])(?!.*(?://|''|__|~~~))(?=.*\w.* \(ספר\))[^\[\]{}|<>\n]+ \(ספר\), "
                         r"עמ' (?P<pages>[1-9]\d*(?:-[1-9]\d*)?(?:, [1-9]\d*(?:-[1-9]\d*)?)*)")
_BOOK_EXAMPLE = "'<title> (ספר), עמ' 162'"
_MAX_ARTICLES = 10
_COMMENT = re.compile(r"<!--.*?-->", re.S)
_TEMPLATE_READS = re.compile(r"\{\{\{([^|{}]+)")
_REDIRECT = re.compile(r"\s*#(?:הפניה|redirect)", re.I)
# CLAUDE.md 0.1, right-hand column. Changing one of these is never the session's decision.
_OWNER_CHANGES = re.compile(r"תוצא|נקודות|מערכ|פנדלים|הארכה|טכני|תאריך|שעת")
_OWNER_ALWAYS = re.compile(r"^סיכום")
_URL = re.compile(r"https?://[^\s\[\]|<>{}]+")
_FILE_PREFIX = re.compile(r"^(?:File|Image|קובץ|תמונה)\s*:\s*", re.I)
_DATE = r"(?:\d{4}-\d{1,2}-\d{1,2}|\d{1,2}[-./]\d{1,2}[-./]\d{2,4})"
# "<who>, <date>: <why>", e.g. "the owner (Kosh), 2026-12-26: all ten slots are full".
_OFF_PAGE = re.compile(rf"(?P<who>[^,:]*[^\W\d_][^,:]*),\s*{_DATE}\s*:\s*\S.*", re.S)
_DIRECTION_MARKS = dict.fromkeys(map(ord, "\u200e\u200f\u202a\u202b\u202c\u202d\u202e"))
# The parameter of a media tag that names the game it belongs to (structure knowledge §7b).
_TAG_GAME_PARAMS = ("שיוך משחק", "משחק")
SHOWN, NOT_UPLOADED, NOT_SHOWN = "shown", "not uploaded", "not shown"


class Refused(Exception):
    """This row, and so its whole page, is not applied."""


class NotRight(Exception):
    """A page was saved, or may have been, and does not look right: stop and look."""


class SaveFailed(Exception):
    """The save raised. The page may have been written all the same."""


@dataclass(frozen=True)
class Row:
    page: str
    field: str
    old: str
    new: str
    evidence: str
    kind: str
    approval: str = ""
    template: str = ""
    source_url: str = ""
    source_file: str = ""
    source_book: str = ""
    source_off_page: str = ""


@dataclass(frozen=True)
class Change:
    """One parameter's raw text, spaces and newlines included, before and after. None: the
    parameter is not there. ``index`` is its place among the template's parameters."""
    template: str
    field: str
    index: int
    before: str | None
    after: str | None

    def undo(self) -> Change:
        return Change(self.template, self.field, self.index, self.after, self.before)


def parse_row(data: object) -> Row:
    if not isinstance(data, dict):
        raise Refused("not a JSON object")
    missing = [k for k in _REQUIRED if k not in data]
    unknown = [k for k in data if k not in (*_REQUIRED, *_OPTIONAL)]
    if missing or unknown:
        raise Refused("; ".join(filter(None, (missing and f"missing: {', '.join(missing)}",
                                              unknown and f"unknown: {', '.join(unknown)}"))))
    not_text = [k for k, v in data.items() if not isinstance(v, str)]
    if not_text:
        raise Refused(f"must be text: {', '.join(not_text)}")
    values = {k: v.strip() for k, v in data.items()}
    if "source_file" in values:
        values["source_file"] = file_name(values["source_file"])
    if "source_book" in values:
        values["source_book"] = book_line(values["source_book"])
    if values["kind"] == BOOK_REFERENCE:
        values["new"] = book_line(values["new"])
    row = Row(**values)
    _check_kind(row)
    _check_source(row)
    return row


def file_name(text: str) -> str:
    """A file's name as the wiki writes it: no namespace, spaces, a capital first letter."""
    name = re.sub(r"\s+", " ", _FILE_PREFIX.sub("", text.translate(_DIRECTION_MARKS).strip()).replace("_", " ")).strip()
    return name[:1].upper() + name[1:]


def book_line(text: str) -> str:
    """A book reference as this tool writes it: no direction marks, single spaces, a plain
    apostrophe after עמ and a plain hyphen in years and page ranges."""
    text = re.sub(r"\s+", " ", text.translate(_DIRECTION_MARKS)).strip()
    return re.sub(r"(?<=\d)[–—](?=\d)", "-", re.sub(r"עמ[׳’‘`´](?= \d)", "עמ'", text))


def _is_book(text: str) -> bool:
    match = _BOOK_VALUE.fullmatch(text)
    ranges = [part.split("-") for part in match["pages"].split(", ")] if match else []
    return bool(match) and all(int(r[0]) < int(r[1]) for r in ranges if len(r) == 2)


def _check_source(row: Row) -> None:
    named = [k for k in ("source_url", "source_file", "source_book") if getattr(row, k)]
    if row.kind in _SLOT_KINDS:
        if named or row.source_off_page:
            raise Refused(f"a row of kind {row.kind} is its own source; leave out every source_ field")
        return
    if len(named) > 1:
        raise Refused("one source per row: source_url, source_file or source_book; name the other in evidence")
    if row.source_book and not _is_book(row.source_book):
        raise Refused(f"source_book names a book and its page: {_BOOK_EXAMPLE}")
    if row.source_url and not _URL.fullmatch(row.source_url):
        raise Refused(f"source_url {row.source_url!r} is not a web address")
    if row.source_off_page and not _OFF_PAGE.fullmatch(row.source_off_page):
        raise Refused("source_off_page is the owner's yes to a source the page cannot show, written "
                      "'<who>, <date>: <why>', e.g. 'the owner, 2026-12-26: all ten slots are full'")
    if not named and not row.source_off_page:
        raise Refused("the page must show this row's source (CLAUDE.md 0.1): add source_url (an article in a "
                      "כתבה slot, or the game's video), source_file (a clip on the page) or source_book (a book and its "
                      "page); evidence alone stays off the page. If it cannot go on the page, source_off_page: '<who>, <date>: <why>'")


def _check_kind(row: Row) -> None:
    if row.kind not in KINDS:
        raise Refused(f"kind {row.kind!r} is not one of {', '.join(KINDS)}. A clip goes through "
                      f"upload_newspaper; anything else is not a field edit")
    empty = [k for k in ("page", "field", "new", "evidence") if not getattr(row, k)]
    if empty:
        raise Refused(f"empty: {', '.join(empty)}")
    if row.old == row.new:
        raise Refused("old and new are the same")
    if row.kind == CHANGE_FIELD and not row.old:
        raise Refused(f"{CHANGE_FIELD} needs the current value in old; an empty field is {EMPTY_FIELD}")
    if row.kind != CHANGE_FIELD and row.old:
        raise Refused(f"{row.kind} is for a field that is empty now; this one is {CHANGE_FIELD}")
    is_article = bool(_ARTICLE_FIELD.fullmatch(row.field))
    if row.kind == ARTICLE_LINK and not (is_article and _ARTICLE_VALUE.fullmatch(row.new)):
        raise Refused(f"{ARTICLE_LINK} needs a כתבה field and a value like [https://... text]")
    if row.kind == BOOK_REFERENCE and not (is_article and _is_book(row.new)):
        raise Refused(f"{BOOK_REFERENCE} needs a כתבה field and a value like {_BOOK_EXAMPLE}")
    if is_article and int(_ARTICLE_FIELD.fullmatch(row.field)[1] or 1) not in range(1, _MAX_ARTICLES + 1):
        raise Refused(f"the templates show only כתבה1 to כתבה{_MAX_ARTICLES}")
    if row.field.isdigit():
        raise Refused(f"{row.field} is a field with no name; this tool edits named fields")
    if row.kind == EMPTY_FIELD and is_article:
        raise Refused(f"a כתבה field is {ARTICLE_LINK} or {BOOK_REFERENCE}")
    owners = _OWNER_ALWAYS.search(row.field) or (row.kind == CHANGE_FIELD and _OWNER_CHANGES.search(row.field))
    if owners and not row.approval:
        raise Refused(f"{row.field} is the owner's call (CLAUDE.md 0.1): add approval, who said yes and when")


def load_rows(path: Path) -> tuple[dict[str, list[Row]], dict[str, list[str]]]:
    """({page: its rows}, {page: why it is refused}). A line with no readable page is filed
    under its line number."""
    rows: dict[str, list[Row]] = {}
    refused: dict[str, list[str]] = {}
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").split("\n"), 1):
        if not line.strip():
            continue
        page = f"line {number}"
        try:
            data = json.loads(line)
            if isinstance(data, dict) and isinstance(data.get("page"), str) and data["page"].strip():
                page = data["page"] = data["page"].replace("_", " ").strip()
            rows.setdefault(page, []).append(parse_row(data))
        except (json.JSONDecodeError, Refused) as error:
            refused.setdefault(page, []).append(f"line {number}: {error}")
    return rows, refused


def _name(param: Parameter) -> str:
    return _COMMENT.sub("", str(param.name)).strip()


def _params(template: Template, name: str) -> list[int]:
    return [i for i, p in enumerate(template.params) if p.showkey and _name(p) == name]


@lru_cache(maxsize=None)
def template_fields(template: str) -> frozenset[str]:
    """Every field name the template reads."""
    source = page_texts([f"תבנית:{template}"]).get(f"תבנית:{template}", "")
    return frozenset(name.strip() for name in _TEMPLATE_READS.findall(source))


def _template_with(code: mw.wikicode.Wikicode, page: str, field: str, wanted: str) -> Template:
    """The one template this field belongs to."""
    templates = [t for t in code.filter_templates() if not wanted or _template_name(t) == wanted]
    found = [t for t in templates if _params(t, field)]
    if not found:  # the field is not on the page: it goes into the game template
        sport = sport_for_page(page)
        home = wanted or (SPORT_TEMPLATES[sport].template_name if sport else "")
        found = [t for t in templates if _template_name(t) == home]
        if not found:
            raise Refused(f"no template on the page has {field}; name one in template")
    if len(found) > 1:
        raise Refused(f"{len(found)} templates on the page fit {field}; "
                      + ("the page has it more than once" if wanted else "name one in template"))
    if len(_params(found[0], field)) > 1:
        raise Refused(f"{field} is written twice in {_template_name(found[0])}")
    return found[0]


def _article_slot(template: Template) -> tuple[str, int]:
    """(field, place) of the first empty כתבה slot, or of a new one after the last."""
    slots = {}
    for index, param in enumerate(template.params):
        match = _ARTICLE_FIELD.fullmatch(_name(param))
        if match and match[1]:
            if not str(param.value).strip():
                return _name(param), index
            slots[int(match[1])] = index
    number = max(slots, default=0) + 1
    if number > _MAX_ARTICLES:
        raise Refused(f"all {_MAX_ARTICLES} כתבה slots are taken")
    if slots:
        return f"כתבה{number}", max(slots.values()) + 1
    before = _params(template, "מדים")
    return "כתבה1", before[0] if before else len(template.params)


def plan_row(text: str, row: Row) -> Change | None:
    """The change this row makes to the page as it is in ``text``; None when it is already there."""
    code = mw.parse(text)
    field, index = row.field, None
    if row.kind == ARTICLE_LINK:
        # Already there only in a slot: the same address in a summary or a ref is no slot.
        if _url_key(_ARTICLE_VALUE.fullmatch(row.new)[1]) in {_url_key(u) for u in article_urls(text)}:
            return None
    if row.kind == BOOK_REFERENCE and row.new in books(text):
        return None
    if field == "כתבה":
        # The article fields live together, so whichever slot exists names the template.
        template = _template_with(code, row.page, "כתבה1", row.template)
        field, index = _article_slot(template)
    else:
        template = _template_with(code, row.page, field, row.template)
    name = _template_name(template)
    places = _params(template, field)
    if places:
        raw = str(template.params[places[0]].value)
        live = raw.strip()
        if live == row.new:
            return None
        if live != row.old:
            raise Refused(f"{field}: the page has {live!r}, the row expects {row.old!r}")
        return Change(name, field, places[0], raw, _around(raw, row.new))
    if row.old:
        raise Refused(f"{field}: not on the page, the row expects {row.old!r}")
    if field not in template_fields(name):
        raise Refused(f"{field}: not on the page, and {name} does not read a field of that name "
                      f"in its own text (a template that reads it through Lua needs its own script)")
    if index is None:
        index = len(template.params)
    return Change(name, field, index, None, row.new + _line_end(template, index))


def _around(raw: str, new: str) -> str:
    """``new`` with the spacing the field already had. An empty field keeps only its line end."""
    if raw.strip():
        start = len(raw) - len(raw.lstrip())
        return raw[:start] + new + raw[len(raw.rstrip()):]
    return new + (raw[raw.index("\n"):] if "\n" in raw else "")


def _line_end(template: Template, index: int) -> str:
    """A new field ends its line when the one before it does."""
    before = str(template.params[index - 1].value) if index else str(template.name)
    return "\n" if before.endswith("\n") else ""


def apply_change(text: str, change: Change) -> str:
    """``text`` with exactly this one parameter changed. Refuses if the live parameter is not
    what ``change`` starts from, or if anything else on the page would read differently."""
    code = mw.parse(text)
    fitting = [t for t in code.filter_templates() if _template_name(t) == change.template]
    if change.before is not None:
        fitting = [t for t in fitting if _params(t, change.field)]
    if len(fitting) != 1:
        raise Refused(f"{change.field}: {len(fitting)} templates named {change.template} fit, not one")
    template = fitting[0]
    places = _params(template, change.field)
    live = str(template.params[places[0]].value) if len(places) == 1 else None
    if len(places) > 1 or live != change.before:
        raise Refused(f"{change.field}: the page has {live!r}, not {change.before!r}; someone changed it since")
    wanted = _values(template)
    if change.after is None:
        del template.params[places[0]]
        del wanted[places[0]]
    elif change.before is None:
        index = min(change.index, len(template.params))
        template.params.insert(index, Parameter(change.field, change.after))
        wanted.insert(index, (change.field, change.after))
    else:
        template.params[places[0]].value = change.after
        wanted[places[0]] = (wanted[places[0]][0], change.after)
    new_text = str(code)
    reread = [t for t in mw.parse(new_text).filter_templates() if _template_name(t) == change.template]
    if not any(_values(t) == wanted for t in reread):
        raise Refused(f"{change.field}: the new value breaks the template (a stray | or }}}} in it?)")
    return new_text


def _values(template: Template) -> list[tuple[str, str]]:
    return [(str(p.name), str(p.value)) for p in template.params]


@dataclass(frozen=True)
class Plan:
    page: str
    text: str
    new_text: str
    changes: list[Change]
    rows: list[Row]
    done_before: int  # rows whose value is already on the page
    waiting: tuple[str, ...] = ()  # source files the dry run let through, to upload before --apply

    def diff(self) -> str:
        lines = list(difflib.unified_diff(self.text.split("\n"), self.new_text.split("\n"), lineterm="", n=0))
        # The first two lines name the files, and @@ gives line numbers. Page lines start with + or -.
        return "\n".join(f"    {line}" for line in lines[2:] if not line.startswith("@@"))


def plan_rows(page: str, text: str, rows: list[Row], *, uploads_may_wait: bool = False) -> Plan:
    """The page's one edit. ``uploads_may_wait``: in a dry run, a source file that is not on the
    wiki yet is listed as waiting instead of refused."""
    _check_page(text)
    new_text, changes, applied = text, [], []
    seen = set()
    for row in rows:
        change = plan_row(new_text, row)
        if change is None:
            continue
        if (change.template, change.field) in seen:
            raise Refused(f"two rows write {change.field}")
        seen.add((change.template, change.field))
        new_text = apply_change(new_text, change)
        changes.append(change)
        applied.append(row)
    waiting = check_sources(page, new_text, applied, uploads_may_wait=uploads_may_wait)
    return Plan(page, text, new_text, changes, applied, len(rows) - len(applied), waiting)


def check_sources(page: str, new_text: str, rows: list[Row], *, uploads_may_wait: bool) -> tuple[str, ...]:
    """Refuses a row whose source the page will not show after the edit. Returns the source files
    a dry run lets wait for their upload."""
    slots = {_url_key(url) for url in shown_urls(new_text)}
    for row in rows:
        if row.source_url and not row.source_off_page and _url_key(row.source_url) not in slots:
            raise Refused(f"{row.field}: its source {row.source_url} is not in a כתבה slot or a video field of the "
                          f"page. Add an {ARTICLE_LINK} row for it in this file (a video: a row that fills its video "
                          f"field), or, if it cannot go on the page, "
                          f"source_off_page: '<who>, <date>: <why>', the owner's yes")
        if row.source_book and not row.source_off_page and row.source_book not in books(new_text):
            raise Refused(f"{row.field}: its source {row.source_book!r} is not in a כתבה slot of the page. "
                          f"Add a {BOOK_REFERENCE} row for it in this file")
    files = list(dict.fromkeys(r.source_file for r in rows if r.source_file and not r.source_off_page))
    if not files:
        return ()
    status = file_status(page, files)
    waiting = []
    for name in files:
        fields = ", ".join(r.field for r in rows if r.source_file == name)
        if status[name] == NOT_SHOWN:
            raise Refused(f"{fields}: its source קובץ:{name} is on the wiki but not on this page; its tag must "
                          f"name the page exactly (שיוך משחק=). Or source_off_page: '<who>, <date>: <why>', the owner's yes")
        if status[name] == NOT_UPLOADED:
            if not uploads_may_wait:
                raise Refused(f"{fields}: its source קובץ:{name} is not on the wiki; upload it for this page "
                              f"(upload_newspaper) first, the edit and its evidence go up together")
            waiting.append(name)
    return tuple(waiting)


def books(text: str) -> list[str]:
    """The כתבה fields that name a book, as ``book_line`` writes them. A commented-out one is not shown."""
    values = [book_line(_COMMENT.sub("", str(param.value))) for template in mw.parse(text).filter_templates()
              for param in template.params if _ARTICLE_FIELD.fullmatch(_name(param))]
    return [value for value in values if _is_book(value)]


def article_urls(text: str) -> list[str]:
    """Every web address in a כתבה field on the page."""
    return [url for template in mw.parse(text).filter_templates() for param in template.params
            if _ARTICLE_FIELD.fullmatch(_name(param)) for url in _URL.findall(str(param.value))]


def shown_urls(text: str) -> list[str]:
    """Every web address the page shows as a source: in a כתבה slot or a game video field."""
    return [url for template in mw.parse(text).filter_templates() for param in template.params
            if _ARTICLE_FIELD.fullmatch(_name(param)) or _VIDEO_FIELD.fullmatch(_name(param))
            for url in _URL.findall(str(param.value))]


def _url_key(url: str) -> str:
    """One key for one source: a YouTube video by its id; any other address without its archive
    prefix, scheme, www, port, entities and last slash, and with its host in small letters. Unlike
    ``wiki_side.original`` the path keeps its case: on some sites /p/AbC and /p/abc are two articles."""
    video = _YOUTUBE_ID.search(url)
    if video:
        return f"youtube:{video[1]}"
    bare = re.sub(r"^(?:https?://)?(?:www\d?\.)?", "", _ARCHIVE.sub("", html.unescape(url).strip()), flags=re.I)
    host, slash, rest = bare.partition("/")
    return (host.lower().removesuffix(":80") + slash + rest).rstrip("/")


def file_status(page: str, files: list[str]) -> dict[str, str]:
    """For each file: SHOWN when the page shows it (its tag names the page, or the page uses it),
    NOT_UPLOADED when the wiki has no such file, else NOT_SHOWN."""
    titles = {name: f"קובץ:{name}" for name in files}
    texts = page_texts(list(titles.values()))
    used = api_get({"action": "query", "prop": "images", "titles": page, "imlimit": "max",
                    "imimages": "|".join(titles.values())})["query"]["pages"][0].get("images", [])
    used = {file_name(image["title"]) for image in used}
    status = {}
    for name, title in titles.items():
        text = texts.get(title)
        if text is None:
            status[name] = NOT_UPLOADED
        elif name in used or tags_page(text, page):
            status[name] = SHOWN
        else:
            status[name] = NOT_SHOWN
    return status


def tags_page(file_text: str, page: str) -> bool:
    """The file's media tag names this page as its game, written exactly: the gallery finds it by
    an exact-title Cargo lookup, so a tag with an underscore or a [[link]] does not show it."""
    return any(tag.template.startswith("תיוג") and tag.param in _TAG_GAME_PARAMS and not tag.malformed and tag.title == page
               for tag in find_game_tags(_COMMENT.sub("", file_text)))


def plan_undo(page: str, text: str, changes: list[Change]) -> Plan:
    """Put back what a log says was there. A field nobody saved is already as it was."""
    _check_page(text)
    new_text, undone = text, []
    for change in reversed(changes):
        if _is_live(new_text, change.before, change):
            continue
        new_text = apply_change(new_text, change.undo())
        undone.append(change.undo())
    return Plan(page, text, new_text, undone, [], len(changes) - len(undone))


def _is_live(text: str, value: str | None, change: Change) -> bool:
    values = [str(t.params[i].value) for t in mw.parse(text).filter_templates()
              if _template_name(t) == change.template for i in _params(t, change.field)]
    return values == ([] if value is None else [value])


def _check_page(text: str | None) -> None:
    if text is None:
        raise Refused("no page has exactly this title")
    if _REDIRECT.match(text):
        raise Refused(f"the page is a redirect: {text.strip()[:120]}")


# --- The wiki --------------------------------------------------------------------------


def server_objection(plan: Plan) -> str | None:
    """Why the wiki would not store, or not read, the new text as written. Our parser forgives
    things MediaWiki does not (an unclosed [[ or <!--), and a save rewrites ~~~~, [[a (b)|]] and
    letters in an unusual Unicode form, after which the page is not the diff that was shown."""
    stored = api_get({"action": "parse", "title": plan.page, "text": plan.new_text, "onlypst": "1",
                      "contentmodel": "wikitext", "prop": ""})["parse"]["text"]
    if stored.rstrip() != plan.new_text.rstrip():
        return "the wiki would store this text differently (~~~~, a [[link (x)|]], or unusual Unicode in a value)"
    tree = api_get({"action": "expandtemplates", "title": plan.page, "text": plan.new_text, "prop": "parsetree"})
    read = [(_tree_text(t.find("title")), [_tree_text(p.find("name")) for p in t.findall("part") if p.find("equals") is not None])
            for t in ElementTree.fromstring(tree["expandtemplates"]["parsetree"]).iter("template")]
    code = mw.parse(plan.new_text)
    for change in plan.changes:
        for template in code.filter_templates():
            if _template_name(template) != change.template:
                continue
            if (change.template, [_name(p) for p in template.params if p.showkey]) not in read:
                return f"the new value breaks {change.template} for the wiki (an unclosed [[, {{{{ or <!-- in it?)"
    return None


def _template_name(template: Template) -> str:
    return _COMMENT.sub("", str(template.name)).strip()


def _tree_text(node: ElementTree.Element) -> str:
    """A name in the parse tree, without its comments."""
    text = node.text or ""
    for child in node:
        text += ("" if child.tag == "comment" else _tree_text(child)) + (child.tail or "")
    return text.strip()


def read_live(page: str) -> tuple[str | None, int]:
    """(wikitext, revision) from the logged-in site, which is what the save is based on."""
    live = pw.Page(get_site(), page)
    if not live.exists():
        return None, 0
    return live.get(force=True, get_redirect=True), live.latest_revision_id


def save_page(page: str, new_text: str, base_revision: int, summary: str) -> None:
    """Save over ``base_revision``. Sent once: pywikibot would resend an unanswered save for
    minutes, over whatever another session of the same account saved meanwhile."""
    live = pw.Page(get_site(), page)
    retries = pw.config.max_retries
    try:
        live.get(force=True)
        if live.latest_revision_id != base_revision:
            raise Refused("someone edited the page while this was running; run again")
        live.text = new_text
        pw.config.max_retries = 0
        live.save(summary=summary, minor=False, bot=True, nocreate=True)
    except (pw.exceptions.Error, requests.RequestException) as error:
        raise SaveFailed(f"{type(error).__name__}: {error}") from error
    finally:
        pw.config.max_retries = retries


@dataclass(frozen=True)
class Revision:
    id: int
    account: str
    summary: str
    time: datetime
    text: str


def revision_after(page: str, base_revision: int) -> Revision | None:
    """The first edit after ``base_revision``, if there is one."""
    found = api_get({"action": "query", "titles": page, "prop": "revisions",
                     "rvprop": "ids|user|comment|timestamp|content", "rvslots": "main",
                     "rvstartid": str(base_revision), "rvdir": "newer",
                     "rvlimit": "2"})["query"]["pages"][0].get("revisions", [])
    for r in found:
        if r["parentid"] == base_revision:
            return Revision(r["revid"], r.get("user", ""), r.get("comment", ""),
                            datetime.fromisoformat(r["timestamp"].replace("Z", "+00:00")),
                            r["slots"]["main"]["content"])
    return None


def shows_wrong(page: str, base_revision: int | None) -> list[str]:
    """What verify_page fails this page for, now."""
    info = load_infos([page], {page: base_revision})[0]
    return check_page(info, ImageChecker(wiki_api.API_URL), error_category_names()).failures


# --- The log ---------------------------------------------------------------------------


class Log:
    """JSON lines. ``start`` is written before the save, so an edit whose answer never came back
    is not lost; then ``saved``, ``not saved`` or ``saved over another edit``, and ``checked``."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def write(self, event: str, page: str, **data: object) -> None:
        entry = {"event": event, "page": page, "time": datetime.now(timezone.utc).isoformat(timespec="seconds"), **data}
        with self.path.open("a", encoding="utf-8") as log:
            log.write(json.dumps(entry, ensure_ascii=False) + "\n")


def read_log(path: Path) -> tuple[dict[str, list[Change]], list[str]]:
    """({page: every change the run saved on it}, pages a person must look at), the last page
    first. A page with no recorded outcome counts as saved only if its history shows this edit."""
    started: dict[str, dict] = {}
    saved: dict[str, list[Change]] = {}
    unclear: list[str] = []
    for line in path.read_text(encoding="utf-8").split("\n"):  # splitlines() would cut inside a value
        if not line:
            continue
        entry = json.loads(line)
        page = entry["page"]
        if entry["event"] == "start":
            started[page] = entry
        elif entry["event"] in ("saved", "not saved", "saved over another edit") and page in started:
            start = started.pop(page)
            if entry["event"] == "saved":
                saved[page] = _logged_changes(start)
            elif entry["event"] == "saved over another edit":
                unclear.append(page)
    for page, start in started.items():
        try:
            after = revision_after(page, start["base_revision"])
        except RuntimeError:  # the revision is gone, or the wiki does not answer
            unclear.append(page)
            continue
        if after and _is_this_edit(after, start):
            saved[page] = _logged_changes(start)
        else:
            print(f"not saved by this run, left alone: {page}")
    return dict(reversed(saved.items())), unclear


def _is_this_edit(revision: Revision, start: dict) -> bool:
    """The same text can be somebody else's edit, so the account, summary and time must fit too."""
    waited = revision.time - datetime.fromisoformat(start["time"])
    return (_digest(revision.text) == start["new_text_sha1"] and revision.account == BOT_ACCOUNT
            and revision.summary == start["summary"] and timedelta(seconds=-5) <= waited <= _LANDS_WITHIN)


def _logged_changes(start: dict) -> list[Change]:
    return [Change(**c) for c in start["changes"]]


def _digest(text: str) -> str:
    return hashlib.sha1(text.rstrip().encode()).hexdigest()


def new_log(source: Path, word: str) -> Log:
    stem = re.sub(r"\.(?:applied|reverted)-[\d-]+$", "", source.stem)
    return Log(source.with_name(f"{stem}.{word}-{datetime.now():%Y%m%d-%H%M%S}.jsonl"))


# --- Running ---------------------------------------------------------------------------


def plan_all(pages: Iterable[str], planner, *, ask_server: bool) -> Iterator[Plan]:
    """The dry-run plan of each page, read without a login. Prints a refusal and goes on."""
    pages = list(pages)
    texts = page_texts(pages)
    for page in pages:
        try:
            plan = planner(page, texts.get(page))
            objection = server_objection(plan) if ask_server and plan.changes else None
            if objection:
                raise Refused(objection)
            yield plan
        except Refused as error:
            print(f"REFUSED {page}\n    {error}")


def apply_plan(plan: Plan, planner, summary: str, log: Log) -> bool:
    """Plan again on the text the save is based on, save, read back, check. False when another
    run already made the edit."""
    text, base = read_live(plan.page)
    fresh = planner(plan.page, text)
    if not fresh.changes:
        print(f"already there: {plan.page}")
        return False
    if fresh.new_text != plan.new_text:
        raise Refused("the page changed since the dry run; run again")
    wrong_before = set(shows_wrong(plan.page, None))
    log.write("start", plan.page, base_revision=base, summary=summary, new_text_sha1=_digest(fresh.new_text),
              changes=[asdict(c) for c in fresh.changes], rows=[asdict(r) for r in fresh.rows])
    try:
        save_page(plan.page, fresh.new_text, base, summary)
    except Refused as error:
        log.write("not saved", plan.page, why=str(error))
        raise
    except SaveFailed as error:
        # A save that timed out has often gone through, so the page decides, not the answer.
        if not _reads_back(plan.page, fresh.new_text):
            raise NotRight(f"{plan.page}: the save failed ({error}) and the page does not show it; "
                           f"look at the page's history") from error
    else:
        if not _reads_back(plan.page, fresh.new_text):
            log.write("saved", plan.page)
            raise NotRight(f"{plan.page}: saved, but the page does not read back as written")
    after = revision_after(plan.page, base)
    if after is None or _digest(after.text) != _digest(fresh.new_text):
        log.write("saved over another edit", plan.page, base_revision=base, other_revision=after and after.id)
        raise NotRight(f"{plan.page}: saved over another edit that landed meanwhile; compare the last two "
                       f"revisions in the page's history and put that edit back by hand")
    log.write("saved", plan.page, revision=after.id)
    _check_after(plan.page, base, wrong_before, log)
    return True


def _check_after(page: str, base: int, wrong_before: set[str], log: Log) -> None:
    try:
        wrong = shows_wrong(page, base)
    except (requests.RequestException, RuntimeError) as error:
        raise NotRight(f"{page}: saved, NOT CHECKED: the wiki did not answer ({error}). Check it with\n"
                       f"  uv run python -m maccabipediabot.maintenance.verify_page {shlex.quote(page)}") from error
    added = [w for w in wrong if w not in wrong_before]
    log.write("checked", page, right=not added, wrong=wrong)
    print(f"{'FAIL' if added else 'ok  '} {page}" + "".join(f"\n    {w}" for w in added)
          + "".join(f"\n    (wrong before this edit too: {w})" for w in wrong if w in wrong_before))
    if added:
        raise NotRight(f"{page}: saved, but verify_page failed it")


def _reads_back(page: str, wanted: str) -> bool:
    for _ in range(_READ_BACK_TRIES):
        time.sleep(SAVE_PAUSE_SECONDS)  # also the pause between saves
        try:
            if (read_live(page)[0] or "").rstrip() == wanted.rstrip():
                return True
        except (pw.exceptions.Error, requests.RequestException):
            continue  # the wiki may be down for the same reason the save had no answer
    return False


def run(pages: list[str], planner, *, apply: bool, limit: int | None, summary: str, log: Log,
        ask_server: bool = True) -> int:
    plans = list(plan_all(pages, planner, ask_server=ask_server))
    todo = [p for p in plans if p.changes]
    for plan in plans:
        if not plan.changes:
            print(f"already there: {plan.page}")
    chosen = todo[:limit]
    for plan in chosen:
        print(f"\n{plan.page}  (in {', '.join(dict.fromkeys(c.template for c in plan.changes))})\n{plan.diff()}")
        for row in plan.rows:
            print(f"    evidence ({row.field}): {row.evidence}" + (f" | approval: {row.approval}" if row.approval else "")
                  + "".join(f" | {k}: {getattr(row, k)}" for k in ("source_url", "source_file", "source_book", "source_off_page")
                            if getattr(row, k)))
        for change in plan.changes:
            after = {_url_key(u) for u in _URL.findall(change.after or "")}
            gone = [u for u in _URL.findall(change.before or "") if _url_key(u) not in after]
            book = book_line(change.before or "")
            if _is_book(book) and book != book_line(change.after or ""):
                gone.append(book)
            if (_ARTICLE_FIELD.fullmatch(change.field) or _VIDEO_FIELD.fullmatch(change.field)) and gone:
                print(f"    NOTE: this takes {', '.join(sorted(gone))} off the page; a value saved since with it "
                      f"as its source would be left without one")
        for name in plan.waiting:
            print(f"    WAITS FOR ITS CLIP: upload קובץ:{name} for this page before --apply")
    refused = len(pages) - len(plans)
    waiting = sum(len(p.waiting) for p in chosen)
    print(f"\n{len(todo)} page(s) to edit, {len(plans) - len(todo)} already there, {refused} refused"
          + (f", {waiting} source file(s) still to upload" if waiting else ""))
    if not apply:
        print("dry run: nothing was saved; add --apply")
        return 2 if refused else 0

    saved = 0
    try:
        for plan in chosen:
            try:
                saved += apply_plan(plan, planner, summary, log)
            except Refused as error:
                refused += 1
                print(f"REFUSED {plan.page}\n    {error}")
    except NotRight as error:
        print(f"STOPPED: {error}")
        return 1
    except (pw.exceptions.Error, requests.RequestException, RuntimeError) as error:
        print(f"STOPPED at {plan.page}, NOT CHECKED: the wiki did not answer ({error})")
        return 1
    finally:
        if log.path.exists():
            print(f"log: {log.path}\nundo: --revert {log.path}")
    print(f"{saved} page(s) saved and checked, {len(todo) - saved} left")
    return 2 if refused else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("rows", nargs="?", type=Path, help="the JSONL file of edits")
    parser.add_argument("--revert", type=Path, metavar="LOG", help="undo what this log says was changed")
    parser.add_argument("--apply", action="store_true", help="save; without it, a dry run")
    parser.add_argument("--limit", type=int, help="only the first N pages that still need the edit")
    parser.add_argument("--summary", default="", help="the edit summary: one short Hebrew line")
    args = parser.parse_args(argv)
    if bool(args.rows) == bool(args.revert):
        parser.error("give a rows file or --revert, one of the two")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit starts at 1")
    if args.revert:
        logged, unclear = read_log(args.revert)
        for page in unclear:
            print(f"LOOK BY HAND {page}\n    this run may have saved over another edit; its history shows both")
        code = run(list(logged), lambda page, text: plan_undo(page, text, logged[page]), apply=args.apply,
                   limit=args.limit, summary=args.summary or "ביטול עריכה קודמת", log=new_log(args.revert, "reverted"),
                   ask_server=False)  # it puts back text the wiki already held
        return code or (2 if unclear else 0)
    if args.apply and not args.summary:
        parser.error("--apply needs --summary")
    rows, refused = load_rows(args.rows)
    for page, reasons in refused.items():
        print(f"REFUSED {page}\n    " + "\n    ".join(reasons))
    code = run([p for p in rows if p not in refused], lambda page, text: plan_rows(page, text, rows[page], uploads_may_wait=not args.apply),
               apply=args.apply, limit=args.limit, summary=args.summary, log=new_log(args.rows, "applied"))
    return code or (2 if refused else 0)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (requests.RequestException, RuntimeError) as error:
        print(f"the wiki did not answer: {error}", file=sys.stderr)
        sys.exit(2)
