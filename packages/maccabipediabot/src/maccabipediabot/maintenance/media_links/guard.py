"""When a broken tag may be pointed at its redirect's target without a human look.

A redirect records that the old title IS the new page, but not every redirect is a
move of the same game: a tag can name the sibling leg of a two-legged tie (the
Hajduk programmes of 2016), a page created on the wrong date may have been merged
into the real game, and an editor can redirect a page anywhere. So retargeting is
automatic only when everything the file says about itself agrees with the target.
The guard does not prove a tag right; it guarantees the retarget changes nothing the
file claims.
"""
import re
from dataclasses import dataclass

from maccabipediabot.maintenance.media_links.scan import MALFORMED, MISSING, REDIRECT, Finding
from maccabipediabot.maintenance.media_links.tags import game_date

_TEAMS_RE = re.compile(r"^[^:]+:\d{2}-\d{2}-\d{4} (?P<home>.+?) נגד (?P<away>.+?) ?- ?.+$")
# Dates written in a file name. Press names carry a publication date and a date in
# parentheses, but which slot holds the match date varies by uploader and sport, so any
# date in the name counts. Tickets, posters and tables carry DD-MM-YYYY.
_FILE_DATE_RE = re.compile(r"(\d{2})[.-](\d{2})[.-](\d{4})")


@dataclass(frozen=True)
class Decision:
    auto: bool
    reason: str


def teams(title: str) -> frozenset[str] | None:
    match = _TEAMS_RE.match(title)
    return frozenset((match.group("home").strip(), match.group("away").strip())) if match else None


def file_dates(file_title: str) -> set[str]:
    return {"-".join(m) for m in _FILE_DATE_RE.findall(file_title)}


def decide(finding: Finding, *, moved_to: list[str], target_rows: int) -> Decision:
    """Whether ``finding`` can be retargeted to ``finding.target`` automatically.

    ``moved_to``: where the move log says the tagged title was moved (empty when it
    never was). ``target_rows``: rows the games table holds for the target.
    """
    if finding.kind == MALFORMED:
        # The title is right, only its spelling is broken: rewriting it changes nothing
        # the file claims.
        return Decision(True, "same title, clean spelling")
    # MISSING with a target: the page was moved without a redirect; the move log gave the
    # target, and it is then judged like a redirect.
    if finding.kind == MISSING and not finding.target:
        return Decision(False, "names no page and the move log leads nowhere: needs a look")
    if finding.kind not in (REDIRECT, MISSING) or not finding.target:
        return Decision(False, "a redirect to a section: needs a look")
    if finding.target.split(":", 1)[0] != finding.title.split(":", 1)[0]:
        return Decision(False, "redirect leaves the sport")
    if not moved_to:
        return Decision(False, "hand-made redirect, not a move")
    if finding.target not in moved_to:
        return Decision(False, "the move log leads elsewhere (moved again, or a chain)")
    if target_rows != 1:
        return Decision(False, f"target has {target_rows} rows in the games table")
    if teams(finding.title) is None or teams(finding.title) != teams(finding.target):
        return Decision(False, "the teams differ")
    old_date, new_date = game_date(finding.title), game_date(finding.target)
    named = file_dates(finding.file)
    # The file name is the file's own claim about its game. A name with dates that
    # leaves out the target's date may be about the sibling leg (the 2016 Hajduk
    # programmes were named 25-08 but tagged 18-08).
    if named and new_date not in named:
        return Decision(False, f"the file name says {', '.join(sorted(named))}, not {new_date}")
    if old_date != new_date and not named:
        return Decision(False, f"date moved {old_date} -> {new_date} and the file name has no date")
    return Decision(True, "moved page, same teams, date agrees")
