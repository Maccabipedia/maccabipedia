"""Check a crawl's findings against the wiki and against their own source, before a person sees them.

    uv run python -m maccabipediabot.maintenance.sources.check .claude/tmp/mysite
    uv run python -m maccabipediabot.maintenance.sources.check .claude/tmp/mysite --wiki-only

Reads ``findings.jsonl`` and the crawl's totals from the folder (``findings.Crawl`` writes both).
Writes ``checked.jsonl``: per finding, what the wiki has now and what the page already carries,
what a reader sees at the source, and one outcome:

* ``decide``: ready for a person or for the table in CLAUDE.md section 0.1
* ``needs press``: a value or a new game with no word on the newspapers yet. Add it to
  ``press.json``: ``{"<row id>": {"says": "ידיעות אחרונות 8.12.1972, עמ' 2: 5,000", "images": ["clip.jpg"]}}``
* ``drop``: the wiki has it, or the source does not hold up
* ``NOT CHECKED``: say so on the row wherever it is shown

Read-only, and resumable: pages of the source are kept in ``web/``. Exit code: 0 checked, 1 some
lines or items are unaccounted for, 2 the source blocks us.
"""
import argparse
import hashlib
import json
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path

from maccabipediabot.maintenance.media_links.wiki_api import page_texts
from maccabipediabot.maintenance.sources import findings, reader_side, wiki_side
from maccabipediabot.maintenance.sources.names import squash

DECIDE, NEEDS_PRESS, DROP, NOT_CHECKED = "decide", "needs press", "drop", "NOT CHECKED"
_VALUE_KINDS = ("field", "missing_game")
_PAGE_KINDS = ("field", "article_link")


def row_id(finding: dict) -> str:
    """Stays the same between runs, so notes and answers can name a row."""
    parts = [str(finding.get(k, "")) for k in ("kind", "url", "game_page", "field", "site_value", "wikitext", "date", "opponent", "title", "player", "number")]
    return hashlib.sha1("|".join(parts).encode()).hexdigest()[:8]


def compare_all(rows: list[dict], pages: dict[str, wiki_side.Page]) -> list[wiki_side.Verdict]:
    listed = ""
    if any(r["kind"] == "new_source" for r in rows):
        listed = page_texts([wiki_side.SOURCES_PAGE])[wiki_side.SOURCES_PAGE]
    verdicts = []
    for row in rows:
        if row["kind"] in _PAGE_KINDS:
            verdicts.append(wiki_side.compare(row, pages.get(row["game_page"])))
        elif row["kind"] == "missing_game":
            verdicts.append(wiki_side.missing_game(row))
        elif row["kind"] == "new_source":
            verdicts.append(wiki_side.new_source(row, listed))
        else:
            verdicts.append(wiki_side.Verdict(wiki_side.CANNOT_TELL, why=f"no comparison for {row['kind']}: look at the wiki"))
    return verdicts


def outcome(row: dict, wiki: wiki_side.Verdict, source: reader_side.Verdict, press: str) -> str:
    if wiki.status == wiki_side.ALREADY or source.status == reader_side.FAIL:
        return DROP
    if wiki.status in (wiki_side.CANNOT_TELL, wiki_side.NO_PAGE) or source.status == reader_side.CANNOT_OPEN:
        return NOT_CHECKED
    if row["kind"] in _VALUE_KINDS and not press:
        return NEEDS_PRESS
    return DECIDE


def press_note(row: dict, notes: dict) -> dict:
    """{"says", "images"}: what the newspapers say, from press.json or from the crawl itself."""
    note = notes.get(row_id(row)) or {}
    own = str(row.get("press") or "")
    return {"says": note.get("says") or ("" if own == "not_checked" else own), "images": note.get("images", [])}


def same_finding(row: dict) -> tuple:
    """Equal for one finding that a crawl reported twice, from two captures or two pages."""
    value = row.get("site_value") or wiki_side.original(wiki_side.first_link(row.get("wikitext", "")))
    return row["kind"], row.get("game_page"), row.get("field"), squash(value)


def check(folder: Path, *, wiki_only: bool) -> tuple[list[dict], list[str]]:
    rows, problems = findings.load(folder / "findings.jsonl")
    pages = wiki_side.load_pages([r["game_page"] for r in rows if r["kind"] in _PAGE_KINDS])
    verdicts = compare_all(rows, pages)
    notes_file = folder / "press.json"
    notes = json.loads(notes_file.read_text(encoding="utf-8")) if notes_file.exists() else {}
    web = reader_side.Web(folder / "web")
    heartbeat = findings.Heartbeat(folder / "check_progress.json", len(rows), "checked")
    checked, seen = [], set()
    for number, (row, wiki) in enumerate(zip(rows, verdicts), 1):
        page = pages.get(row.get("game_page"))
        twice = row["kind"] in _PAGE_KINDS and same_finding(row) in seen
        seen.add(same_finding(row))
        if wiki_only:
            source = reader_side.Verdict(reader_side.CANNOT_OPEN, "run without --wiki-only")
        elif wiki.status == wiki_side.ALREADY or twice:
            source = reader_side.Verdict(reader_side.CANNOT_OPEN, "not opened: the row is dropped anyway")
        else:
            source = reader_side.check(row, web)
        press = press_note(row, notes)
        checked.append({"id": row_id(row), "outcome": DROP if twice else outcome(row, wiki, source, press["says"]),
                        "reported_twice": twice, "false_claim": wiki_side.claim_is_false(row, wiki),
                        "wiki": asdict(wiki), "wiki_page": page.title if page else "",
                        "page_sources": page.sources() if page else [],
                        "source": asdict(source), "press": press, "finding": row})
        heartbeat.beat(number, row["url"])
    return checked, problems


def summary(folder: Path, checked: list[dict], problems: list[str]) -> tuple[str, bool]:
    """(what to say about the job, whether every item is accounted for)."""
    lines, complete = [], not problems
    if (folder / "crawl.json").exists():
        t = findings.totals(folder)
        complete = complete and not t["unaccounted"]
        skipped = ", ".join(f"{n} {why}" for why, n in t["skipped"].items()) or "none"
        lines.append(f"{t['site']}: {t['total']} items, {t['covered']} covered, skipped: {skipped}"
                     + (f", UNACCOUNTED {t['unaccounted']}" if t["unaccounted"] else ""))
    else:
        complete = False
        lines.append("Items in the source: NOT CHECKED (no crawl.json, see findings.Crawl)")
    lines.append(f"{len(checked)} findings: " + ", ".join(f"{n} {k}" for k, n in Counter(r["outcome"] for r in checked).most_common()))
    lines += [f"  {n:4} {kind}: wiki {wiki}, source {source}" for (kind, wiki, source), n in
              sorted(Counter((r["finding"]["kind"], r["wiki"]["status"], r["source"]["status"]) for r in checked).items())]
    false = [r for r in checked if r["false_claim"]]
    if false:
        quoted = sum('"' in r["finding"].get("game_page", "") for r in false)
        lines.append(f"{len(false)} rows say the wiki has nothing where it has something ({quoted} on pages with a \" in the name): "
                     "the crawl's own lookup is broken, or the pages changed since")
    if problems:
        lines += [f"{len(problems)} lines do not follow the format:", *(f"  {p}" for p in problems[:10])]
    return "\n".join(lines), complete


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path, help="the crawl's folder, with findings.jsonl")
    parser.add_argument("--wiki-only", action="store_true", help="skip opening the sources; rows stay NOT CHECKED")
    args = parser.parse_args(argv)
    try:
        checked, problems = check(args.folder, wiki_only=args.wiki_only)
    except reader_side.Blocked as error:
        print(f"STOPPED: {error}")
        return 2
    with (args.folder / "checked.jsonl").open("w", encoding="utf-8") as file:
        file.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in checked)
    text, complete = summary(args.folder, checked, problems)
    print(text)
    return 0 if complete else 1


if __name__ == "__main__":
    sys.exit(main())
