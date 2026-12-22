"""Check that saved wiki pages look right to a reader. Plain HTTP, read-only, no login.

    uv run python -m maccabipediabot.maintenance.verify_page "כדורסל:07-12-1972 ..." "משחק:..."
    uv run python -m maccabipediabot.maintenance.verify_page --hours 3

For each page it reads the HTML the wiki serves and fails the page on:

* error text: a script, Cargo or thumbnail error, or raw ``{{`` / ``}}`` from an unclosed template
* an image that does not load, at every width the page asks for
* an error category (wrong template input or a missing file, ``.claude/tracking_categories.md``)
  or a red link that the edit added. On a new page, any of them
* with ``--require-media``, a game page with no newspaper clip and no video. The upload tool asks
  for it, because its clip should show there. Otherwise that is only a note

Error text and broken images fail a page even when an older edit or a template caused them. Red
links and error categories from before the edit, and the tracking categories, are only notes.
The "next page" link past the last part of a match programme is left out.
With titles, "the edit" is the page's last revision; with ``--hours``, all of the account's edits
in that time. One line per page, then a summary line. Exit code: 0 all fine, 1 a page failed or
could not be checked, 2 the run could not start.
"""
from __future__ import annotations

import argparse
import logging
import re
import sys
import time
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from html.parser import HTMLParser
from urllib.parse import parse_qs, unquote, urljoin, urlsplit

import requests

from maccabipediabot.maintenance.media_links import wiki_api
from maccabipediabot.maintenance.media_links.wiki_api import api_get

BOT_ACCOUNT = "MaccabiBot"
_BATCH = 50
# On top of the pause inside api_get. Image checks are HEADs of static files.
_IMAGE_PAUSE_SECONDS = 0.1
_IMAGE_TRIES = 3

# The two category branches that hold wrong template input.
_ERROR_CATEGORY_ROOTS = ("קטגוריה:עמודי מעקב לשגיאות", "קטגוריה:עמודי מעקב לתבניות")
# Whole words for "error": שגיא alone is also a first name, in the categories of a coach.
# Error categories filed elsewhere, e.g. "משחקים המכילים אירוע לא תקין", "... עם שיוך לא תקין למשחק".
_ERROR_CATEGORY_WORDS = re.compile(r"שגיא(?:ה|ת|ות)(?!\w)|שגוי|לא תקי|לא חוקי|לא קיימ")
# MediaWiki's own. In a gallery a missing file is plain text, so this category is the only sign.
_MISSING_FILE_CATEGORY = "דפים עם קישורים שבורים לקבצים"
_ERROR_CLASSES = {"error", "scribunto-error", "MediaTransformError"}
# Error text that can arrive without an error class around it.
_ERROR_TEXT = re.compile(r"unclosed string literal|Lua error|שגיאת לואה|Error: |MWException")
_RAW_BRACES = re.compile(r"\{\{|\}\}")
# Template, module, project and help pages may show template syntax on purpose.
_NAMESPACES_SHOWING_SYNTAX = {4, 10, 12, 828}
_FILE_NAMESPACE = 6

_GAME_PREFIXES = ("משחק:", "כדורסל:", "כדורעף:")
_GAME_TITLE = re.compile(r"^(?:משחק|כדורסל|כדורעף):\s?\d\d-\d\d-\d{4} ")
# The parts of one scan link to the part before and after, also when there is none.
_PART_NUMBER = re.compile(r"(?<=חלק)\s?-?\d+(?=\.\w+$)")
_MEDIA_CATEGORY = re.compile(r"(?<!\S)עם (?:עיתו|תקציר|המשחק המלא|וידאו)")

THUMB_HINT = ("a missing thumbnail is written by asking the API for that width: "
              "action=query&prop=imageinfo&iiprop=url&iiurlwidth=<width>&titles=File:<name>")


class _PageHtml(HTMLParser):
    """What a reader could notice in rendered wikitext: red links, images, error boxes, text."""

    _HIDDEN_TEXT = {"script", "style", "pre", "code"}
    _VOID = {"img", "br", "hr", "input", "meta", "link", "source", "wbr", "col", "area", "embed", "track", "base"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.red_links: list[str] = []
        self.images: list[str] = []
        self.has_error_box = False
        self.errors: list[str] = []
        self.text: list[str] = []
        self._hidden_depth = 0
        self._error_depth = 0  # open tags inside the current error box

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {k: v or "" for k, v in attrs}
        classes = values.get("class", "").split()
        if tag == "img":
            self._add_image(values)
        if tag == "a" and "new" in classes:
            self.red_links.append(_red_link_target(values.get("href", "")))
        if tag in self._VOID:
            return
        if tag in self._HIDDEN_TEXT:
            self._hidden_depth += 1
        if self._error_depth:
            self._error_depth += 1
        elif _ERROR_CLASSES.intersection(classes):
            self._error_depth = 1
            self.errors.append("")

    def handle_endtag(self, tag: str) -> None:
        if tag in self._VOID:
            return
        if tag in self._HIDDEN_TEXT and self._hidden_depth:
            self._hidden_depth -= 1
        if self._error_depth:
            self._error_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._error_depth:
            self.errors[-1] += data
        if not self._hidden_depth:
            self.text.append(data)

    def _add_image(self, values: dict[str, str]) -> None:
        if values.get("src"):
            self.images.append(values["src"])
        for candidate in re.split(r",\s+", values.get("srcset", "")):
            if candidate.strip():
                self.images.append(candidate.split()[0])


def _red_link_target(href: str) -> str:
    query = parse_qs(urlsplit(href).query)
    # A missing file links to the upload form, which names it in wpDestFile.
    name = query.get("wpDestFile") or query.get("title") or [unquote(href)]
    return name[0].replace("_", " ")


def read_html(html: str) -> _PageHtml:
    page = _PageHtml()
    page.feed(html)
    page.close()
    return page


def error_texts(page: _PageHtml, *, syntax_allowed: bool) -> list[str]:
    """Every error a reader would see, shortened to what identifies it."""
    found = [" ".join(text.split())[:100] or "an empty error box" for text in page.errors]
    text = " ".join(" ".join(page.text).split())
    if not found:
        found += [_around(text, m) for m in _ERROR_TEXT.finditer(text)]
    if not syntax_allowed:
        braces = _RAW_BRACES.search(text)
        if braces:
            found.append(f"raw template text: {_around(text, braces)}")
    return list(dict.fromkeys(found))


def _around(text: str, match: re.Match) -> str:
    return text[max(0, match.start() - 20):match.end() + 50].strip()


@dataclass(frozen=True)
class PageInfo:
    """One page to check, and the revision its edit started from: 0 for a page that is new,
    None when the caller did not edit the page (nothing on it is 'new' then)."""
    title: str
    namespace: int
    exists: bool
    is_redirect: bool
    base_revision: int | None


@dataclass
class Result:
    title: str
    failures: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def line(self) -> str:
        parts = [*self.failures, *(f"({note})" for note in self.notes)]
        return f"{'FAIL' if self.failures else 'ok  '} {self.title}" + (f" | {'; '.join(parts)}" if parts else "")


class ImageChecker:
    """HEADs each image URL once per run, on the wiki's own host only."""

    def __init__(self, base_url: str, session: requests.Session | None = None) -> None:
        self._base_url = base_url
        self._session = session or wiki_api.session
        self._seen: dict[str, str | None] = {}

    def problem(self, src: str) -> str | None:
        """Why this image does not load, or None. An image on another host is not ours to check."""
        url = urljoin(self._base_url, src)
        if urlsplit(url).hostname != urlsplit(self._base_url).hostname:
            return None
        if url not in self._seen:
            self._seen[url] = self._head(url)
        return self._seen[url]

    def _head(self, url: str) -> str | None:
        reason = ""
        for attempt in range(_IMAGE_TRIES):
            if attempt:
                time.sleep(3 * attempt)
            time.sleep(_IMAGE_PAUSE_SECONDS)
            try:
                response = self._session.head(url, timeout=30, allow_redirects=True, headers={"Accept": "image/*"})
            except requests.RequestException as error:
                reason = type(error).__name__
                continue
            content_type = response.headers.get("Content-Type", "")
            if response.status_code == 200:
                return None if content_type.startswith("image/") else f"answers {content_type or 'no type'}"
            reason = f"HTTP {response.status_code}"
            if response.status_code not in wiki_api.RETRY_STATUSES:
                break
        return reason


def _image_name(src: str) -> str:
    return unquote(urlsplit(src).path.rsplit("/", 1)[-1]).replace("_", " ")


@lru_cache(maxsize=1)
def error_category_names() -> set[str]:
    """Categories (no namespace) that templates add on wrong input, read live from the wiki.
    Some only group others, so every level is read."""
    names = {_MISSING_FILE_CATEGORY}
    todo = list(_ERROR_CATEGORY_ROOTS)
    while todo:
        found = api_get({"action": "query", "generator": "categorymembers", "gcmtitle": todo.pop(),
                         "gcmtype": "subcat", "gcmlimit": "max", "prop": "categoryinfo"})
        for page in found.get("query", {}).get("pages", []):
            name = page["title"].split(":", 1)[1]
            if name not in names and page.get("categoryinfo", {}).get("subcats"):
                todo.append(page["title"])
            names.add(name)
    return names


def _parse(**which: str | int) -> dict:
    return api_get({"action": "parse", "prop": "text|categories", **which})["parse"]


def _category_names(parsed: dict) -> dict[str, bool]:
    """{name: hidden}"""
    return {c["category"].replace("_", " "): bool(c.get("hidden")) for c in parsed["categories"]}


def _add_what_the_edit_added(result: Result, base_revision: int | None, red_links: list[str],
                             error_categories: list[str]) -> None:
    """Red links and error categories fail the page only when the edit added them."""
    if not red_links and not error_categories:
        return
    if base_revision is None:
        old_links, old_categories = set(red_links), set(error_categories)
    elif base_revision == 0:
        old_links, old_categories = set(), set()
    else:
        before = _parse(oldid=base_revision)
        old_links, old_categories = set(read_html(before["text"]).red_links), set(_category_names(before))
    for found, old, new_label, old_label in (
            (red_links, old_links, "new red link", "red links from before"),
            (error_categories, old_categories, "error category", "error categories from before")):
        added = [f for f in found if f not in old]
        kept = [f for f in found if f in old]
        if added:
            result.failures.append(f"{new_label}: {', '.join(added)}")
        if kept:
            result.notes.append(f"{old_label}: {', '.join(kept)}")


def check_page(info: PageInfo, images: ImageChecker, error_categories: set[str], *,
               require_media: bool = False, verbose: bool = False) -> Result:
    result = Result(info.title)
    if not info.exists:
        result.failures.append("the page does not exist")
        return result
    if info.is_redirect:
        result.notes.append("a redirect, nothing to render")
        return result

    parsed = _parse(page=info.title)
    html = read_html(parsed["text"])
    result.failures += [f"error text: {e}" for e in
                        error_texts(html, syntax_allowed=info.namespace in _NAMESPACES_SHOWING_SYNTAX)]

    categories = _category_names(parsed)
    wrong = [n for n in categories if n in error_categories or _ERROR_CATEGORY_WORDS.search(n)]
    _add_what_the_edit_added(result, info.base_revision, _red_links(info.title, html), wrong)
    # Hidden categories are the tracking ones; the extensions add a few of their own.
    tracking = [n for n, hidden in categories.items() if hidden and n not in wrong
                and not n.startswith(("Pages ", "דפים המשתמשים"))]
    if tracking:
        result.notes.append(f"tracking: {', '.join(tracking)}" if verbose
                            else f"{len(tracking)} tracking categories")

    sources = list(dict.fromkeys(html.images))
    if info.namespace == _FILE_NAMESPACE:
        sources.append(_original_url(info.title))
    broken = [(src, problem) for src in sources if (problem := images.problem(src))]
    result.failures += [f"image {problem}: {_image_name(src)}" for src, problem in broken]

    if _GAME_TITLE.match(info.title):
        if not any(_MEDIA_CATEGORY.search(n) for n in categories):
            message = "no newspaper clip and no video"
            (result.failures if require_media else result.notes).append(message)
    return result


def _red_links(title: str, html: _PageHtml) -> list[str]:
    """Without links from one part of a scan to a part that does not exist."""
    links = list(dict.fromkeys(html.red_links))
    if not _PART_NUMBER.search(title):
        return links
    return [link for link in links if _PART_NUMBER.sub("", link) != _PART_NUMBER.sub("", title)]


def _original_url(file_title: str) -> str:
    """The file itself: a File page's rendered text does not include it. Asks for no width,
    because asking for one writes the thumbnail and would hide a missing one."""
    page = api_get({"action": "query", "titles": file_title, "prop": "imageinfo", "iiprop": "url"})["query"]["pages"][0]
    if "imageinfo" not in page:
        return "/no-file-behind-this-page"
    return page["imageinfo"][0]["url"]


def _plain(title: str) -> str:
    return title.replace("_", " ").strip()


def load_infos(titles: Iterable[str], base_revisions: dict[str, int | None] | None = None) -> list[PageInfo]:
    """The live state of each title. Without a given base, an edit is the page's last revision."""
    titles = list(dict.fromkeys(_plain(t) for t in titles))
    bad = [t for t in titles if not t or re.search(r"[|\[\]{}<>\n]", t)]
    if bad:
        raise RuntimeError(f"not a page title: {bad[0]!r}")
    bases = {_plain(t): revision for t, revision in (base_revisions or {}).items()}
    infos = []
    for start in range(0, len(titles), _BATCH):
        chunk = titles[start:start + _BATCH]
        query = api_get({"action": "query", "titles": "|".join(chunk), "prop": "info|revisions",
                         "rvprop": "ids"})["query"]
        asked_as = {n["to"]: n["from"] for n in query.get("normalized", [])}
        by_title = {p["title"]: p for p in query["pages"]}
        shown_as = {n["from"]: n["to"] for n in query.get("normalized", [])}
        for page in (by_title[t] for t in dict.fromkeys(shown_as.get(t, t) for t in chunk)):  # the caller's order
            title = page["title"]
            exists = not (page.get("missing") or page.get("invalid"))
            parent = page["revisions"][0]["parentid"] if exists else None
            base = next((bases[t] for t in (title, asked_as.get(title)) if t in bases), parent)
            infos.append(PageInfo(title=title, namespace=page.get("ns", 0), exists=exists,
                                  is_redirect=bool(page.get("redirect")), base_revision=base))
    return infos


def edited_since(hours: float, user: str = BOT_ACCOUNT) -> dict[str, int]:
    """Every page the account edited in the last ``hours``: {title: revision before its first edit}."""
    since = datetime.now(timezone.utc) - timedelta(hours=hours)
    bases: dict[str, int] = {}
    cont: dict = {}
    while True:
        data = api_get({"action": "query", "list": "usercontribs", "ucuser": user, "uclimit": "max",
                        "ucprop": "title|ids", "ucend": since.strftime("%Y-%m-%dT%H:%M:%SZ"), **cont})
        for edit in data["query"]["usercontribs"]:  # newest first, so the oldest edit wins
            bases[edit["title"]] = edit["parentid"]
        if "continue" not in data:
            return bases
        cont = data["continue"]


def verify(infos: list[PageInfo], *, require_media: bool = False, verbose: bool = False) -> bool:
    """Check and print each page as it is done, then the summary. True when nothing failed."""
    error_categories = error_category_names()
    images = ImageChecker(wiki_api.API_URL)
    failed = []
    for info in infos:
        try:
            result = check_page(info, images, error_categories, require_media=require_media, verbose=verbose)
        except (requests.RequestException, RuntimeError) as error:  # one page must not hide the others
            result = Result(info.title, failures=[f"NOT CHECKED, the wiki did not render it: {error}"])
        print(result.line(), flush=True)
        if result.failures:
            failed.append(result)
    print(f"verify_page: {len(infos)} page(s), {len(infos) - len(failed)} ok, {len(failed)} failed")
    if any("image HTTP 404" in f for r in failed for f in r.failures):
        print(f"hint: {THUMB_HINT}")
    return not failed


def verify_untouched(titles: list[str], *, require_media: bool = False) -> bool:
    """For a caller that changed what a page shows (an upload) without editing the page:
    its red links are not the caller's, so they are only noted."""
    return verify(load_infos(titles, {t: None for t in titles}), require_media=require_media)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("titles", nargs="*", help="page titles, with their namespace")
    parser.add_argument("--hours", type=float, help="every page the bot account edited in the last N hours")
    parser.add_argument("--user", default=BOT_ACCOUNT, help=f"with --hours: the account (default {BOT_ACCOUNT})")
    parser.add_argument("--verbose", action="store_true", help="name the tracking categories, not only their number")
    parser.add_argument("--require-media", action="store_true",
                        help="fail any game page with no clip and no video, not only a new one")
    parser.add_argument("--api-url", help="another wiki, e.g. http://localhost:8080/api.php")
    args = parser.parse_args(argv)
    if bool(args.titles) == (args.hours is not None):
        parser.error("give page titles or --hours, one of the two")
    if args.api_url:
        wiki_api.API_URL = args.api_url
    logging.basicConfig(level=logging.WARNING)
    try:
        bases = edited_since(args.hours, args.user) if args.hours is not None else None
        if bases is not None:
            print(f"{args.user} edited {len(bases)} page(s) in the last {args.hours:g} hours")
        infos = load_infos(bases if bases is not None else args.titles, bases)
        return 0 if verify(infos, require_media=args.require_media, verbose=args.verbose) else 1
    except (requests.RequestException, RuntimeError) as error:
        print(f"verify_page could not finish: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
