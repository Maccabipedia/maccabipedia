"""Manual check: media files whose game tag no longer names its game page exactly.

Reads every File page, resolves every game title its tags name, and lists the tags
that point at a redirect, at no page, or at the right page in a spelling Cargo cannot
match. Each finding carries the guard's verdict: can ``retag_moved_media`` fix
it alone, or does it need a person. For a title that names no page, the move log is
read first: a page moved without a redirect looks like a typo but is a rename.

    uv run python -m maccabipediabot.maintenance.media_links.find_broken_media_links --out findings.json

Run it after a move done by hand on the wiki (``move_game_page`` retags by itself).
Read-only; no login. A full run takes a few minutes.
"""
import argparse
import json
import logging
from collections import Counter
from dataclasses import replace
from pathlib import Path

from maccabipediabot.maintenance.media_links import wiki_api
from maccabipediabot.maintenance.media_links.guard import decide
from maccabipediabot.maintenance.media_links.scan import (
    MISSING,
    REDIRECT,
    Finding,
    classify,
    collect_tags,
    severity,
)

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


MAX_MOVE_HOPS = 5


def follow_moves(title: str, moved_from=None, resolve=None) -> tuple[list[str], str | None]:
    """Where the move log leads from ``title``: every title on the way, and the last one
    if it exists now (None if the page was never moved or the trail ends nowhere).

    A page moved without a redirect looks like a typo, but the move log still says where
    it went: on 2026-12-09 all six "missing" game titles were such renames, by bot and by
    hand (structure knowledge §7b).
    """
    moved_from = moved_from or wiki_api.moved_from
    resolve = resolve or wiki_api.resolve_titles
    hops: list[str] = []
    current = title
    for _ in range(MAX_MOVE_HOPS):
        moves = moved_from(current)  # newest first
        if not moves or moves[0] == title or moves[0] in hops:
            break
        current = moves[0]
        hops.append(current)
    if not hops:
        return [], None
    now = resolve([hops[-1]])[hops[-1]]
    if not now.exists:
        return hops, None
    return hops, now.redirect_to or hops[-1]


def with_verdict(finding: Finding, cache: dict) -> dict:
    """The finding plus the guard's verdict. ``cache`` memoises wiki lookups within a run."""
    moved_to, rows = [], 0
    if finding.kind == MISSING:
        if ("trail", finding.title) not in cache:
            cache[("trail", finding.title)] = follow_moves(finding.title)
        hops, target = cache[("trail", finding.title)]
        if target:
            prefix = finding.title.split(":", 1)[0]
            finding = replace(finding, target=target,
                              severity=severity(prefix, finding.template, finding.title, target))
            # Only the first move, as for a redirect: a chain goes to a person.
            moved_to = hops[:1]
    same_sport = finding.target and finding.target.split(":", 1)[0] == finding.title.split(":", 1)[0]
    if finding.kind in (REDIRECT, MISSING) and same_sport:
        if finding.kind == REDIRECT:
            if ("moves", finding.title) not in cache:
                cache[("moves", finding.title)] = wiki_api.moved_from(finding.title)
            moved_to = cache[("moves", finding.title)]
        if ("rows", finding.target) not in cache:
            cache[("rows", finding.target)] = wiki_api.games_rows(finding.target)
        rows = cache[("rows", finding.target)]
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
