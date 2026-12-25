"""Check a crawl's findings against the wiki and against their own source, before a person sees them.

    uv run python -m maccabipediabot.maintenance.sources.check .claude/tmp/mysite
    uv run python -m maccabipediabot.maintenance.sources.check .claude/tmp/mysite --wiki-only

Reads ``findings.jsonl`` and the crawl's totals from the folder (``findings.Crawl`` writes both).
Writes ``checked.jsonl``: per finding, what the wiki has now and what the page already carries,
what a reader sees at the source, and one outcome:

* ``decide``: ready for a person or for the table in CLAUDE.md section 0.1
* ``needs press``: a value or a new game with no word on the newspapers yet. Add it to
  ``press.json``, with the clip: ``{"<row id>": {"verdict": "agrees", "says": "ידיעות אחרונות
  8.12.1972, עמ' 2: 5,000", "images": ["clip.jpg"]}}``. The verdict is ``agrees``, ``differs``,
  or ``nothing`` when you looked and found none (the row then stays here)
* ``drop``: the wiki has it, or the source does not hold up
* ``NOT CHECKED``: say so on the row wherever it is shown

Read-only, and resumable: pages of the source are kept in ``web/``. Exit code: 0 checked, 1 some
lines or items are unaccounted for, or a source was read in part and nobody said why, 2 the source
blocks us.
"""
import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path

from maccabipediabot.maintenance.media_links.wiki_api import page_texts
from maccabipediabot.maintenance.sources import findings, reader_side, wiki_side
from maccabipediabot.maintenance.sources.names import squash

DECIDE, NEEDS_PRESS, DROP, NOT_CHECKED = "decide", "needs press", "drop", "NOT CHECKED"
PRESS_AGREES, PRESS_DIFFERS, PRESS_NOTHING = "agrees", "differs", "nothing"
PRESS_VERDICTS = (PRESS_AGREES, PRESS_DIFFERS, PRESS_NOTHING)
_SUSPICIOUS = 5  # this many conflicts in one field, and fewer that agree
_VALUE_KINDS = ("field", "missing_game")
_PAGE_KINDS = ("field", "article_link")


def row_id(finding: dict) -> str:
    """Stays the same between runs, so notes and answers can name a row."""
    parts = [str(finding.get(k, "")) for k in ("kind", "url", "game_page", "field", "site_value", "wikitext", "sport", "date", "opponent", "title", "season", "player", "number")]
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
    if wiki.status in (wiki_side.CANNOT_TELL, wiki_side.NO_PAGE) or source.status == reader_side.CANNOT_TELL:
        return NOT_CHECKED
    if row["kind"] in _VALUE_KINDS and press not in (PRESS_AGREES, PRESS_DIFFERS):
        return NEEDS_PRESS
    return DECIDE


def load_press(folder: Path) -> dict[str, dict]:
    """press.json, checked: a note counts only with what the paper says and a clip that shows it."""
    path = folder / "press.json"
    notes = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    for row, note in notes.items():
        if note.get("verdict") not in PRESS_VERDICTS or not note.get("says"):
            raise SystemExit(f"press.json, {row}: needs says, and a verdict of {', '.join(PRESS_VERDICTS)}")
        images = note.setdefault("images", [])
        if note["verdict"] != PRESS_NOTHING and not images:
            raise SystemExit(f"press.json, {row}: {note['verdict']} needs the clip, in images")
        lost = [i for i in images if not (folder / i).is_file()]
        if lost:
            raise SystemExit(f"press.json, {row}: no such file: {', '.join(lost)}")
    return notes


def same_finding(row: dict) -> tuple:
    """Equal for one finding that a crawl reported twice, from two captures or two pages."""
    value = row.get("site_value") or wiki_side.original(wiki_side.first_link(row.get("wikitext", "")))
    return row["kind"], row.get("game_page"), row.get("field"), squash(value)


def check(folder: Path, *, wiki_only: bool) -> tuple[list[dict], list[str], str]:
    """(every finding with its outcome, the lines that are not findings, the block that stopped us)."""
    rows, problems = findings.load(folder / "findings.jsonl")
    press = load_press(folder)
    pages = wiki_side.load_pages([r["game_page"] for r in rows if r["kind"] in _PAGE_KINDS])
    verdicts = compare_all(rows, pages)
    scores = defaultdict(set)  # the scores the crawl read in an article: do they agree with the wiki?
    for r, v in zip(rows, verdicts):
        if r["kind"] == "field" and wiki_side.is_score(r):
            scores[r["url"], r["game_page"]].add(v.status == wiki_side.ALREADY)
    web = reader_side.Web(folder / "web")
    heartbeat = findings.Heartbeat(folder / "check_progress.json", len(rows), "checked")
    checked, kept, blocked = [], set(), ""
    for number, (row, wiki) in enumerate(zip(rows, verdicts), 1):
        page = pages.get(row.get("game_page"))
        # Only of a copy that holds up: the second capture of a dead page may be alive.
        twice = row["kind"] in _PAGE_KINDS and same_finding(row) in kept
        source = reader_side.Verdict(reader_side.CANNOT_TELL, blocked or "not opened")
        if not (wiki_only or blocked or twice or wiki.status == wiki_side.ALREADY):
            try:
                agrees = scores.get((row["url"], row.get("game_page")), set())
                source = reader_side.check(row, web, wiki_side.score_of(page), score_agrees=agrees == {True})
                if row["kind"] == "article_link" and source.status == reader_side.OK and False in agrees:
                    source = reader_side.Verdict(reader_side.WEAK, "the crawl read another score there, is it about this game?", source.quote)
            except reader_side.Blocked as error:
                blocked = str(error)
                source = reader_side.Verdict(reader_side.CANNOT_TELL, blocked)
        note = press.get(row_id(row), {"verdict": "", "says": "", "images": []})
        result = DROP if twice else outcome(row, wiki, source, note["verdict"])
        if result in (DECIDE, NEEDS_PRESS):
            kept.add(same_finding(row))
        checked.append({"id": row_id(row), "outcome": result, "reported_twice": twice,
                        "false_claim": wiki_side.claim_is_false(row, wiki),
                        "wiki": asdict(wiki), "wiki_page": page.title if page else "",
                        "page_sources": page.sources() if page else [],
                        "source": asdict(source), "press": note, "finding": row})
        heartbeat.beat(number, row["url"])
    return checked, problems, blocked


def _what(finding: dict) -> str:
    return f"field {finding['field']}" if finding["kind"] == "field" else finding["kind"]


def summary(folder: Path, checked: list[dict], problems: list[str]) -> tuple[str, bool]:
    """(what to say about the job, whether every item is accounted for)."""
    lines, complete = [], not problems
    if (folder / "crawl.json").exists():
        t = findings.totals(folder)
        complete = complete and not t["unaccounted"]
        skipped = ", ".join(f"{n} {why}" for why, n in t["skipped"].items()) or "none"
        lines.append(f"{t['site']}: {t['total']} items, {t['covered']} covered, skipped: {skipped}"
                     + (f", UNACCOUNTED {t['unaccounted']}" if t["unaccounted"] else ""))
        lines.append(f"  {t['from_leads']} of the items are leads that other items gave")
        if t["leads_not_asked"]:
            # Reported and not failed, like a part left unread with a reason: the hand-over carries it.
            lines.append(f"  Leads: NOT CHECKED for {t['leads_not_asked']} items, covered before a crawl had to say its leads."
                         " Put this in the hand-over, or say them with crawl.leads_of()")
    else:
        complete = False
        lines.append("Items in the source: NOT CHECKED (no crawl.json, see findings.Crawl)")
    partly = findings.partly_read(folder)
    complete = complete and not any(findings.open_parts(reading) for reading in partly.values())
    if partly:
        lines.append(f"{len(partly)} sources were read only in part. Put this in the hand-over:")
    for url, reading in partly.items():
        lines.append(f"  {url}")
        lines += [f"    {part}: {a['read']} of {'?' if a['of'] is None else a['of']}, {a['why'] or 'OPEN: read on, or say why not'}"
                  for part, a in findings.unread(reading).items()]
    lines.append(f"{len(checked)} findings: " + ", ".join(f"{n} {k}" for k, n in Counter(r["outcome"] for r in checked).most_common()))
    lines += [f"  {n:4} {kind}: wiki {wiki}, source {source}" for (kind, wiki, source), n in
              sorted(Counter((_what(r["finding"]), r["wiki"]["status"], r["source"]["status"]) for r in checked).items())]
    values = defaultdict(Counter)
    for r in checked:
        if r["finding"]["kind"] == "field":
            values[r["finding"]["field"]][r["wiki"]["status"]] += 1
    for name, n in sorted(values.items()):
        if n[wiki_side.DIFFERS] >= _SUSPICIOUS and n[wiki_side.DIFFERS] > n[wiki_side.ALREADY]:
            lines.append(f"{name}: {n[wiki_side.DIFFERS]} values differ from the wiki and only {n[wiki_side.ALREADY]} agree: "
                         "the parser probably reads the wrong thing. Read some of them before going on")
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
    checked, problems, blocked = check(args.folder, wiki_only=args.wiki_only)
    with (args.folder / "checked.jsonl").open("w", encoding="utf-8") as file:
        file.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in checked)
    text, complete = summary(args.folder, checked, problems)
    print(text)
    if blocked:
        print(f"STOPPED opening sources: {blocked}")
        return 2
    return 0 if complete else 1


if __name__ == "__main__":
    sys.exit(main())
