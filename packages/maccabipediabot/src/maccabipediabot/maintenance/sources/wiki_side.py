"""What the wiki has now for a finding: already there, missing, or something else.

Everything is read from the page's own wikitext, in one call per 50 pages. Cargo is not used on
purpose: it returns ``"`` as ``&quot;``, and a lookup by a page name with a quote in it finds
nothing, which reads as "the wiki lacks it" (74 false rows in one crawl).
"""
import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from urllib.parse import urlsplit

import mwparserfromhell as mw

from maccabipediabot.maintenance.media_links.wiki_api import api_get, page_texts
from maccabipediabot.maintenance.sources.names import (day_in, digits, maybe_same_person, same_number, same_person, squash,
                                                      unescape_entities)
from maccabipediabot.maintenance.videos.sport_templates import SPORT_TEMPLATES, sport_for_page

ALREADY = "already there"
MISSING = "missing"
PARTLY = "partly there"  # the event is there, its minute is not
DIFFERS = "differs"
NO_PAGE = "no such page"
CANNOT_TELL = "NOT CHECKED"

SOURCES_PAGE = "מקורות שימושיים"
MAX_ARTICLES = 10

# How crawls name a field, and the template's own name for it.
_FIELD_NAMES = {
    "crowd": "כמות קהל", "קהל": "כמות קהל", "refs": "שופט ראשי", "referee": "שופט ראשי", "שופט": "שופט ראשי",
    "hour": "שעת המשחק", "שעה": "שעת המשחק", "date": "תאריך המשחק", "תאריך": "תאריך המשחק",
    "coach_maccabi": "מאמן מכבי", "coach_opponent": "מאמן יריבה", "score": "תוצאת משחק",
    "שופט ראשי / עוזרי שופט": "שופט ראשי",
}
_VENUES = {"venue", "stadium", "מגרש", "אצטדיון", "אולם"}
_CARD, _GOAL, _SUB, _LINEUP = "card", "goal", "substitution", "lineup"
_EVENT_FIELDS = {
    "card": _CARD, "red_card": _CARD, "red card": _CARD, "כרטיס": _CARD, "אירועי שחקנים (כרטיס)": _CARD,
    "goal": _GOAL, "scorer": _GOAL, "goal minute": _GOAL, "שער": _GOAL, "אירועי שחקנים (גול)": _GOAL,
    "אירועי שחקנים (דקת גול)": _GOAL,
    "substitution": _SUB, "sub minute": _SUB, "חילוף": _SUB, "אירועי שחקנים (חילוף)": _SUB,
    "אירועי שחקנים (דקת חילוף)": _SUB,
    "lineup": _LINEUP, "הרכב": _LINEUP, "אירועי שחקנים (הרכב)": _LINEUP,
}
_EVENT_TYPES = {_CARD: ("כרטיס",), _GOAL: ("גול",), _SUB: ("מחליף", "מוחלף"), _LINEUP: ("הרכב",)}
_COLOURS = ("אדום", "צהוב")
_NOT_A_NAME = re.compile(r"\d+|דקה|שניות|פנדל|צהובים|צהוב|אדום|שני\b|כרטיסים|כרטיס|[:?]")
_NAME_BREAK = re.compile(r"[/\\\[\],←]|-+>|\s[-–]\s|\s[-–](?=\S)|(?<=\S)[-–]\s")
_ARTICLE = re.compile(r"כתבה(\d+)")
_LINK = re.compile(r"https?://[^\s\]|]+")
_GAME_TITLE = re.compile(r"^(משחק|כדורסל|כדורעף):(\d\d)-(\d\d)-(\d{4}) (.+) נגד (.+?) - ")
_NOT_A_CLIP = re.compile(r"קובץ:(Football event|מדים )")
_SAYS_NOTHING = re.compile(r"^\s*(0 |no |none\b|null\b|nothing|empty|not |missing|אין|[-—–]?\s*$)", re.I)


@dataclass(frozen=True)
class Verdict:
    status: str
    wiki_now: str = ""
    why: str = ""


@dataclass
class Page:
    """One wiki page as it is now."""
    title: str
    text: str
    clips: list[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        wanted = {t.template_name for t in SPORT_TEMPLATES.values()}
        found = [t for t in mw.parse(self.text).filter_templates() if str(t.name).strip() in wanted]
        self.is_game = bool(found)
        self._params = {str(p.name).strip(): str(p.value).strip() for p in found[0].params} if found else {}

    def get(self, name: str) -> str:
        return self._params.get(name, "")

    def has(self, name: str) -> bool:
        return name in self._params

    def events(self, kind: str) -> list[tuple[str, str, int]]:
        """(player, event type, minute); minute 0 is "not known"."""
        rows = [[part.strip() for part in line.lstrip(", ").split("::")] for line in self.get("אירועי שחקנים").split("\n")]
        return [(r[0], r[2], int(digits(r[3]) or 0)) for r in rows
                if len(r) >= 4 and r[2].split("-")[0].split(" ")[0] in _EVENT_TYPES[kind]]

    def articles(self) -> list[str]:
        return [m[0] for name, value in self._params.items() if _ARTICLE.fullmatch(name) and (m := _LINK.search(value))]

    def slots_taken(self) -> int:
        """Filled article slots, also one that holds a printed book and so no address."""
        return sum(bool(_ARTICLE.fullmatch(name) and value) for name, value in self._params.items())

    def sources(self) -> list[str]:
        """What the page already carries and a card can link to: its clips, its videos and its articles."""
        videos = [v for name, v in self._params.items() if name.startswith(("משחק מלא", "תקציר וידאו")) and v]
        return [*self.clips, *videos, *self.articles()]


def original(url: str) -> str:
    """The address without the archive's prefix, scheme, www, port and case: equal for two captures."""
    url = re.sub(r"^https?://web\.archive\.org/web/\d+[a-z_]*/", "", unescape_entities(url).strip())
    return re.sub(r"^(https?://)?(www\d?\.)?", "", url).replace(":80/", "/").rstrip("/").lower()


def load_pages(titles: list[str]) -> dict[str, Page]:
    """The pages that exist, following redirects."""
    titles = sorted(set(titles))
    moved: dict[str, str] = {}
    clips: dict[str, list[str]] = {}
    for start in range(0, len(titles), 50):
        asked = {"action": "query", "titles": "|".join(titles[start:start + 50]), "redirects": "1", "prop": "images", "imlimit": "500"}
        cont: dict = {}
        while True:
            data = api_get({**asked, **cont})
            for step in ("normalized", "redirects"):
                moved |= {m["from"]: m["to"] for m in data["query"].get(step, [])}
            for page in data["query"]["pages"]:
                if not page.get("missing"):
                    files = [i["title"] for i in page.get("images", [])]
                    clips.setdefault(page["title"], []).extend(
                        f for f in files if f.lower().endswith((".jpg", ".jpeg", ".png", ".pdf")) and not _NOT_A_CLIP.match(f))
            if "continue" not in data:
                break
            cont = data["continue"]

    def final(title: str) -> str:
        seen = set()
        while title in moved and title not in seen:
            seen.add(title)
            title = moved[title]
        return title

    texts = page_texts(sorted({final(t) for t in titles} & clips.keys()))
    return {t: Page(final(t), texts[final(t)], clips[final(t)]) for t in titles if final(t) in texts}


def load_pages_as_of(titles: list[str], when: str) -> dict[str, Page]:
    """The pages as they were at an ISO time, one call each. For testing against a known past."""
    pages = {}
    for title in sorted(set(titles)):
        found = api_get({"action": "query", "titles": title, "prop": "revisions", "rvprop": "content", "rvslots": "main",
                         "rvstart": when, "rvdir": "older", "rvlimit": "1", "redirects": "1"})["query"]["pages"][0]
        if found.get("revisions"):
            pages[title] = Page(found["title"], found["revisions"][0]["slots"]["main"]["content"])
    return pages


def names_in(value: str) -> list[str]:
    parts = _NAME_BREAK.split(_NOT_A_NAME.sub(" ", value))
    return [p.strip(" -–'.") for p in parts if len(re.findall(r"\w", p)) > 1]


def minutes_in(value: str) -> set[int]:
    if re.search(r"\d+\s*שניות", value):  # "17 seconds" is the first minute
        return {1}
    return {int(n) for n in re.findall(r"(?<!\d)(\d{1,3})(?!\d)", value) if 0 < int(n) <= 130}


def _lineup(theirs: list[str], page: Page) -> Verdict:
    ours = [name for name, _, _ in page.events(_LINEUP)]
    if not ours:
        return Verdict(MISSING, "", "the page has no line-up")
    absent = [n for n in theirs if not any(same_person(n, o) for o in ours)]
    if unsure := _unsure(absent, ours):
        return Verdict(CANNOT_TELL, unsure, "the same person?")
    if absent:
        return Verdict(DIFFERS, ", ".join(ours), f"not in the page's line-up: {', '.join(absent)}")
    return Verdict(ALREADY, ", ".join(ours))


def _event(kind: str, value: str, page: Page) -> Verdict:
    if sport_for_page(page.title) != "football":
        return Verdict(CANNOT_TELL, why=f"{kind} is compared on football pages only")
    players = names_in(value)
    if not players or not re.search("[א-ת]", " ".join(players)):
        return Verdict(CANNOT_TELL, why="no Hebrew name to compare")
    if kind == _LINEUP:
        return _lineup(players, page)
    if kind == _SUB and len(players) == 1:  # "לירן כהן-אלי ביטון", but not "סאלם אבו-סיאם"
        players = [p.strip() for p in re.split(r"(?<!אבו)-", players[0]) if p.strip()]
    ours = page.events(kind)
    hits = [e for e in ours if any(same_person(p, e[0]) for p in players)]
    absent = [p for p in players if not any(same_person(p, e[0]) for e in ours)]
    if unsure := _unsure(absent, [e[0] for e in ours]):
        return Verdict(CANNOT_TELL, unsure, "the same person?")
    if not hits:
        now = "; ".join(f"{n} {t} {m}'" for n, t, m in ours)
        return Verdict(MISSING, now, f"none of the page's {len(ours)} {kind} events is by {', '.join(players)}")
    now = "; ".join(f"{n} {t} {m}'" for n, t, m in hits)
    if absent:
        return Verdict(DIFFERS, now, f"no {kind} event by {', '.join(absent)}")
    pair = kind == _SUB and len(players) == 2  # one change: the minute belongs to both
    if len(players) > 1 and (all(c in value for c in _COLOURS) or (minutes_in(value) and not pair)):
        return Verdict(CANNOT_TELL, now, "several players with their own minutes or colours: write one finding for each")
    verdicts = [_player(kind, value, [e for e in ours if same_person(p, e[0])], now) for p in players]
    return min(verdicts, key=lambda v: (DIFFERS, PARTLY, ALREADY).index(v.status))


def _player(kind: str, value: str, events: list[tuple], now: str) -> Verdict:
    """The value against one player's own events."""
    shown = " ".join(t for _, t, _ in events) + (" אדום" if any("צהוב-שני" in t for _, t, _ in events) else "")
    for colour in _COLOURS:
        if kind == _CARD and colour in value and colour not in shown:
            return Verdict(DIFFERS, now, f"the source says {colour}")
    return _minutes(kind, minutes_in(value), [m for _, _, m in events], now)


def _unsure(absent: list[str], ours: list[str]) -> str:
    """Pairs that share a name and may be one person, for a person to settle."""
    return "; ".join(f"{p} / {o}" for p in absent for o in dict.fromkeys(ours) if maybe_same_person(p, o))


def _minutes(kind: str, theirs: set[int], ours: list[int], now: str) -> Verdict:
    if theirs <= set(ours):
        return Verdict(ALREADY, now)
    if set(ours) == {0}:
        return Verdict(PARTLY, now, f"the event is there, only its minute is missing: {sorted(theirs)}")
    left = sorted(ours)
    for minute in sorted(theirs):  # each goal is matched to a goal of its own
        near = next((o for o in left if abs(minute - o) <= 1), None)
        if kind != _GOAL or near is None:
            return Verdict(DIFFERS, now, f"minute {sorted(theirs)} against {sorted(ours)}")
        left.remove(near)
    return Verdict(ALREADY, now, "the minute is one off, which is skipped (data_rulings.md)")


def _total(page: Page, side: str) -> set[int]:
    """What the page's own details say the side scored: its periods, and its players' points."""
    found = set()
    extra = [int(digits(page.get(f"נקודות {side} הארכה{n}")) or 0) for n in range(1, 5)]
    for period, count in (("חצי", 2), ("רבע", 4)):
        parts = [digits(page.get(f"נקודות {side} {period}{n}")) for n in range(1, count + 1)]
        if all(parts):
            found.add(sum(map(int, parts)) + sum(extra))
    points = [int(n) for n in re.findall(r"\|\s*נק\s*=\s*(\d+)", page.get(f"שחקנים {side}"))]
    return found | ({sum(points)} if sum(points) else set())


def _score(value: str, page: Page) -> Verdict:
    theirs = [int(n) for n in re.findall(r"\d+", value)]
    ours = [digits(page.get(f"תוצאת משחק {side}")) for side in ("מכבי", "יריבה")]
    if len(theirs) != 2:
        return Verdict(CANNOT_TELL, why=f"{value!r} is not one score")
    if not all(ours):
        return Verdict(MISSING, "", "the page has no score")
    ours = [int(n) for n in ours]
    now = f"{ours[0]}:{ours[1]}"
    if theirs == ours:
        return Verdict(ALREADY, now)
    if theirs == ours[::-1]:
        return Verdict(CANNOT_TELL, now, "the same numbers the other way round: check who won, and write Maccabi's first")
    changed = [i for i in (0, 1) if theirs[i] != ours[i]]
    added = [_total(page, ("מכבי", "יריבה")[i]) for i in changed]
    if all(totals == {ours[i]} for i, totals in zip(changed, added)):
        return Verdict(DIFFERS, now, "the periods and player points on the page add up to the page's score, not to the source's")
    return Verdict(DIFFERS, now, "the page's own details do not settle it")


def _people(text: str) -> list[str]:
    """The names in a list. A ו joins two full names; in רן ויסמן it starts a surname."""
    names = []
    for part in re.split(r"[,،/]", text):
        both = re.fullmatch(r"\s*(\S+\s.*?\S)\s+ו-?([א-ת]\S*\s+\S.*)", part)
        names += both.groups() if both else [part]
    return [n.strip() for n in names if n.strip()]


def _referees(name: str, value: str, page: Page) -> Verdict:
    """The source's first name is the main referee; the others are the assistants."""
    now, assistants = page.get(name), _people(page.get("עוזרי שופט"))
    if not now:
        return Verdict(MISSING, "", f"{name} is empty on the page" + (f"; assistants: {', '.join(assistants)}" if assistants else ""))
    if not re.search("[א-ת]", value):
        return Verdict(CANNOT_TELL, now, "the source's names are not in Hebrew")
    theirs = _people(value)
    if name == "שופט ראשי":
        if not same_person(theirs[0], now):
            listed = any(same_person(theirs[0], a) for a in assistants)
            return Verdict(DIFFERS, now, f"{theirs[0]} is an assistant on the page" if listed else f"not on the page: {theirs[0]}")
        theirs = theirs[1:]
    absent = [n for n in theirs if not any(same_person(n, a) for a in assistants)]
    if absent:
        return Verdict(DIFFERS, now, f"not among the page's assistants: {', '.join(absent)}")
    return Verdict(ALREADY, now)


def _plain(name: str, value: str, page: Page) -> Verdict:
    if name in _VENUES:
        name = "אצטדיון" if sport_for_page(page.title) == "football" else "אולם"
    if name == "תוצאת משחק":
        return _score(value, page)
    if name in ("שופט ראשי", "עוזרי שופט"):
        return _referees(name, value, page)
    if not page.has(name) and name not in _FIELD_NAMES.values() and name not in _VENUES:
        return Verdict(CANNOT_TELL, why=f"the page has no field named {name}")
    now = page.get(name)
    if not now:
        return Verdict(MISSING, "", f"{name} is empty on the page")
    if name == "כמות קהל":
        same = same_number(value, now)
    elif name == "תאריך המשחק":
        theirs = day_in(value)
        if not theirs:
            return Verdict(CANNOT_TELL, now, f"{value!r} is not a full date")
        same = theirs == day_in(now)
    elif name == "שעת המשחק":
        same = digits(value).zfill(4) == digits(now).zfill(4)
    else:
        same = squash(value) == squash(now)
    return Verdict(ALREADY if same else DIFFERS, now, "" if same else "the page says something else")


def _article(finding: dict, page: Page) -> Verdict:
    link = _LINK.search(finding["wikitext"])
    if not link:
        return Verdict(CANNOT_TELL, why="no link in wikitext")
    wanted, there = original(link[0]), page.articles()
    now = "; ".join(there)
    if wanted in {original(u) for u in _LINK.findall(unescape_entities(page.text))}:
        return Verdict(ALREADY, now)
    if page.slots_taken() >= MAX_ARTICLES:
        return Verdict(DIFFERS, now, f"all {MAX_ARTICLES} article slots are taken")
    host = wanted.split("/")[0]
    if any(original(u).split("/")[0] == host for u in there):
        return Verdict(DIFFERS, now, f"the page already has another article from {host}")
    return Verdict(MISSING, now, f"{len(there)} articles on the page")


def compare(finding: dict, page: Page | None) -> Verdict:
    """The verdict for a ``field`` or an ``article_link``."""
    if page is None:
        return Verdict(NO_PAGE, why="check the title: a page that does not exist says nothing about what the wiki lacks")
    if not page.title.startswith(tuple(t.page_prefix for t in SPORT_TEMPLATES.values())):
        return Verdict(CANNOT_TELL, why="not a game page")
    if not page.is_game:
        return Verdict(CANNOT_TELL, why="the page has no game template that this tool knows")
    if finding["kind"] == "article_link":
        return _article(finding, page)
    name, value = finding["field"].strip(), str(finding["site_value"])
    if kind := _EVENT_FIELDS.get(name.lower()):
        return _event(kind, value, page)
    return _plain(_FIELD_NAMES.get(name.lower(), name), value, page)


def claim_is_false(finding: dict, verdict: Verdict) -> bool:
    """The crawl said the wiki has nothing here, and it has something."""
    if finding["kind"] != "field" or finding.get("wiki_value") is None:  # it did not look
        return False
    return bool(_SAYS_NOTHING.match(str(finding["wiki_value"]))) and bool(verdict.wiki_now)


_PREFIX = {"football": "משחק", "basketball": "כדורסל", "volleyball": "כדורעף"}
_NAMESPACE = {"football": "0", "basketball": "3003", "volleyball": "3001"}


def _games_on(sport: str, day: date) -> list[str]:
    start = f"{day:%d-%m-%Y} "
    prefix = f"{_PREFIX[sport]}:{start}" if sport == "football" else start
    data = api_get({"action": "query", "list": "allpages", "apprefix": prefix, "apnamespace": _NAMESPACE[sport],
                    "apfilterredir": "nonredirects", "aplimit": "50"})
    return [p["title"] for p in data["query"]["allpages"]]


def missing_game(finding: dict) -> Verdict:
    """Whether the wiki has the game after all, on its date or a day away."""
    sport = next((s for s, t in SPORT_TEMPLATES.items() if finding["sport"] in (s, t.hebrew_name)), None)
    day = day_in(str(finding["date"]))
    if not sport or not day:
        return Verdict(CANNOT_TELL, why=f"needs a full date and one of the sports {', '.join(_PREFIX)}")
    near = []
    for shift in (0, -1, 1):
        for title in _games_on(sport, day + timedelta(days=shift)):
            match = _GAME_TITLE.match(title)
            teams = [t for t in match.groups()[4:] if t != "מכבי תל אביב"] if match else []
            same = any(squash(finding["opponent"]) == squash(t) for t in teams)
            if same and not shift:
                return Verdict(ALREADY, title)
            near.append(title)
    if near:
        return Verdict(CANNOT_TELL, "; ".join(near), "the wiki has a game on that date or a day away: is it this one?")
    return Verdict(MISSING, "", "no game on that date or a day away")


def new_source(finding: dict, listed: str) -> Verdict:
    """Whether the wiki's list of useful sources (its wikitext) has this one."""
    links = {original(u) for u in _LINK.findall(unescape_entities(listed))}
    wanted = original(finding["url"])
    if wanted in links:
        return Verdict(ALREADY, wanted)
    host = urlsplit("//" + wanted).hostname
    same_host = sorted(u for u in links if urlsplit("//" + u).hostname == host)
    if same_host:
        return Verdict(CANNOT_TELL, "; ".join(same_host[:5]), "the list has other links on this site: is it one of them?")
    return Verdict(MISSING, "", "not in the list of sources")


def first_link(text: str) -> str:
    match = _LINK.search(text)
    return match[0] if match else ""


# Fields whose value can go in as the source writes it. A score is two fields and its periods, an
# event is a line in a list, a venue has the wiki's own spelling: those are not one plain edit.
_WRITE_AS_IS = {"כמות קהל", "שעת המשחק", "שופט ראשי", "מאמן מכבי", "מאמן יריבה"}


def is_score(finding: dict) -> bool:
    return finding["field"].strip().lower() in ("score", _FIELD_NAMES["score"])


def score_of(page: Page | None) -> str:
    """The game's score on the wiki, Maccabi's first; empty when the page has none."""
    sides = [digits(page.get(f"תוצאת משחק {side}")) for side in ("מכבי", "יריבה")] if page else []
    return ":".join(sides) if sides and all(sides) else ""


def template_field(finding: dict) -> str | None:
    """The one template field a ``field`` finding would fill, when it can go in as it is."""
    name = _FIELD_NAMES.get(finding["field"].strip().lower(), finding["field"].strip())
    # לוי וכץ is two people and רן ויסמן is one: only a person can tell, so neither goes in as it is.
    several = name == "שופט ראשי" and re.search(r"[,،/]|\sו", str(finding["site_value"]))
    return name if name in _WRITE_AS_IS and not several else None
