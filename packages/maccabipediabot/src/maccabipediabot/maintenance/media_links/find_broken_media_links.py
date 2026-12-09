"""Daily check: media files whose game tag no longer names its game page exactly.

Reads every File page, resolves every game title its tags name, and lists the tags
that point at a redirect, at no page, or at the right page in a spelling Cargo cannot
match. Each finding carries the guard's verdict: can ``retag_moved_media`` fix
it alone, or does it need a person.

    uv run python -m maccabipediabot.maintenance.media_links.find_broken_media_links \
        --out findings.json --report report.txt [--baseline previous.json]

``--report`` is written only when there is something to say: the findings changed
since ``--baseline``, or it is Sunday and the list is not empty (a weekly reminder).
Read-only; no login.
"""
import argparse
import json
import logging
from collections import Counter
from datetime import date
from pathlib import Path

from maccabipediabot.maintenance.media_links import wiki_api
from maccabipediabot.maintenance.media_links.guard import decide
from maccabipediabot.maintenance.media_links.scan import REDIRECT, Finding, classify, collect_tags

logger = logging.getLogger(__name__)

FIX_COMMAND = ("download media_links_findings.json from this run's artifacts, then: uv run python -m "
               "maccabipediabot.maintenance.media_links.retag_moved_media --findings media_links_findings.json")
SUNDAY = 6


def scan() -> list[dict]:
    """Every broken tag on the wiki, with the guard's verdict, as JSON-ready dicts."""
    rows = collect_tags(wiki_api.iter_file_pages())
    logger.info("Read %d game tags", len(rows))
    titles = sorted({tag.title for _, _, tag in rows})
    findings = classify(rows, wiki_api.resolve_titles(titles))
    logger.info("%d unique titles, %d broken tags", len(titles), len(findings))
    cache: dict = {}
    return [with_verdict(f, cache) for f in findings]


def with_verdict(finding: Finding, cache: dict) -> dict:
    """The finding plus the guard's verdict. ``cache`` memoises wiki lookups within a run."""
    moved_to, rows = [], 0
    same_sport = finding.target and finding.target.split(":", 1)[0] == finding.title.split(":", 1)[0]
    if finding.kind == REDIRECT and same_sport:
        if finding.title not in cache:
            cache[finding.title] = wiki_api.moved_from(finding.title)
        if finding.target not in cache:
            cache[finding.target] = wiki_api.games_rows(finding.target)
        moved_to, rows = cache[finding.title], cache[finding.target]
    elif finding.target:
        rows = 1
    decision = decide(finding, moved_to=moved_to, target_rows=rows)
    return {**finding.to_dict(), "auto": decision.auto, "reason": decision.reason}


def _key(item: dict) -> tuple:
    return item["file"], item["raw"]


def should_report(findings: list[dict], baseline: list[dict] | None, today: date) -> bool:
    if baseline is None:
        return bool(findings)
    if {_key(f) for f in findings} != {_key(f) for f in baseline}:
        return True
    return bool(findings) and today.weekday() == SUNDAY


def render_report(findings: list[dict], baseline: list[dict] | None) -> str:
    """Plain text for the Telegram document: counts first, then one line per tag."""
    old = {_key(f) for f in baseline or []}
    auto = [f for f in findings if f["auto"]]
    manual = [f for f in findings if not f["auto"]]
    lines = [
        f"Media tags that miss their game page: {len(findings)}"
        f" ({sum(_key(f) not in old for f in findings)} new since the last run)",
        f"Fixable by the bot: {len(auto)}. Run: {FIX_COMMAND}",
        f"Need a look: {len(manual)}",
    ]
    for reason, count in Counter(f["reason"] for f in manual).most_common():
        lines.append(f"  {count} x {reason}")
    lines.append("By effect: " + ", ".join(f"{s}: {n}" for s, n in Counter(f["severity"] for f in findings).items()))
    for title, group in (("FIXABLE", auto), ("NEED A LOOK", manual)):
        lines += ["", title]
        for f in sorted(group, key=lambda f: (f["title"], f["file"])):
            new = "" if _key(f) in old else "[new] "
            lines.append(f"{new}{f['file']} | {f['param']}={f['raw']} | -> {f['target'] or '?'}"
                         f" | {f['kind']}, {f['severity']}" + ("" if f["auto"] else f" | {f['reason']}"))
    return "\n".join(lines) + "\n"


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, required=True, help="write all findings here (JSON)")
    parser.add_argument("--report", type=Path, required=True, help="write the Telegram report here, if any")
    parser.add_argument("--baseline", type=Path, help="the previous run's --out, to tell what changed")
    args = parser.parse_args()

    baseline = None
    if args.baseline and args.baseline.exists():
        baseline = json.loads(args.baseline.read_text(encoding="utf-8"))
    findings = scan()
    args.out.write_text(json.dumps(findings, ensure_ascii=False, indent=1), encoding="utf-8")
    if should_report(findings, baseline, date.today()):
        args.report.write_text(render_report(findings, baseline), encoding="utf-8")
        logger.info("Report written to %s", args.report)
    else:
        logger.info("Nothing new to report")
    print(f"{len(findings)} broken tags, {sum(f['auto'] for f in findings)} fixable by the bot")


if __name__ == "__main__":
    main()
