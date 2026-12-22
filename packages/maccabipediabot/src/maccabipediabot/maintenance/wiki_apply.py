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
* ``empty-field``: old is "".
* ``change-field``: old is not "".

Scores, dates, times and prose are the owner's call, so those rows also need ``approval``: who
said yes, and when. ``template`` names the template when more than one has the field.

All rows of a page are one edit: if one row is refused, the page is left alone, so a score never
changes without its halves. A row whose new value is already on the page is skipped, so the same
file can be run for one page, then five, then all. After each save the page is read back and
checked with ``verify_page``; the run stops at the first page that is not right.

Exit code: 0 fine, 1 stopped at a page that is not right, 2 something was refused.
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
import time
from collections.abc import Iterable, Iterator
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

import mwparserfromhell as mw
import requests
from mwparserfromhell.nodes import Template
from mwparserfromhell.nodes.extras import Parameter

from maccabipediabot.maintenance.media_links.wiki_api import page_texts
from maccabipediabot.maintenance.verify_page import load_infos, verify
from maccabipediabot.maintenance.videos.sport_templates import SPORT_TEMPLATES, sport_for_page

# The host answers 508 when saves come back to back.
SAVE_PAUSE_SECONDS = 3
_READ_BACK_TRIES = 4

ARTICLE_LINK, EMPTY_FIELD, CHANGE_FIELD = "article-link", "empty-field", "change-field"
KINDS = (ARTICLE_LINK, EMPTY_FIELD, CHANGE_FIELD)
_REQUIRED = ("page", "field", "old", "new", "evidence", "kind")
_OPTIONAL = ("approval", "template")

_ARTICLE_FIELD = re.compile(r"כתבה(\d*)")
_ARTICLE_VALUE = re.compile(r"\[(https?://\S+) [^\[\]]+\]")
_MAX_ARTICLES = 10
_REDIRECT = re.compile(r"\s*#(?:הפניה|redirect)", re.I)
# CLAUDE.md 0.1, right-hand column. Changing one of these is never the session's decision.
_OWNER_CHANGES = re.compile(r"תוצא|נקודות|תאריך|שעת")
_OWNER_ALWAYS = re.compile(r"^סיכום")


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
    row = Row(**{k: v.strip() for k, v in data.items()})
    _check_kind(row)
    return row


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
    if row.kind == EMPTY_FIELD and is_article:
        raise Refused(f"a כתבה field is {ARTICLE_LINK}")
    owners = _OWNER_ALWAYS.search(row.field) or (row.kind == CHANGE_FIELD and _OWNER_CHANGES.search(row.field))
    if owners and not row.approval:
        raise Refused(f"{row.field} is the owner's call (CLAUDE.md 0.1): add approval, who said yes and when")


def load_rows(path: Path) -> tuple[dict[str, list[Row]], dict[str, list[str]]]:
    """({page: its rows}, {page: why it is refused}). A line with no readable page is filed
    under its line number."""
    rows: dict[str, list[Row]] = {}
    refused: dict[str, list[str]] = {}
    for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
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


def _params(template: Template, name: str) -> list[int]:
    return [i for i, p in enumerate(template.params) if p.showkey and str(p.name).strip() == name]


def _template_with(code: mw.wikicode.Wikicode, page: str, field: str, wanted: str) -> Template:
    """The one template this field belongs to."""
    templates = [t for t in code.filter_templates() if not wanted or str(t.name).strip() == wanted]
    found = [t for t in templates if _params(t, field)]
    if not found:  # the field is not on the page: it goes into the game template
        sport = sport_for_page(page)
        home = wanted or (SPORT_TEMPLATES[sport].template_name if sport else "")
        found = [t for t in templates if str(t.name).strip() == home]
        if not found:
            raise Refused(f"no template on the page has {field}; name one in template")
    if len(found) > 1:
        raise Refused(f"{len(found)} templates on the page fit {field}; "
                      + ("the page has it more than once" if wanted else "name one in template"))
    if len(_params(found[0], field)) > 1:
        raise Refused(f"{field} is written twice in {str(found[0].name).strip()}")
    return found[0]


def _article_slot(template: Template) -> tuple[str, int]:
    """(field, place) of the first empty כתבה slot, or of a new one after the last."""
    slots = {}
    for index, param in enumerate(template.params):
        match = _ARTICLE_FIELD.fullmatch(str(param.name).strip())
        if match and match[1]:
            if not str(param.value).strip():
                return str(param.name).strip(), index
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
        url = _ARTICLE_VALUE.fullmatch(row.new)[1]
        if f"[{url} " in text or f"[{url}]" in text:
            return None
    if field == "כתבה":
        # The article fields live together, so whichever slot exists names the template.
        template = _template_with(code, row.page, "כתבה1", row.template)
        field, index = _article_slot(template)
    else:
        template = _template_with(code, row.page, field, row.template)
    name = str(template.name).strip()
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
    fitting = [t for t in code.filter_templates() if str(t.name).strip() == change.template]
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
    reread = [t for t in mw.parse(new_text).filter_templates() if str(t.name).strip() == change.template]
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

    def diff(self) -> str:
        lines = difflib.unified_diff(self.text.split("\n"), self.new_text.split("\n"), lineterm="", n=0)
        return "\n".join(f"    {line}" for line in lines if not line.startswith(("---", "+++", "@@")))


def plan_rows(page: str, text: str, rows: list[Row]) -> Plan:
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
    return Plan(page, text, new_text, changes, applied, len(rows) - len(applied))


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
              if str(t.name).strip() == change.template for i in _params(t, change.field)]
    return values == ([] if value is None else [value])


def _check_page(text: str | None) -> None:
    if text is None:
        raise Refused("the page does not exist")
    if _REDIRECT.match(text):
        raise Refused(f"the page is a redirect: {text.strip()[:120]}")


# --- The wiki --------------------------------------------------------------------------


def read_live(page: str) -> tuple[str | None, int]:
    """(wikitext, revision) from the logged-in site, which is what the save is based on."""
    import pywikibot as pw

    from maccabipediabot.common.wiki_login import get_site
    live = pw.Page(get_site(), page)
    if not live.exists():
        return None, 0
    return live.get(force=True, get_redirect=True), live.latest_revision_id


def save_page(page: str, new_text: str, base_revision: int, summary: str) -> int:
    """Save over ``base_revision`` only, and return the new revision."""
    import pywikibot as pw

    from maccabipediabot.common.wiki_login import get_site
    live = pw.Page(get_site(), page)
    live.get(force=True)
    if live.latest_revision_id != base_revision:
        raise Refused("someone edited the page while this was running; run again")
    live.text = new_text
    try:
        live.save(summary=summary, minor=False, bot=True, nocreate=True)
    except (pw.exceptions.Error, requests.RequestException) as error:
        raise SaveFailed(f"{type(error).__name__}: {error}") from error
    return live.latest_revision_id


# --- The log ---------------------------------------------------------------------------


class Log:
    """JSON lines. ``start`` is written before the save, so an edit whose answer never came
    back can still be undone; ``saved`` and ``checked`` follow it."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def write(self, event: str, page: str, **data: object) -> None:
        entry = {"event": event, "page": page, "time": datetime.now().isoformat(timespec="seconds"), **data}
        with self.path.open("a", encoding="utf-8") as log:
            log.write(json.dumps(entry, ensure_ascii=False) + "\n")


def read_log(path: Path) -> dict[str, list[Change]]:
    """{page: every change the run set out to make on it}, the last page first."""
    pages: dict[str, list[Change]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        entry = json.loads(line)
        if entry["event"] == "start":
            pages.setdefault(entry["page"], []).extend(Change(**c) for c in entry["changes"])
    return dict(reversed(pages.items()))


def new_log(source: Path, word: str) -> Log:
    stem = re.sub(r"\.(?:applied|reverted)-[\d-]+$", "", source.stem)
    return Log(source.with_name(f"{stem}.{word}-{datetime.now():%Y%m%d-%H%M%S}.jsonl"))


# --- Running ---------------------------------------------------------------------------


def plan_all(pages: Iterable[str], planner) -> Iterator[Plan]:
    """The dry-run plan of each page, read without a login. Prints a refusal and goes on."""
    pages = list(pages)
    texts = page_texts(pages)
    for page in pages:
        try:
            yield planner(page, texts.get(page))
        except Refused as error:
            print(f"REFUSED {page}\n    {error}")


def apply_plan(plan: Plan, planner, summary: str, log: Log) -> None:
    """Plan again on the text the save is based on, save, read back, check."""
    text, base = read_live(plan.page)
    fresh = planner(plan.page, text)
    if not fresh.changes:
        print(f"already there: {plan.page}")
        return
    if fresh.new_text != plan.new_text:
        raise Refused("the page changed since the dry run; run again")
    log.write("start", plan.page, base_revision=base, summary=summary,
              changes=[asdict(c) for c in fresh.changes], rows=[asdict(r) for r in fresh.rows])
    try:
        revision = save_page(plan.page, fresh.new_text, base, summary)
    except SaveFailed as error:
        # A save that timed out has often gone through, so the page decides, not the answer.
        log.write("no answer", plan.page, why=str(error))
        if not _reads_back(plan.page, fresh.new_text):
            raise NotRight(f"{plan.page}: the save failed ({error}) and the page is not changed") from error
        revision = read_live(plan.page)[1]
    log.write("saved", plan.page, revision=revision)
    if not _reads_back(plan.page, fresh.new_text):
        log.write("checked", plan.page, right=False, why="read back differs")
        raise NotRight(f"{plan.page}: saved, but the page does not read back as written")
    try:
        right = verify(load_infos([plan.page], {plan.page: base}))
    except (requests.RequestException, RuntimeError) as error:
        raise NotRight(f"{plan.page}: saved, NOT CHECKED: verify_page could not finish ({error})") from error
    log.write("checked", plan.page, right=right)
    if not right:
        raise NotRight(f"{plan.page}: saved, but verify_page failed it")


def _reads_back(page: str, wanted: str) -> bool:
    for _ in range(_READ_BACK_TRIES):
        time.sleep(SAVE_PAUSE_SECONDS)  # also the pause between saves
        if (read_live(page)[0] or "").rstrip() == wanted.rstrip():
            return True
    return False


def run(pages: list[str], planner, *, apply: bool, limit: int | None, summary: str, log: Log) -> int:
    plans = list(plan_all(pages, planner))
    todo = [p for p in plans if p.changes]
    for plan in plans:
        if not plan.changes:
            print(f"already there: {plan.page}")
    chosen = todo[:limit]
    for plan in chosen:
        print(f"\n{plan.page}\n{plan.diff()}")
        for row in plan.rows:
            print(f"    evidence ({row.field}): {row.evidence}" + (f" | approval: {row.approval}" if row.approval else ""))
    refused = len(pages) - len(plans)
    print(f"\n{len(todo)} page(s) to edit, {len(plans) - len(todo)} already there, {refused} refused")
    if not apply:
        print("dry run: nothing was saved; add --apply")
        return 2 if refused else 0

    saved = 0
    try:
        for plan in chosen:
            try:
                apply_plan(plan, planner, summary, log)
                saved += 1
            except Refused as error:
                refused += 1
                print(f"REFUSED {plan.page}\n    {error}")
    except NotRight as error:
        print(f"STOPPED: {error}")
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
        logged = read_log(args.revert)
        return run(list(logged), lambda page, text: plan_undo(page, text, logged[page]), apply=args.apply,
                   limit=args.limit, summary=args.summary or "ביטול עריכה קודמת", log=new_log(args.revert, "reverted"))
    if args.apply and not args.summary:
        parser.error("--apply needs --summary")
    rows, refused = load_rows(args.rows)
    for page, reasons in refused.items():
        print(f"REFUSED {page}\n    " + "\n    ".join(reasons))
    code = run([p for p in rows if p not in refused], lambda page, text: plan_rows(page, text, rows[page]),
               apply=args.apply, limit=args.limit, summary=args.summary, log=new_log(args.rows, "applied"))
    return code or (2 if refused else 0)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except requests.RequestException as error:
        sys.exit(f"the wiki did not answer: {error}")
