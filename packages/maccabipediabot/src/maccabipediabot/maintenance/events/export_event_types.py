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
from dataclasses import dataclass
from pathlib import Path

STORE_TEMPLATE = "תבנית:קטלוג משחקים/הזנת אירועי משחק לטבלת אירועי משחק"
KNOWLEDGE_FILE = Path(__file__).resolve().parents[6] / ".claude" / "maccabipedia_structure_knowledge.md"
START_MARKER = "<!-- event-types:start -->"
END_MARKER = "<!-- event-types:end -->"

MAIN_SWITCH_ANCHOR = "{{#בחר: {{#arrayindex: פירוק לתת אירוע|0}}"
DUPLICATE_SWITCH_ANCHOR = "{{#בחר: {{#arrayindex: שכפול אירועים |2}}"
DEFAULT_KEY = "#ברירת מחדל"
SUB_SEPARATOR = "-"

_EVENT_TYPE = re.compile(r"#vardefine:\s*סוג אירוע\s*\{\{#var:[^}]*\}\}\s*\|\s*(\d+)")
_SUB_TYPE = re.compile(r"#vardefine:\s*תת אירוע\s*\{\{#var:[^}]*\}\}\s*\|\s*(\d+)")
_DUP_EVENT_TYPE = re.compile(r"#vardefine:\s*סוג אירוע משוכפל\s*\|\s*(\d+)")
_DUP_SUB_TYPE = re.compile(r"#vardefine:\s*תת אירוע משוכפל\s*\|\s*(\d+)")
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


def _block_end(text: str, start: int) -> int:
    """Index just past the `}}` that closes the `{{` at `start`."""
    depth = 0
    i = start
    while i < len(text) - 1:
        pair = text[i:i + 2]
        if pair == "{{":
            depth += 1
            i += 2
        elif pair == "}}":
            depth -= 1
            i += 2
            if depth == 0:
                return i
        else:
            i += 1
    raise TemplateShapeError(f"unclosed {{{{ at offset {start}")


def _split_top_level(text: str, sep: str = "|") -> list[str]:
    """Split on `sep` where it is outside every nested {{ }} and [[ ]]."""
    parts, depth, current, i = [], 0, [], 0
    while i < len(text):
        pair = text[i:i + 2]
        if pair in ("{{", "[["):
            depth += 1
            current.append(pair)
            i += 2
        elif pair in ("}}", "]]"):
            depth -= 1
            current.append(pair)
            i += 2
        elif text[i] == sep and depth == 0:
            parts.append("".join(current))
            current = []
            i += 1
        else:
            current.append(text[i])
            i += 1
    parts.append("".join(current))
    return parts


def _parser_function(text: str, anchor_start: int) -> tuple[str, list[str]]:
    """For `{{#name: a | b | c}}` at `anchor_start`, return (name, [a, b, c])."""
    end = _block_end(text, anchor_start)
    inner = text[anchor_start + 2:end - 2]
    name, _, rest = inner.partition(":")
    return name.strip(), _split_top_level(rest)


def _switch_cases(args: list[str]) -> list[tuple[str, str]]:
    """#בחר args after the subject → (key, value) pairs, with fall-through keys sharing the next value."""
    cases, pending = [], []
    for arg in args[1:]:
        key, eq, value = arg.partition("=")
        key = key.strip()
        if not eq:
            if key:
                pending.append(key)
            continue
        for fall_through in pending:
            cases.append((fall_through, value))
        pending = []
        cases.append((key, value))
    if pending:
        raise TemplateShapeError(f"fall-through keys with no value after them: {pending}")
    return cases


def _first_nested(value: str) -> tuple[str, list[str]] | None:
    """The first #בחר / #שווה parser function inside `value`, if any."""
    match = re.search(r"\{\{#(בחר|שווה):", value)
    return _parser_function(value, match.start()) if match else None


def _sub_type(value: str, where: str) -> str:
    match = _SUB_TYPE.search(value)
    if not match:
        raise TemplateShapeError(f"no subtype set for {where}")
    return match.group(1)


def _category(value: str) -> str:
    match = _TRACKING_CATEGORY.search(value)
    return match.group(1) if match else ""


def _main_rows(main: str, value: str) -> list[EventRow]:
    event_match = _EVENT_TYPE.search(value)
    if not event_match:
        raise TemplateShapeError(f"no event type set for {main!r}")
    event_type = event_match.group(1)
    nested = _first_nested(value)
    if nested is None:
        direct_sub = _SUB_TYPE.search(value)
        return [EventRow(main, event_type, direct_sub.group(1) if direct_sub else "")]

    name, args = nested
    rows: list[EventRow] = []
    if name == "שווה":
        if len(args) < 3:
            raise TemplateShapeError(f"#שווה under {main!r} has {len(args)} args")
        rows.append(EventRow(f"{main}{SUB_SEPARATOR}{args[1].strip()}", event_type, _sub_type(args[2], main)))
        rows.append(EventRow(f"{main} / {main}{SUB_SEPARATOR}<other>", event_type, ""))
        return rows

    default: EventRow | None = None
    for key, sub_value in _switch_cases(args):
        if key == DEFAULT_KEY:
            sub = _sub_type(sub_value, f"{main} default")
            category = _category(sub_value)
            if category:
                rows.append(EventRow(main, event_type, sub))
                default = EventRow(f"{main}{SUB_SEPARATOR}<other>", event_type, sub, tracking_category=category)
            else:
                default = EventRow(f"{main} / {main}{SUB_SEPARATOR}<other>", event_type, sub)
            continue
        rows.append(EventRow(f"{main}{SUB_SEPARATOR}{key}", event_type, _sub_type(sub_value, f"{main}-{key}")))
    if default is None:
        default = EventRow(f"{main} / {main}{SUB_SEPARATOR}<other>", event_type, "")
    rows.append(default)
    return rows


def _duplicates(text: str) -> dict[str, str]:
    """Typed string → "type / sub" of the second event the template stores for it."""
    start = text.find(DUPLICATE_SWITCH_ANCHOR)
    if start < 0:
        raise TemplateShapeError("duplicate-event switch not found")
    _, args = _parser_function(text, start)
    found = {}
    for key, value in _switch_cases(args):
        event_match, sub_match = _DUP_EVENT_TYPE.search(value), _DUP_SUB_TYPE.search(value)
        if not (event_match and sub_match):
            raise TemplateShapeError(f"duplicate {key!r} lacks a type or subtype")
        found[key] = f"{event_match.group(1)} / {sub_match.group(1)}"
    return found


def parse_event_rows(template_text: str) -> tuple[list[EventRow], str]:
    """Every accepted string, plus the category an unknown main event lands in."""
    text = _COMMENT.sub("", template_text)
    start = text.find(MAIN_SWITCH_ANCHOR)
    if start < 0:
        raise TemplateShapeError("main event switch not found")
    _, args = _parser_function(text, start)
    duplicates = _duplicates(text)

    rows: list[EventRow] = []
    unknown_category = ""
    for main, value in _switch_cases(args):
        if main == DEFAULT_KEY:
            unknown_category = _category(value)
            continue
        rows.extend(_main_rows(main, value))
    if not unknown_category:
        raise TemplateShapeError("main switch has no default tracking category")

    unused = set(duplicates) - {row.typed for row in rows}
    if unused:
        raise TemplateShapeError(f"duplicate-event keys match no accepted string: {sorted(unused)}")
    rows = [EventRow(r.typed, r.event_type, r.sub_type, r.tracking_category, duplicates.get(r.typed, ""))
            for r in rows]
    return rows, unknown_category


def render_table(rows: list[EventRow], unknown_category: str, names: dict[str, str]) -> str:
    """The markdown table, with the Cargo mapping tables' description of each number."""
    def code(typed: str) -> str:
        return " / ".join(f"`{part}`" for part in typed.split(" / "))

    lines = [
        START_MARKER,
        f"<!-- Generated from [[{STORE_TEMPLATE}]] by "
        "`maintenance/events/export_event_types.py --write`. Do not edit by hand. -->",
        "",
        "| Typed in `|אירועי שחקנים=` | EventType | SubType | Name in the mapping tables | Note |",
        "|---|---|---|---|---|",
    ]
    for row in rows:
        name = names.get(row.sub_type) or names.get(f"type:{row.event_type}", "")
        notes = []
        if row.also_stores:
            notes.append(f"also stores {row.also_stores}")
        if row.tracking_category:
            notes.append(f"page lands in קטגוריה:{row.tracking_category}")
        lines.append(f"| {code(row.typed)} | {row.event_type} | {row.sub_type or '–'} | {name} | {'; '.join(notes)} |")
    lines.append(f"| any other main type | – | – | | page lands in קטגוריה:{unknown_category} |")
    lines.append(END_MARKER)
    return "\n".join(lines)


def replace_between_markers(document: str, table: str) -> str:
    start, end = document.find(START_MARKER), document.find(END_MARKER)
    if start < 0 or end < start:
        raise ValueError(f"markers {START_MARKER} / {END_MARKER} not found in the knowledge file")
    return document[:start] + table + document[end + len(END_MARKER):]


def _mapping_names(site) -> dict[str, str]:
    names = {}
    for table, prefix in (("Games_Events_Mapping", "type:"), ("Games_Sub_Events_Mapping", "")):
        rows = site.simple_request(action="cargoquery", tables=table,
                                   fields="EventType,EventString", limit=500).submit()["cargoquery"]
        for row in rows:
            names[prefix + row["title"]["EventType"]] = row["title"]["EventString"]
    return names


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--write", action="store_true", help="rewrite the table in the knowledge file")
    args = parser.parse_args()

    import pywikibot
    from maccabipediabot.common.wiki_login import get_site

    site = get_site()
    rows, unknown_category = parse_event_rows(pywikibot.Page(site, STORE_TEMPLATE).text)
    table = render_table(rows, unknown_category, _mapping_names(site))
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
