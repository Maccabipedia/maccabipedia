"""Read-only calls to the wiki API, for the media-link scan.

Plain ``requests`` GETs through the shared session (WAF-safe headers, retries on
508 and the edge's transient errors), so the daily check needs no bot login.
"""
import logging
import os
import time
from collections.abc import Iterator
from dataclasses import dataclass

from maccabipediabot.common.maccabipedia_http import build_maccabipedia_session

logger = logging.getLogger(__name__)

API_URL = "https://www.maccabipedia.co.il/api.php"
_BATCH = 50
# Pause between requests: the scan makes ~420 content requests, and the host answers
# 508 under load.
_PAUSE_SECONDS = 1.0
GAMES_TABLES = {"משחק": "Football_Games", "כדורסל": "Basketball_Games", "כדורעף": "Volleyball_Games"}

_session = build_maccabipedia_session()
if os.environ.get("MACCABIPEDIA_UA_SCRIPT"):
    _session.headers["User-Agent"] = os.environ["MACCABIPEDIA_UA_SCRIPT"]


_RETRY_STATUSES = {408, 415, 429, 500, 502, 503, 504, 508}
_TRIES = 4


def api_get(params: dict) -> dict:
    """One read-only API call. Sent as POST: 50 Hebrew titles percent-encoded overflow the
    host's URL limit (HTTP 414). The shared session retries GETs only, so retry here."""
    payload = {**params, "format": "json", "formatversion": "2"}
    for attempt in range(_TRIES):
        response = _session.post(API_URL, data=payload, timeout=90)
        if response.status_code not in _RETRY_STATUSES or attempt == _TRIES - 1:
            break
        logger.info("HTTP %d from the wiki, retrying", response.status_code)
        time.sleep(3 * 2 ** attempt)
    response.raise_for_status()
    if "application/json" not in response.headers.get("Content-Type", ""):
        raise RuntimeError(f"Non-JSON answer from the wiki API: {response.text[:300]!r}")
    data = response.json()
    if "error" in data:
        raise RuntimeError(f"Wiki API error: {data['error']}")
    time.sleep(_PAUSE_SECONDS)
    return data


def iter_file_pages() -> Iterator[tuple[str, str]]:
    """(title, wikitext) of every page in the File namespace."""
    cont: dict = {}
    while True:
        data = api_get({"action": "query", "generator": "allpages", "gapnamespace": "6", "gaplimit": str(_BATCH),
                        "prop": "revisions", "rvprop": "content", "rvslots": "main", **cont})
        for page in data.get("query", {}).get("pages", []):
            if "revisions" in page:
                yield page["title"], page["revisions"][0]["slots"]["main"]["content"]
        if "continue" not in data:
            return
        cont = data["continue"]


def page_texts(titles: list[str]) -> dict[str, str]:
    """Current wikitext of each title that exists."""
    texts = {}
    for start in range(0, len(titles), _BATCH):
        data = api_get({"action": "query", "titles": "|".join(titles[start:start + _BATCH]), "prop": "revisions",
                        "rvprop": "content", "rvslots": "main"})
        for page in data["query"]["pages"]:
            if "revisions" in page:
                texts[page["title"]] = page["revisions"][0]["slots"]["main"]["content"]
    return texts


@dataclass(frozen=True)
class Resolution:
    exists: bool
    redirect_to: str | None  # the final target after following every redirect
    fragment: bool  # the redirect points at a section, not a page


def resolve_titles(titles: list[str]) -> dict[str, Resolution]:
    """Whether each title exists, and where it redirects to (following chains)."""
    result = {}
    for start in range(0, len(titles), _BATCH):
        chunk = titles[start:start + _BATCH]
        query = api_get({"action": "query", "titles": "|".join(chunk), "redirects": "1"})["query"]
        normalized = {n["from"]: n["to"] for n in query.get("normalized", [])}
        redirects = {r["from"]: r for r in query.get("redirects", [])}
        missing = {p["title"] for p in query["pages"] if p.get("missing") or p.get("invalid")}
        for title in chunk:
            current = normalized.get(title, title)
            final, fragment, seen = current, False, set()
            while final in redirects and final not in seen:
                seen.add(final)
                fragment = fragment or bool(redirects[final].get("tofragment"))
                final = redirects[final]["to"]
            result[title] = Resolution(exists=final not in missing,
                                       redirect_to=final if final != current else None,
                                       fragment=fragment)
    return result


def moved_from(old_title: str) -> list[str]:
    """Titles ``old_title`` was moved to, per the move log (empty: never moved)."""
    data = api_get({"action": "query", "list": "logevents", "letype": "move", "letitle": old_title,
                    "lelimit": "50", "leprop": "details"})
    return [e["params"]["target_title"] for e in data["query"]["logevents"] if "params" in e]


def games_rows(title: str) -> int:
    """How many rows the sport's games table holds for this page title."""
    prefix = title.split(":", 1)[0]
    table = GAMES_TABLES.get(prefix)
    if table is None:
        return 0  # not a game page (a season, opponent or competition page)
    escaped = title.replace("\\", "\\\\").replace('"', '\\"')
    data = api_get({"action": "cargoquery", "tables": table, "fields": "_pageName=page",
                    "where": f'_pageName="{escaped}"', "limit": "5"})
    return len(data.get("cargoquery", []))
