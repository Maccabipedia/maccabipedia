"""Manual check: media files whose game tag no longer names its game page exactly.

Reads every File page, resolves every game title its tags name, and lists the tags
that point at a redirect, at no page, or at the right page in a spelling Cargo cannot
match. Each finding carries the guard's verdict: can ``retag_moved_media`` fix
it alone, or does it need a person.

    uv run python -m maccabipediabot.maintenance.media_links.find_broken_media_links --out findings.json

Run it after a move done by hand on the wiki (``move_game_page`` retags by itself).
Read-only; no login. A full run takes a few minutes.
"""
import argparse
import json
import logging
from collections import Counter
from pathlib import Path

from maccabipediabot.maintenance.media_links import wiki_api
from maccabipediabot.maintenance.media_links.guard import decide
from maccabipediabot.maintenance.media_links.scan import REDIRECT, Finding, classify, collect_tags

logger = logging.getLogger(__name__)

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


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, required=True, help="write all findings here (JSON)")
    args = parser.parse_args()

    findings = scan()
    args.out.write_text(json.dumps(findings, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(findings)} broken tags, {sum(f['auto'] for f in findings)} fixable by the bot")
    for reason, count in Counter(f["reason"] for f in findings if not f["auto"]).most_common():
        print(f"  need a look: {count} x {reason}")
    print(f"Findings in {args.out}. Fix with: uv run python -m "
          f"maccabipediabot.maintenance.media_links.retag_moved_media --findings {args.out}")


if __name__ == "__main__":
    main()
