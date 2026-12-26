"""Turn checked findings into cards on the decisions page, and the owner's answers into edits.

    uv run python -m maccabipediabot.maintenance.sources.cards .claude/tmp/mysite
    uv run python -m maccabipediabot.maintenance.sources.cards .claude/tmp/mysite --answers answers.jsonl

The first form reads ``checked.jsonl`` and writes ``cards/decisions/<id>.json``, one card per wiki page and
kind of change, plus one that accepts every addition whose source passed all the checks. Only
``decide`` rows get a card. A card is a document of the page's ``decisions`` collection; its
images are in ``cards/img/`` and go up with the page's files. ``cards/rows.json`` keeps the rows as
they were shown; leave it there.

The second form reads the ``answers`` collection as saved from the page and writes
``approved.jsonl`` for ``wiki_apply``: the rows of the cards answered yes, no others. Rows that
``wiki_apply`` cannot write (a new game page, an event line, a score) are listed, not dropped.
"""
import argparse
import hashlib
import json
import re
import shutil
import sys
from collections import defaultdict
from pathlib import Path
from urllib.parse import quote

from maccabipediabot.maintenance import wiki_apply
from maccabipediabot.maintenance.sources import check, reader_side, wiki_side

YES, NO = "כן", "לא"
ACCEPT_ALL = "accept-all"
_SLOT = re.compile(r"^\|כתבה[N\d]*=")
_ADD, _CHANGE = "add", "change"
_PRESS = {check.PRESS_AGREES: "מסכים עם המקור", check.PRESS_DIFFERS: "לא מסכים עם המקור", check.PRESS_NOTHING: "לא נמצא"}


def _wiki_url(title: str) -> str:
    return "https://www.maccabipedia.co.il/" + quote(title.replace(" ", "_"))


def _claim(row: dict) -> str:
    """What the row would do, in one line."""
    finding = row["finding"]
    match finding["kind"]:
        case "article_link":
            return f"קישור: {_SLOT.sub('', finding['wikitext'])}"
        case "field":
            return f"{finding['field']}: במקור {finding['site_value']}, בוויקי {row['wiki']['wiki_now'] or 'ריק'}"
        case "missing_game":
            return f"משחק חסר: {finding['date']} {finding['opponent']} {finding.get('score') or ''}".rstrip()
    return f"{finding['title']}: {finding['what']}"


def _proof(row: dict) -> str:
    said = [f"במקור: {row['source']['quote']}" if row["source"]["quote"] else "",
            f"בעיתונות ({_PRESS[row['press']['verdict']]}): {row['press']['says']}" if row["press"]["says"] else "",
            f"הערת הבדיקה: {row['wiki']['why']}" if row["wiki"]["status"] == wiki_side.DIFFERS else "",
            f"המקור נבדק חלקית: {row['source']['why']}" if row["source"]["status"] != reader_side.OK else ""]
    return " ".join(filter(None, said))


def group(rows: list[dict]) -> dict[str, list[dict]]:
    """Card id -> its rows: one card for each page and kind of change. The id is made from what
    the card says, so a yes can never be read as a yes to something else."""
    groups = defaultdict(list)
    for row in rows:
        if row["outcome"] == check.DECIDE:
            change = _CHANGE if row["wiki"]["status"] == wiki_side.DIFFERS else _ADD
            groups[row["wiki_page"] or row["id"], change].append(row)
    return {f"{_digest([[r['id'], r['wiki']['wiki_now'], r['press']['says']] for r in found])}-{change}": found
            for (_, change), found in groups.items()}


def _digest(content: object) -> str:
    return hashlib.sha1(json.dumps(content, ensure_ascii=False).encode()).hexdigest()[:10]


def _safe(row: dict) -> bool:
    """May go in the one card that accepts many."""
    return (row["wiki"]["status"] != wiki_side.DIFFERS and row["source"]["status"] == reader_side.OK
            and row["press"]["verdict"] != check.PRESS_DIFFERS)


def images_of(card_id: str, rows: list[dict]) -> dict[str, str]:
    """The name each proof image gets on the page -> the file in the crawl's folder."""
    images = [i for r in rows for i in r["press"]["images"]]
    return {f"img/{card_id}-{n}{Path(i).suffix.lower()}": i for n, i in enumerate(images, 1)}


def make_card(card_id: str, rows: list[dict], order: float) -> dict:
    page = rows[0]["wiki_page"]
    links = [{"t": page, "u": _wiki_url(page)}] if page else []
    links += [{"t": f"המקור {n}", "u": r["finding"]["url"]} for n, r in enumerate(rows, 1)]
    links += [{"t": "כבר בדף", "u": u if u.startswith("http") else _wiki_url(u)} for u in rows[0]["page_sources"]]
    verb = "לתקן" if card_id.endswith(_CHANGE) else "להוסיף"
    return {"title": f"{verb}: {page or _claim(rows[0])}", "why": " | ".join(f"{_claim(r)}. {_proof(r)}" for r in rows),
            "options": [YES, NO], "links": links, "imgs": list(images_of(card_id, rows)), "order": order, "status": "open"}


def write_cards(folder: Path, first_order: float) -> str:
    rows = [json.loads(line) for line in (folder / "checked.jsonl").read_text(encoding="utf-8").split("\n") if line]
    groups = group(rows)
    out = folder / "cards"
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} is not empty: rename it first, its cards may already be on the page")
    cards = {card_id: make_card(card_id, found, first_order + n / 1000)
             for n, (card_id, found) in enumerate(groups.items(), 1)}
    safe = [card_id for card_id, found in groups.items() if all(map(_safe, found))]
    accept_all = f"{ACCEPT_ALL}-{_digest(safe)}"
    if len(safe) > 1:
        site = rows[0]["finding"]["site"]
        cards[accept_all] = {"title": f"לאשר יחד את {len(safe)} ההוספות מ-{site} שהמקור שלהן נבדק?",
                             "why": "כל אחת מופיעה בכרטיס משלה למטה. תשובה או הערה בכרטיס של דף גוברת על האישור הזה.",
                             "options": [YES, NO], "links": [], "imgs": [], "order": first_order, "status": "open"}
    for part in ("img", "decisions"):
        (out / part).mkdir(parents=True)
    for card_id, found in groups.items():
        for name, image in images_of(card_id, found).items():
            shutil.copyfile(folder / image, out / name)
    for card_id, card in cards.items():
        (out / "decisions" / f"{card_id}.json").write_text(json.dumps(card, ensure_ascii=False, indent=1), encoding="utf-8")
    # The rows as the owner sees them: answers are read against this copy, not against a later check.
    (out / "rows.json").write_text(json.dumps({"accept_all": accept_all, "covers": safe if len(safe) > 1 else [], "cards": groups},
                                              ensure_ascii=False), encoding="utf-8")
    left = sum(r["outcome"] != check.DECIDE for r in rows)
    return f"{len(cards)} cards for {sum(map(len, groups.values()))} rows in {out}; {left} rows got no card (see checked.jsonl)"


def approved_ids(answers: dict[str, dict], shown: dict) -> dict[str, str]:
    """Card id -> when the owner said yes. A page's own answer beats the accept-all, and a page
    with a note and no answer is not accepted for the owner: they had something to say."""
    everything = answers.get(shown["accept_all"], {})
    result = {}
    for card_id in shown["cards"]:
        own = answers.get(card_id, {})
        if own.get("choice") == YES:
            result[card_id] = own["at"]
        elif not own.get("choice") and not own.get("note") and everything.get("choice") == YES and card_id in shown["covers"]:
            result[card_id] = everything["at"]
    return result


def edit_row(row: dict, approval: str) -> dict | None:
    """The row for ``wiki_apply``; None when that tool cannot write it."""
    finding = row["finding"]
    edit = {"page": row["wiki_page"], "evidence": " ; ".join(filter(None, (finding["url"], row["press"]["says"]))), "approval": approval}
    if finding["kind"] == "article_link":
        return {**edit, "field": "כתבה", "old": "", "new": _SLOT.sub("", finding["wikitext"]).strip(), "kind": wiki_apply.ARTICLE_LINK}
    field = wiki_side.template_field(finding) if finding["kind"] == "field" else None
    if not field:
        return None
    old = row["wiki"]["wiki_now"]
    # The site is the source: wiki_apply refuses the row unless the page shows it in a כתבה slot,
    # so its article goes up in the same file, or the owner says why it cannot (source_off_page).
    return {**edit, "field": field, "old": old, "new": str(finding["site_value"]).strip(),
            "kind": wiki_apply.CHANGE_FIELD if old else wiki_apply.EMPTY_FIELD, "source_url": finding["url"]}


def write_approved(folder: Path, answers_file: Path) -> str:
    shown = json.loads((folder / "cards" / "rows.json").read_text(encoding="utf-8"))
    groups = shown["cards"]
    documents = [json.loads(line) for line in answers_file.read_text(encoding="utf-8").split("\n") if line.strip()]
    answers = {d["id"]: d["data"] for d in documents}
    yes = approved_ids(answers, shown)
    edits, by_hand = [], []
    for card_id, at in yes.items():
        for row in groups[card_id]:
            edit = edit_row(row, f"the owner, decisions page card {card_id}, {at}")
            edits.append(edit) if edit else by_hand.append(row)
    path = folder / "approved.jsonl"
    path.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in edits), encoding="utf-8")
    lines = [f"{len(yes)} of {len(groups)} cards approved: {len(edits)} edits in {path}"]
    lines += [f"  needs its own tool: {row['wiki_page'] or '-'} | {_claim(row)}" for row in by_hand]
    lines += [f"  note on {i}: {a['note']}" for i, a in answers.items() if a.get("note") and (i in groups or i == shown["accept_all"])]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--answers", type=Path, help="the page's answers collection, one document per line")
    parser.add_argument("--order", type=float, default=100, help="where the cards sit among the page's others")
    args = parser.parse_args(argv)
    print(write_approved(args.folder, args.answers) if args.answers else write_cards(args.folder, args.order))
    return 0


if __name__ == "__main__":
    sys.exit(main())
