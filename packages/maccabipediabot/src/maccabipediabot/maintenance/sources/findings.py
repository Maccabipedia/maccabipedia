"""What a crawl hands over: its findings, and an account of every item the source has.

A crawl parses its site its own way and reports through ``Crawl``:

    crawl = Crawl(Path(".claude/tmp/mysite"), "mysite", [item.url for item in items])
    for item in items:
        if crawl.done(item.url):          # a second run carries on where the first stopped
            continue
        crawl.add(kind="article_link", url=..., confidence="high", note="...", game_page=..., wikitext=...)
        crawl.covered(item.url, leads=[]) # or crawl.skipped(item.url, "not about Maccabi")
    crawl.finish()                        # raises when items are unaccounted for

**Leads.** Whatever is read may point further: the references under an article, the sources a book
cites, a person who comments on a post, a name or a date read off a photo, a site that is linked.
``covered()`` asks for them, ``leads=[]`` when the item gave none. Each lead becomes an item of the
same crawl, so ``finish()`` raises until it is read by the same rules (and gives its own leads) or
skipped with a reason. A lead is a link, or a line of text when there is none ("book: <title>, p. 12").
An item covered before leads were asked is counted as ``leads_not_asked``; ``crawl.leads_of(item, [...])``
says them afterwards.

The items are named up front, so the account is of these items and not only of their number.
It writes ``findings.jsonl``, ``items.jsonl`` and ``progress.json`` (the heartbeat) there.

Every finding has ``site, kind, url, confidence, note`` and the fields of its kind (``KINDS``).
``wiki_value`` is what the crawl believes the wiki has; the checker reads the page and does not
trust it. A score is written with Maccabi's points first.

**What was read of a source.** One page, group or person on a social site (``SOCIAL``) is one item,
and one item can hold hundreds of posts. So it is closed with an account of its ``PARTS``:

    crawl.covered("https://www.facebook.com/some.page", reading={
        "posts": {"read": 45, "of": 45}, "comments": {"read": 0, "of": None, "why": "the script does not open them"},
        "albums": {"read": 2, "of": 9}, "photos": {"read": 51, "of": 51}, "videos": {"read": 0, "of": 0}, "links": {"read": 3, "of": 3}},
        leads=["https://www.facebook.com/a.person.who.commented"])

``of`` is None when nobody counted. A part not read to its end, with no ``why``, is open (the albums
above): ``finish()`` raises, the check fails, and ``done()`` is False, so the next run reads on and
closes the item again. A ``new_source`` finding carries the same account, with a ``why`` for every
part not read to its end, so a rich source met on the way says how far it was read; one on another
kind of site names its own parts. A finding from a social page belongs to an item that is that page,
or comes together with a ``new_source`` for it: a search is not a source.
"""
import json
import time
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit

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
    "new_source": ("title", "what", "why_useful", "reading"),
    "other": ("title", "what", "why_useful"),
}
# May be absent or empty: the source may not say it. Leave wiki_value out unless the crawl looked at
# the wiki: an empty one says "I looked, and the wiki has nothing".
_MAY_BE_EMPTY = {"note", "wiki_value", "competition", "round", "home_away", "score", "venue", "on_wiki", "drive_path"}
CONFIDENCE = ("high", "medium", "low")
SOCIAL = ("facebook.com", "instagram.com", "x.com", "twitter.com", "tiktok.com")
PARTS = ("posts", "comments", "albums", "photos", "videos", "links")
_HEARTBEAT_SECONDS = 30


class BadFinding(ValueError):
    """A finding that does not follow the format."""


def is_social(url: str) -> bool:
    try:
        host = urlsplit(url if "//" in url else "//" + url).hostname or ""
    except ValueError:  # an item may be any text, such as "[1] a title"
        return False
    return any(host == site or host.endswith("." + site) for site in SOCIAL)


def clean_reading(url: str, reading: dict | None) -> dict:
    """The account of what was read of a source, checked: every part named, every number a number."""
    reading = reading or {}
    if not isinstance(reading, dict):
        raise BadFinding("reading is not an account of parts")
    missing = [part for part in PARTS if part not in reading] if is_social(url) else []
    if missing:
        raise BadFinding(f"{url}: reading does not say what was read of its {', '.join(missing)}")
    cleaned = {}
    for part, account in reading.items():
        if not isinstance(account, dict) or not {"read", "of"} <= account.keys() <= {"read", "of", "why"}:
            raise BadFinding(f"{url}, {part}: needs read and of, and why when it was not read to its end")
        read, of, why = account["read"], account["of"], str(account.get("why") or "").strip()
        if type(read) is not int or read < 0 or not (of is None or type(of) is int and of >= read):
            raise BadFinding(f"{url}, {part}: read {read!r} of {of!r} is not a count")
        cleaned[part] = {"read": read, "of": of, "why": why}
    return cleaned


def clean_leads(item: str, leads: list[str] | None) -> list[str]:
    """What the item pointed to, checked: a list was given, and every lead says something."""
    if leads is None:
        raise BadFinding(f"{item}: say which leads it gave (references, sources, people, linked sites), leads=[] when none")
    if isinstance(leads, str) or not all(isinstance(lead, str) and lead.strip() for lead in leads):
        raise BadFinding(f"{item}: leads is a list of links or lines of text")
    return list(dict.fromkeys(lead.strip() for lead in leads if lead.strip() != item))


def unread(reading: dict) -> dict[str, dict]:
    """The parts that were not read to their end."""
    return {part: account for part, account in reading.items() if account["read"] != account["of"]}


def open_parts(reading: dict) -> list[str]:
    """The unread parts that nobody gave a reason for."""
    return [part for part, account in unread(reading).items() if not account["why"]]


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
    if kind == "new_source":
        finding["reading"] = clean_reading(finding["url"], finding["reading"])
        if not finding["reading"]:
            raise BadFinding("new_source: missing reading")
        if open_parts(finding["reading"]):
            raise BadFinding(f"new_source: say why these were not read to their end: {', '.join(open_parts(finding['reading']))}")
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
            if data.get("kind") == "new_source" and "reading" not in data:
                whole = ("everything",) if not is_social(str(data.get("url"))) else PARTS
                data["reading"] = {part: {"read": 0, "of": None, "why": "NOT CHECKED: reported before crawls said what they read"} for part in whole}
            findings.append(clean(data))
        except (json.JSONDecodeError, BadFinding) as error:
            problems.append(f"line {number}: {error}")
    return findings, problems


class Heartbeat:
    """Says how far a long run is: ``progress.json`` on every item, a printed line now and then."""

    def __init__(self, path: Path, total: int, what: str) -> None:
        self._path, self._total, self._what = path, total, what
        self._printed = time.monotonic()

    def total(self, total: int) -> None:
        self._total = total

    def beat(self, done: int, last: str = "") -> None:
        self._path.write_text(json.dumps({"what": self._what, "done": done, "total": self._total, "last": last,
                                          "at": time.strftime("%Y-%m-%d %H:%M:%S")}, ensure_ascii=False), encoding="utf-8")
        if done == self._total or time.monotonic() - self._printed >= _HEARTBEAT_SECONDS:
            self._printed = time.monotonic()
            print(f"{self._what}: {done}/{self._total}", flush=True)


def _closed(folder: Path) -> dict[str, dict]:
    """The last word on each item."""
    entries = [json.loads(line) for _, line in _json_lines(folder / "items.jsonl")]
    for entry in entries:
        # A social page closed without an account, by hand or by an older crawl: nobody knows what was read.
        if is_social(entry["item"]) and not entry["skipped"]:
            entry.setdefault("reading", {part: {"read": 0, "of": None, "why": ""} for part in PARTS})
    return {entry["item"]: entry for entry in entries}


def _items(folder: Path) -> list[str]:
    """The crawl's items: the ones named up front, and every lead any row of items.jsonl gave.
    The leads are read from the rows themselves, so a stop between two writes, or a second
    ``Crawl`` open on the same folder, cannot drop one."""
    named = json.loads((folder / "crawl.json").read_text(encoding="utf-8"))["items"]
    leads = [lead for _, line in _json_lines(folder / "items.jsonl") for lead in json.loads(line).get("leads", [])]
    return list(dict.fromkeys([*named, *leads]))


def _same(finding: dict) -> dict:
    """A finding without what a second reading may word otherwise."""
    return {k: v for k, v in finding.items() if k not in ("note", "reading", "confidence")}


def partly_read(folder: Path) -> dict[str, dict]:
    """The sources, items and ``new_source`` findings alike, that were not read to their end."""
    sources = {f["url"]: f["reading"] for f in load(folder / "findings.jsonl")[0] if f["kind"] == "new_source"}
    sources |= {item: entry["reading"] for item, entry in _closed(folder).items() if entry.get("reading")}
    return {url: reading for url, reading in sources.items() if unread(reading)}


def totals(folder: Path) -> dict:
    """What the source has and what became of it: total, covered, skipped by reason, unaccounted.
    ``from_leads`` of the items were pointed to by other items; ``leads_not_asked`` were covered
    before a crawl had to say its leads, so nobody knows what they pointed to."""
    info = json.loads((folder / "crawl.json").read_text(encoding="utf-8"))
    items = _closed(folder)
    skipped = Counter(entry["skipped"] for entry in items.values() if entry["skipped"])
    every = _items(folder)
    return {"site": info["site"], "total": len(every), "covered": len(items) - skipped.total(),
            "skipped": dict(skipped.most_common()), "unaccounted": len(set(every) - items.keys()),
            "from_leads": len(every) - len(info["items"]),
            "leads_not_asked": sum(1 for entry in items.values() if not entry["skipped"] and "leads" not in entry)}


class Crawl:
    """The hand-over of one crawl. See the module's docstring."""

    def __init__(self, folder: Path, site: str, items: list[str]) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        self._folder, self._site = folder, site
        info = folder / "crawl.json"
        earlier = json.loads(info.read_text(encoding="utf-8"))["items"] if info.exists() else []
        self._named = list(dict.fromkeys([*earlier, *items]))
        info.write_text(json.dumps({"site": site, "items": self._named}, ensure_ascii=False), encoding="utf-8")
        self._items = dict.fromkeys(_items(folder))
        self._done = {item for item, entry in _closed(folder).items() if not open_parts(entry.get("reading", {}))}
        self._heartbeat = Heartbeat(folder / "progress.json", len(self._items), site)
        self._pending: list[dict] = []

    def done(self, item: str) -> bool:
        return item in self._done

    def open_items(self) -> list[str]:
        """The items nobody closed yet, the leads that other items gave among them."""
        self._items = dict.fromkeys(_items(self._folder))
        return [item for item in self._items if item not in self._done]

    def leads_of(self, item: str, leads: list[str]) -> None:
        """Says the leads of an item that was covered before leads were asked."""
        entry = _closed(self._folder).get(item)
        if not entry or entry["skipped"] or "leads" in entry:
            raise ValueError(f"{item} is not a covered item that still owes its leads")
        self._append("items.jsonl", [{k: v for k, v in entry.items() if k != "leads"} | {"leads": clean_leads(item, leads)}])
        self._items = dict.fromkeys(_items(self._folder))
        self._heartbeat.total(len(self._items))

    def add(self, **finding) -> None:
        """A finding of the current item. Written when the item is closed, so an item that a
        crash cut in the middle is read again without leaving its findings twice."""
        self._pending.append(clean({"site": self._site, "note": "", **finding}))

    def covered(self, item: str, reading: dict | None = None, *, leads: list[str] | None = None) -> None:
        """``leads`` is a must: what the item pointed to, ``[]`` when nothing. Each one becomes an item.
        ``reading`` is a must for a page, group or person on a social site. See the module's docstring."""
        self._close(item, "", clean_reading(item, reading), clean_leads(item, leads))

    def skipped(self, item: str, why: str) -> None:
        if not why.strip():
            raise ValueError(f"say why {item} is skipped")
        if self._pending or item in _closed(self._folder):
            raise ValueError(f"{item} is skipped but has findings, or was read in part: close it as covered, with a why")
        self._close(item, why.strip(), {}, None)

    def _close(self, item: str, skipped: str, reading: dict, leads: list[str] | None) -> None:
        if item not in self._items:
            self._items = dict.fromkeys(_items(self._folder))  # a lead another run gave in the meantime
        if item not in self._items:
            raise ValueError(f"{item} is not one of the crawl's items")
        if item in self._done:
            raise ValueError(f"{item} was already reported")
        social = [f for f in self._pending if is_social(f["url"])]
        if social and not is_social(item) and not any(f["kind"] == "new_source" for f in social):
            raise BadFinding(f"{item}: has a finding from {social[0]['url']}. Make that page an item, or add a new_source for it")
        if item in _closed(self._folder):
            self._forget_earlier_copies()
        self._append("findings.jsonl", self._pending)
        self._append("items.jsonl", [{"item": item, "skipped": skipped} | ({"reading": reading} if reading else {})
                                     | ({} if leads is None else {"leads": leads})])
        self._pending = []
        if leads:
            self._items |= dict.fromkeys(leads)
            self._heartbeat.total(len(self._items))
        if not open_parts(reading):
            self._done.add(item)
        self._heartbeat.beat(len(self._done), item)

    def _forget_earlier_copies(self) -> None:
        """An item that is read on after it was closed in part reports its first findings again."""
        again = [_same(finding) for finding in self._pending]
        path = self._folder / "findings.jsonl"
        kept = [line for _, line in _json_lines(path) if _same(json.loads(line)) not in again]
        path.write_text("".join(line + "\n" for line in kept), encoding="utf-8")

    def _append(self, name: str, rows: list[dict]) -> None:
        with (self._folder / name).open("a", encoding="utf-8") as file:
            file.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)

    def finish(self) -> dict:
        result = totals(self._folder)
        if self._pending or result["unaccounted"]:
            raise ValueError(f"{result['unaccounted']} items unaccounted for, {len(self._pending)} findings of an open item")
        still_open = {url: open_parts(reading) for url, reading in partly_read(self._folder).items() if open_parts(reading)}
        if still_open:
            raise ValueError("read on, or say why not: " + "; ".join(f"{url}: {', '.join(parts)}" for url, parts in still_open.items()))
        return result
