"""
Export the football event strings the wiki accepts into the structure knowledge file.

The strings an editor types in |אירועי שחקנים= (`גול-רגל`, `כרטיס צהוב-שני`, ...) are
turned into Cargo EventType/SubType numbers by one #בחר switch in the template
`קטלוג משחקים/הזנת אירועי משחק לטבלת אירועי משחק`. That switch is the only source
of truth, so this script parses it and rewrites the table between the markers in
`.claude/maccabipedia_structure_knowledge.md`, instead of anyone copying it by hand.

    uv run python -m maccabipediabot.maintenance.events.export_event_types           # print, exit 1 if the md is stale
    uv run python -m maccabipediabot.maintenance.events.export_event_types --write   # rewrite the md table
"""
from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass, replace
from pathlib import Path

import mwparserfromhell as mw
from mwparserfromhell.nodes import Template
from mwparserfromhell.wikicode import Wikicode

STORE_TEMPLATE = "תבנית:קטלוג משחקים/הזנת אירועי משחק לטבלת אירועי משחק"
KNOWLEDGE_FILE = Path(__file__).resolve().parents[6] / ".claude" / "maccabipedia_structure_knowledge.md"
START_MARKER = "<!-- event-types:start -->"
END_MARKER = "<!-- event-types:end -->"

SWITCH = "#בחר"
IF_EQUAL = "#שווה"
IF = "#תנאי"
# What the switch is built from today. Anything else (say, the English #switch) could hide a case, so it is refused.
KNOWN_FUNCTIONS = {SWITCH, IF_EQUAL, IF, "#var", "#vardefine", "#arrayindex", "#arraydefine", "#arrayprint"}
DEFAULT_KEY = "#ברירת מחדל"
MAIN_SWITCH_SUBJECT = "{{#arrayindex: פירוק לתת אירוע|0}}"
SUB_EVENT_SUBJECT = "{{#arrayindex: פירוק לתת אירוע |1}}"
SECOND_EVENT_ARRAY = "שכפול אירועים"
DUPLICATE_SWITCH_SUBJECT = "{{#arrayindex: שכפול אירועים |2}}"
OTHER = "<other>"

_TRACKING_CATEGORY = re.compile(r"\[\[\s*קטגוריה:\s*([^|\]]+?)\s*[|\]]")
_COMMENT = re.compile(r"<!--.*?-->", re.S)


class TemplateShapeError(ValueError):
    """The template no longer looks like the switch this parser was written for."""


@dataclass(frozen=True)
class EventRow:
    typed: str                  # what the editor types, e.g. "גול-רגל" or "גול-<other>"
    event_type: str
    sub_type: str               # "" when the template stores none
    tracking_category: str = ""  # set when the template flags the string as invalid
    also_stores: str = ""        # "8 / 81" when the template stores a second event too


def _split_name(function: Template) -> tuple[str, str]:
    """`{{#name: subject | ...}}` → ("#name", "subject")."""
    name, _, subject = str(function.name).partition(":")
    return name.strip(), subject.strip()


def _find_switch(code: Wikicode, subject: str) -> Template:
    for function in code.filter_templates():
        if _split_name(function) == (SWITCH, subject):
            return function
    raise TemplateShapeError(f"no switch on {subject}")


def _switch_cases(switch: Template) -> list[tuple[str, Wikicode]]:
    """(key, value) pairs; keys with no value of their own (`|a |b=1`) share the next one."""
    cases, pending = [], []
    for param in switch.params:
        if not param.showkey:
            pending.append(str(param.value).strip())
            continue
        cases.extend((key, param.value) for key in [*pending, str(param.name).strip()])
        pending = []
    if pending:
        raise TemplateShapeError(f"switch keys with no value after them: {pending}")
    keys = [key for key, _ in cases]
    if len(keys) != len(set(keys)):
        raise TemplateShapeError(f"a switch key appears twice: {keys}")
    unknown = [key for key in keys if key.startswith("#") and key != DEFAULT_KEY]
    if unknown:
        raise TemplateShapeError(f"unknown special switch keys: {unknown}")
    return cases


def _assigned(value: Wikicode, variable: str) -> str:
    """The number `value` itself (not a nested function) puts in `variable`, or "". The loop index in the name is ignored."""
    for function in value.filter_templates(recursive=False):
        name, subject = _split_name(function)
        if name == "#vardefine" and re.sub(r"\{\{.*\}\}", "", subject).strip() == variable:
            number = str(function.params[0].value).strip()
            if not number.isdecimal():
                raise TemplateShapeError(f"{variable} is set to {number!r}, not a number")
            return number
    return ""


def _required(value: Wikicode, variable: str, where: str) -> str:
    number = _assigned(value, variable)
    if not number:
        raise TemplateShapeError(f"{where} does not set {variable}")
    return number


def _category(value: Wikicode) -> str:
    match = _TRACKING_CATEGORY.search(str(value))
    return match.group(1) if match else ""


def _refuse_category(value: Wikicode, where: str) -> None:
    if _category(value):
        raise TemplateShapeError(f"{where} sets a tracking category, only a default is expected to")


def _unknown_subtype_category(value: Wikicode, main: str) -> str:
    """The category of a default subtype case; it must apply only when a subtype was typed."""
    category = _category(value)
    guards = [f for f in value.filter_templates(recursive=False) if _split_name(f) == (IF, SUB_EVENT_SUBJECT)]
    if category and not (len(guards) == 1 and len(guards[0].params) == 1 and _category(guards[0].params[0].value)):
        raise TemplateShapeError(f"the tracking category of {main} is not limited to a typed subtype")
    return category


def _stores_second_event(value: Wikicode) -> bool:
    return any(_split_name(f) == ("#arraydefine", SECOND_EVENT_ARRAY) for f in value.filter_templates())


def _sub_cases(main: str, value: Wikicode) -> list[tuple[str, Wikicode]] | None:
    """The (subtype key, value) pairs of a main event, or None when it does not look at the subtype."""
    nested = [f for f in value.filter_templates(recursive=False) if _split_name(f)[0] in (SWITCH, IF_EQUAL, IF)]
    if len(nested) > 1:
        raise TemplateShapeError(f"{main} has more than one condition")
    for function in nested:
        name, subject = _split_name(function)
        if name == IF or subject != SUB_EVENT_SUBJECT:
            raise TemplateShapeError(f"{main} has a condition that is not on the subtype")
        if name == SWITCH:
            return _switch_cases(function)
        if name == IF_EQUAL:
            if len(function.params) != 2:
                raise TemplateShapeError(f"{IF_EQUAL} under {main} is not a plain 'if equal, then'")
            expected, then = (param.value for param in function.params)
            return [(str(expected).strip(), then)]
    return None


def _main_rows(main: str, value: Wikicode, second_events: dict[str, str]) -> list[EventRow]:
    unknown = {_split_name(f)[0] for f in value.filter_templates()} - KNOWN_FUNCTIONS
    if unknown:
        raise TemplateShapeError(f"{main} uses unknown functions: {sorted(unknown)}")
    event_type = _required(value, "סוג אירוע", main)
    sub_cases = _sub_cases(main, value)
    direct_sub = _assigned(value, "תת אירוע")
    if sub_cases is None:
        _refuse_category(value, main)
        return [EventRow(f"{main} / {main}-{OTHER}", event_type, direct_sub)]
    if direct_sub:
        raise TemplateShapeError(f"{main} sets a subtype outside its subtype cases")

    default_sub, default_category = "", ""
    rows = []
    for key, sub_value in sub_cases:
        sub_type = _required(sub_value, "תת אירוע", f"{main}-{key}")
        if _stores_second_event(sub_value) != (f"{main}-{key}" in second_events):
            raise TemplateShapeError(f"{main}-{key}: the second-event trigger and the second-event switch disagree")
        if key == DEFAULT_KEY:
            default_sub, default_category = sub_type, _unknown_subtype_category(sub_value, main)
        else:
            _refuse_category(sub_value, f"{main}-{key}")
            rows.append(EventRow(f"{main}-{key}", event_type, sub_type))

    if default_category:  # the plain string is fine, an unknown subtype is not
        return [EventRow(main, event_type, default_sub), *rows,
                EventRow(f"{main}-{OTHER}", event_type, default_sub, tracking_category=default_category)]
    return [EventRow(f"{main} / {main}-{OTHER}", event_type, default_sub), *rows]


def _second_events(code: Wikicode) -> dict[str, str]:
    """Typed string → "type / sub" of the second event the template stores for it."""
    return {key: f"{_required(value, 'סוג אירוע משוכפל', key)} / {_required(value, 'תת אירוע משוכפל', key)}"
            for key, value in _switch_cases(_find_switch(code, DUPLICATE_SWITCH_SUBJECT))}


def parse_event_rows(template_text: str) -> tuple[list[EventRow], str]:
    """Every accepted string, plus the category an unknown main event lands in."""
    code = mw.parse(_COMMENT.sub("", template_text))
    second_events = _second_events(code)

    rows: list[EventRow] = []
    unknown_category = ""
    for main, value in _switch_cases(_find_switch(code, MAIN_SWITCH_SUBJECT)):
        if main == DEFAULT_KEY:
            unknown_category = _category(value)
        else:
            rows.extend(_main_rows(main, value, second_events))
    if not unknown_category:
        raise TemplateShapeError("the main switch has no default tracking category")

    unmatched = set(second_events) - {row.typed for row in rows}
    if unmatched:
        raise TemplateShapeError(f"second-event keys match no accepted string: {sorted(unmatched)}")
    return [replace(row, also_stores=second_events.get(row.typed, "")) for row in rows], unknown_category


def render_table(rows: list[EventRow], unknown_category: str) -> str:
    lines = [
        START_MARKER,
        f"<!-- Generated from [[{STORE_TEMPLATE}]]. Do not edit by hand, run: "
        "uv run python -m maccabipediabot.maintenance.events.export_event_types --write -->",
        "",
        "| Typed event | EventType | SubType | Note |",
        "|---|---|---|---|",
    ]
    for row in rows:
        typed = " / ".join(f"`{part}`" for part in row.typed.split(" / "))
        notes = []
        if row.also_stores:
            notes.append(f"also stores a second event, {row.also_stores}")
        if row.tracking_category:
            notes.append(f"**invalid**, page lands in `קטגוריה:{row.tracking_category}`")
        lines.append(f"| {typed} | {row.event_type} | {row.sub_type or '–'} | {'; '.join(notes)} |")
    lines.append(f"| any other main type | – | – | **invalid**, page lands in `קטגוריה:{unknown_category}` |")
    lines.append(END_MARKER)
    return "\n".join(lines)


def replace_between_markers(document: str, table: str) -> str:
    start, end = document.find(START_MARKER), document.find(END_MARKER)
    if start < 0 or end < start:
        raise ValueError(f"markers {START_MARKER} / {END_MARKER} not found in the knowledge file")
    return document[:start] + table + document[end + len(END_MARKER):]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true", help="rewrite the table in the knowledge file")
    args = parser.parse_args()

    import pywikibot
    from maccabipediabot.common.wiki_login import get_site

    rows, unknown_category = parse_event_rows(pywikibot.Page(get_site(), STORE_TEMPLATE).text)
    table = render_table(rows, unknown_category)
    document = KNOWLEDGE_FILE.read_text(encoding="utf-8")
    updated = replace_between_markers(document, table)
    print(table)
    if updated == document:
        print("knowledge file is up to date")
    elif args.write:
        KNOWLEDGE_FILE.write_text(updated, encoding="utf-8")
        print(f"rewrote the table in {KNOWLEDGE_FILE.name}")
    else:
        print("knowledge file is stale; run with --write")
        sys.exit(1)


if __name__ == "__main__":
    main()
