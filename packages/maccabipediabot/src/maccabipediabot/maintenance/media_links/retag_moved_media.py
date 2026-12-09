"""Point broken media tags at the game page they now belong to.

Takes the findings file of ``find_broken_media_links`` and fixes the tags its guard
marked fixable: a redirect left by a move of the same game (or a move that left no
redirect, found through the move log), or the right title
written in a spelling Cargo cannot match. Anything else is printed for a person,
unless named with ``--file`` after that person has looked (then the finding's target
is used as is).

    uv run python -m maccabipediabot.maintenance.media_links.retag_moved_media \
        --findings findings.json [--limit 1] [--skip <file title>] [--file <file title>] [--apply]

Dry run unless ``--apply``. Roll out as any bot write: dry run, ``--limit 1`` and open
the game page, then 5, then the rest.
"""
import argparse
import json
import logging
from pathlib import Path

from maccabipediabot.common.wiki_login import get_site
from maccabipediabot.common.wiki_purge import purge_pages
from maccabipediabot.maintenance.media_links import wiki_api
from maccabipediabot.maintenance.media_links.apply import retag_page

logger = logging.getLogger(__name__)

SUMMARY = "שיוך המשחק לכותרת הנוכחית של עמוד המשחק"


def select(findings: list[dict], *, chosen: set[str], skip: set[str]) -> tuple[list[dict], list[dict]]:
    """(to fix, left for a person). ``chosen`` files are fixed even if the guard said
    no, provided the finding has a target."""
    todo, left = [], []
    for f in findings:
        if f["file"] in skip:
            continue
        if f["target"] and (f["auto"] or f["file"] in chosen):
            todo.append(f)
        else:
            left.append(f)
    return todo, left


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--findings", type=Path, required=True)
    parser.add_argument("--limit", type=int, help="fix at most this many files")
    parser.add_argument("--skip", action="append", default=[], help="a file title to leave alone (repeatable)")
    parser.add_argument("--file", action="append", default=[],
                        help="a file title a person checked: fix it even if the guard said no (repeatable)")
    parser.add_argument("--apply", action="store_true", help="save; without it, only print the diffs")
    args = parser.parse_args()

    findings = json.loads(args.findings.read_text(encoding="utf-8"))
    todo, left = select(findings, chosen=set(args.file), skip=set(args.skip))
    if args.limit is not None:
        todo = todo[:args.limit]
    # The findings file may be a day old: a target that has since moved or vanished
    # would point the tag at another redirect.
    now = wiki_api.resolve_titles(sorted({f["target"] for f in todo}))
    stale = [f for f in todo if not now[f["target"]].exists or now[f["target"]].redirect_to]
    todo = [f for f in todo if f not in stale]
    left += [{**f, "reason": "the target changed since the scan: rerun the check"} for f in stale]
    site = get_site()
    changed_files, games = [], set()
    for f in todo:
        if retag_page(site, f["file"], f["title"], f["target"], summary=SUMMARY, dry_run=not args.apply):
            changed_files.append(f["file"])
            games.add(f["target"])
    # The game page's gallery is cached: purge it, and the files, so both show the fix.
    purge_pages(site, changed_files + sorted(games), dry_run=not args.apply, chunk_size=10)
    print(f"{'Fixed' if args.apply else 'Would fix'} {len(changed_files)} files on {len(games)} game pages")
    if left:
        print(f"{len(left)} need a person:")
        for f in left:
            print(f"  {f['file']} | {f['raw']} | {f['reason']}")


if __name__ == "__main__":
    main()
