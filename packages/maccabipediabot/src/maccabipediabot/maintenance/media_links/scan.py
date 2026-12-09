"""Which media tags no longer name their game page exactly.

Pure classification: the wiki calls live in ``wiki_api``, so this module is tested
with canned answers.
"""
from collections.abc import Iterable
from dataclasses import asdict, dataclass

from maccabipediabot.maintenance.media_links.tags import GameTag, find_game_tags, game_date
from maccabipediabot.maintenance.media_links.wiki_api import Resolution

REDIRECT = "redirect"  # the tag names a redirect (usually a page that was moved)
MISSING = "missing"  # the tag names no page at all (a typo, or a page moved without a redirect)
MALFORMED = "malformed"  # the title is right but written so Cargo cannot match it

# Where a broken tag removes the file from the game page itself. Elsewhere the game
# page finds the file by the date in its name or tag, and only the file's derived
# categories (opponent, season, competition) are lost. Measured from the live
# templates on 2026-12-09.
GALLERY_BROKEN = "gallery broken"
CATEGORIES_ONLY = "categories only"


def severity(prefix: str, template: str, tag_title: str, target: str | None) -> str:
    if prefix == "משחק":
        # Football posters are shown by file name, and the tifo block lives on the game
        # page itself; press, photos, programmes and scarves by an exact-title lookup.
        return CATEGORIES_ONLY if "כרזת" in template or "תפאורה" in template else GALLERY_BROKEN
    # Basketball tickets and basketball/volleyball posters are shown by Cargo
    # gamePage=<page>. Press and media galleries read the date in the tag, so they
    # break only when the date is wrong too. Volleyball tickets go by file name.
    if "כרזת" in template or (prefix == "כדורסל" and "כרטיס" in template):
        return GALLERY_BROKEN
    if "כרטיס" in template:
        return CATEGORIES_ONLY
    if target is None or game_date(tag_title) != game_date(target):
        return GALLERY_BROKEN
    return CATEGORIES_ONLY


def tolerated(template: str, tag: GameTag) -> bool:
    """A malformed value the template copes with: basketball press (``תיוג עיתוני
    כדורסל``) strips the prefix and the space after it with #replaceset, so
    ``כדורסל: 01-04-1955 ...`` works (143 such 1955-56 files, checked 2026-12-08).
    Volleyball press uses #replace, which leaves the space, so it does NOT cope
    (checked 2026-12-09). Any other malformation breaks both."""
    return template == "תיוג עיתוני כדורסל" and tag.raw == tag.title.replace(":", ": ", 1)


@dataclass(frozen=True)
class Finding:
    file: str
    template: str
    param: str
    raw: str  # the value as written
    title: str  # the title it is meant to name
    kind: str  # REDIRECT / MISSING / MALFORMED
    target: str | None  # the page the game now lives at, when known
    severity: str

    def to_dict(self) -> dict:
        return asdict(self)


def collect_tags(pages: Iterable[tuple[str, str]]) -> list[tuple[str, str, GameTag]]:
    """(file, template, tag) for every game tag in the given (title, wikitext) pages."""
    return [(title, tag.template, tag) for title, text in pages for tag in find_game_tags(text)]


def classify(rows: list[tuple[str, str, GameTag]], resolutions: dict[str, Resolution]) -> list[Finding]:
    """The tags that do not name an existing game page exactly.

    ``resolutions`` must hold every normalised tag title.
    """
    findings = []
    for file, template, tag in rows:
        resolution = resolutions[tag.title]
        if not resolution.exists:
            kind, target = MISSING, None
        elif resolution.redirect_to:
            kind, target = REDIRECT, None if resolution.fragment else resolution.redirect_to
        elif tag.malformed and not tolerated(template, tag):
            kind, target = MALFORMED, tag.title
        else:
            continue
        findings.append(Finding(file=file, template=template, param=tag.param, raw=tag.raw, title=tag.title,
                                kind=kind, target=target,
                                severity=severity(tag.prefix, template, tag.title, target)))
    return findings
