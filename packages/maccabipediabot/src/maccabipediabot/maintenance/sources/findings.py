"""What a crawl hands over: its findings, and an account of every item the source has.

A crawl parses its site its own way and reports through ``Crawl``:

    crawl = Crawl(Path(".claude/tmp/mysite"), "mysite", [item.url for item in items])
    for item in items:
        if crawl.done(item.url):          # a second run carries on where the first stopped
            continue
        crawl.add(kind="article_link", url=..., confidence="high", note="...", game_page=..., wikitext=...)
        crawl.covered(item.url)           # or crawl.skipped(item.url, "not about Maccabi")
    crawl.finish()                        # raises when items are unaccounted for

The items are named up front, so the account is of these items and not only of their number.
It writes ``findings.jsonl``, ``items.jsonl`` and ``progress.json`` (the heartbeat) there.

Every finding has ``site, kind, url, confidence, note`` and the fields of its kind (``KINDS``).
``wiki_value`` is what the crawl believes the wiki has; the checker reads the page and does not
trust it. A score is written with Maccabi's points first.
"""
import json
import time
from collections import Counter
from pathlib import Path

from maccabipediabot.maintenance.sources.names import unescape_entities

COMMON = ("site", "kind", "url", "confidence", "note")
_GAME = ("sport", "date", "competition", "round", "opponent", "home_away", "score", "venue")
KINDS = {
    "field": ("game_page", "field", "wiki_value", "site_value"),
    "article_link": ("game_page", "wikitext"),
    "missing_game": _GAME,
    "shirt_number": ("sport", "season", "player", "number", "wiki_value"),
    "song": ("title", "lyrics_or_url", "on_wiki"),
    "tifo": ("game_page_or_date", "description", "drive_path"),
    "new_source": ("title", "what", "why_useful"),
    "other": ("title", "what", "why_useful"),
}
# May be absent or empty: the source may not say it. Leave wiki_value out unless the crawl looked at
# the wiki: an empty one says "I looked, and the wiki has nothing".
_MAY_BE_EMPTY = {"note", "wiki_value", "competition", "round", "home_away", "score", "venue", "on_wiki", "drive_path"}
CONFIDENCE = ("high", "medium", "low")
_HEARTBEAT_SECONDS = 30


class BadFinding(ValueError):
    """A finding that does not follow the format."""


def clean(finding: dict) -> dict:
    """The finding with HTML entities unescaped, checked against its kind."""
    finding = {k: unescape_entities(v).strip() if isinstance(v, str) else v for k, v in finding.items()}
    kind = finding.get("kind")
    if kind not in KINDS:
        raise BadFinding(f"kind {kind!r} is not one of {', '.join(KINDS)}")
    missing = [k for k in (*COMMON, *KINDS[kind]) if k not in _MAY_BE_EMPTY and finding.get(k) in (None, "")]
    if missing:
        raise BadFinding(f"{kind}: missing {', '.join(missing)}")
    if finding["confidence"] not in CONFIDENCE:
        raise BadFinding(f"confidence {finding['confidence']!r} is not one of {', '.join(CONFIDENCE)}")
    if not str(finding["url"]).startswith(("http://", "https://")):
        raise BadFinding(f"url {finding['url']!r} is not a link")
    if kind == "article_link" and f"[{finding['url']} " not in finding["wikitext"]:
        raise BadFinding("article_link: wikitext must link to url, the address that gets checked")
    return finding


def _json_lines(path: Path) -> list[tuple[int, str]]:
    # Not splitlines(): it also cuts at U+2028 and friends, which JSON allows inside a string.
    lines = path.read_text(encoding="utf-8-sig").split("\n") if path.exists() else []
    return [(number, line) for number, line in enumerate(lines, 1) if line.strip()]


def load(path: Path) -> tuple[list[dict], list[str]]:
    """(the findings, what is wrong with the lines that are not)."""
    findings, problems = [], []
    for number, line in _json_lines(path):
        try:
            data = json.loads(line)
            if not isinstance(data, dict):
                raise BadFinding("not a JSON object")
            findings.append(clean(data))
        except (json.JSONDecodeError, BadFinding) as error:
            problems.append(f"line {number}: {error}")
    return findings, problems


class Heartbeat:
    """Says how far a long run is: ``progress.json`` on every item, a printed line now and then."""

    def __init__(self, path: Path, total: int, what: str) -> None:
        self._path, self._total, self._what = path, total, what
        self._printed = time.monotonic()

    def beat(self, done: int, last: str = "") -> None:
        self._path.write_text(json.dumps({"what": self._what, "done": done, "total": self._total, "last": last,
                                          "at": time.strftime("%Y-%m-%d %H:%M:%S")}, ensure_ascii=False), encoding="utf-8")
        if done == self._total or time.monotonic() - self._printed >= _HEARTBEAT_SECONDS:
            self._printed = time.monotonic()
            print(f"{self._what}: {done}/{self._total}", flush=True)


def totals(folder: Path) -> dict:
    """What the source has and what became of it: total, covered, skipped by reason, unaccounted."""
    info = json.loads((folder / "crawl.json").read_text(encoding="utf-8"))
    items = {}
    for _, line in _json_lines(folder / "items.jsonl"):
        entry = json.loads(line)
        items[entry["item"]] = entry["skipped"]
    skipped = Counter(why for why in items.values() if why)
    return {"site": info["site"], "total": len(info["items"]), "covered": len(items) - skipped.total(),
            "skipped": dict(skipped.most_common()), "unaccounted": len(set(info["items"]) - items.keys())}


class Crawl:
    """The hand-over of one crawl. See the module's docstring."""

    def __init__(self, folder: Path, site: str, items: list[str]) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        self._folder, self._site = folder, site
        info = folder / "crawl.json"
        earlier = json.loads(info.read_text(encoding="utf-8"))["items"] if info.exists() else []
        self._items = dict.fromkeys([*earlier, *items])
        info.write_text(json.dumps({"site": site, "items": list(self._items)}, ensure_ascii=False), encoding="utf-8")
        self._done = {json.loads(line)["item"] for _, line in _json_lines(folder / "items.jsonl")}
        self._heartbeat = Heartbeat(folder / "progress.json", len(self._items), site)
        self._pending: list[dict] = []

    def done(self, item: str) -> bool:
        return item in self._done

    def add(self, **finding) -> None:
        """A finding of the current item. Written when the item is closed, so an item that a
        crash cut in the middle is read again without leaving its findings twice."""
        self._pending.append(clean({"site": self._site, "note": "", **finding}))

    def covered(self, item: str) -> None:
        self._close(item, "")

    def skipped(self, item: str, why: str) -> None:
        if not why.strip():
            raise ValueError(f"say why {item} is skipped")
        if self._pending:
            raise ValueError(f"{item} is skipped but has findings")
        self._close(item, why.strip())

    def _close(self, item: str, skipped: str) -> None:
        if item not in self._items:
            raise ValueError(f"{item} is not one of the crawl's items")
        if item in self._done:
            raise ValueError(f"{item} was already reported")
        self._append("findings.jsonl", self._pending)
        self._append("items.jsonl", [{"item": item, "skipped": skipped}])
        self._pending = []
        self._done.add(item)
        self._heartbeat.beat(len(self._done), item)

    def _append(self, name: str, rows: list[dict]) -> None:
        with (self._folder / name).open("a", encoding="utf-8") as file:
            file.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)

    def finish(self) -> dict:
        result = totals(self._folder)
        if self._pending or result["unaccounted"]:
            raise ValueError(f"{result['unaccounted']} items unaccounted for, {len(self._pending)} findings of an open item")
        return result
