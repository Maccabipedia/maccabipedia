"""Upload one newspaper clip to MaccabiPedia, with every convention enforced.

You choose what to keep on the page (by eye, in a crop spec); this tool builds the file
name and page text from strict params, checks the crop's edges, the per-game cap and the
dates, and only then uploads. Dry run by default; ``--apply`` uploads, then checks the page
and the file with ``verify_page`` (exit 1 when they are not right). Rules and their
reasons: `.claude/skills/upload-newspaper/rules.md`.

    uv run python -m maccabipediabot.maintenance.papers.upload_newspaper \\
        --sport כדורסל --paper "ידיעות אחרונות" --publish-date 30-10-1998 \\
        --classification "סיקור משחק" --opponent "הכוכב האדום בלגרד" --game-date 29-10-1998 \\
        --orig scan.jpg --spec crop.json [--description "תגובות קטש"] [--apply]

A crop spec is described in ``newspaper_crop``. ``--image`` uploads a crop made elsewhere
(no edge check is possible then, so it needs ``--no-edge-check-because``).
``--replace`` uploads a new version of an existing newspaper file of the same game, or of
the same no-game file.
``--no-game-because`` uploads a piece that belongs to no game page (a youth team's title,
a club piece): ``--classification אחר --about "<page>" --description "<what it is>"``.
A league table (``--classification "טבלת ליגה"``) is named by the competition, stage and season
on the game page, which finds the file by that name.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import shlex
import sys
import time
from datetime import date, datetime
from io import BytesIO
from pathlib import Path

import mwparserfromhell
import requests
from PIL import Image

from maccabipediabot.common.maccabipedia_http import build_maccabipedia_session
from maccabipediabot.maintenance.papers.newspaper_crop import (
    CropSpecError, before_after, check_edges, compose, kept_fraction, load_scan, load_spec,
)
from maccabipediabot.maintenance.papers.newspaper_names import (
    FOOTBALL_TABLE_FIELD, GAME_CAPS, NO_GAME_PARAM, TEMPLATES, NewspaperClip, NewspaperClipError,
    NoGameClip, TABLE_NAME_STARTS, TableRound, check_cap, game_cap, is_foreign,
    game_page_title, counted_for_cap, wiki_case,
)
from maccabipediabot.maintenance.tickets.ticket_names import Sport

API_URL = "https://www.maccabipedia.co.il/api.php"
MAX_MEGAPIXELS = 4.0  # a finished --image above this is treated as a whole page
MAX_KEPT_SHARE = 0.5  # a crop keeping more than half the scan is a whole page
_SPORTS = {s.value: s for s in Sport}
_session = build_maccabipedia_session()


def taken_hint(clip: NewspaperClip | NoGameClip) -> str:
    """What to do when the clip's name is taken: a table is one per game, so only --replace."""
    hint = "--replace it for a better version"
    if isinstance(clip, NoGameClip) or not clip.is_table:
        return f"{hint}, or give another piece its own --description"
    return hint


class WikiCheckError(RuntimeError):
    """The wiki answered with something other than the JSON we asked for."""


def _date(text: str) -> date:
    try:
        return datetime.strptime(text, "%d-%m-%Y").date()
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a DD-MM-YYYY date") from None


def _owner_yes(text: str) -> str:
    """Who agreed, when and why. A bare reason is refused: it is the session's own, not a yes."""
    match = re.fullmatch(r"[^,:]*[^\W\d][^,:]*, (\d{2}-\d{2}-\d{4}): *\S.*", text.strip())
    if not match:
        raise argparse.ArgumentTypeError(f"{text!r} must be '<who>, DD-MM-YYYY: <why>'")
    _date(match[1])
    return text.strip()


def _edge_note(text: str) -> tuple[str, str]:
    label, sep, reason = text.partition("=")
    if not sep or not label.strip() or not reason.strip():
        raise argparse.ArgumentTypeError(f"{text!r}: use 'LABEL=why it is not a cut', e.g. 'P0 left=frame line'")
    return label.strip(), reason.strip()


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--sport", required=True, choices=list(_SPORTS))
    p.add_argument("--paper", required=True)
    p.add_argument("--publish-date", required=True, type=_date, help="DD-MM-YYYY")
    p.add_argument("--classification", required=True, help="סיווג, e.g. 'סיקור משחק'")
    p.add_argument("--opponent", help="as in the game page title, without quote marks")
    p.add_argument("--game-date", type=_date, help="DD-MM-YYYY")
    p.add_argument("--no-game-because",
                   help="the piece belongs to no game page (a youth team, a club piece): say why. "
                        "Needs --about and --description, and --classification אחר")
    p.add_argument("--about", help="with --no-game-because: the wiki page the piece is about")
    p.add_argument("--description", default="",
                   help="a second piece from the same paper and day; with --no-game-because, the clip's name")
    p.add_argument("--game-page", help="needed only when the date has more than one game")
    p.add_argument("--tier", choices=list(GAME_CAPS),
                   help="how big the game is, which sets the newspaper cap (the maintainer decides): "
                        + ", ".join(f"{t} {c}" for t, c in GAME_CAPS.items()))
    src = p.add_mutually_exclusive_group()  # neither: info only (game, name, cap)
    src.add_argument("--orig", type=Path, help="the full scan; with --spec")
    src.add_argument("--image", type=Path, help="a finished crop")
    p.add_argument("--spec", type=Path, help="crop spec JSON (with --orig)")
    p.add_argument("--accept-edge", action="append", default=[], type=_edge_note, metavar="LABEL=REASON",
                   help="explain a cuts_ink edge that is really a rule or a seam")
    p.add_argument("--blanks-read", action="append", default=[], metavar="LABEL",
                   help="this off-rule blank edge was zoomed into and covers none of the article (repeat per edge)")
    p.add_argument("--no-edge-check-because", default="", help="required with --image")
    p.add_argument("--whole-page-because", default="",
                   help=f"required above {MAX_MEGAPIXELS:.0f} MP: why the page is all one Maccabi story, or which Maccabi article the crop is")
    p.add_argument("--replace", type=lambda s: wiki_case(re.sub(r"^(?:File|קובץ):", "", s.strip())),
                   help="existing newspaper file of this game (or no-game file) to upload a new version of")
    p.add_argument("--final-table-because", default="", metavar="REASON",
                   help="the table is the season's final one (every club played all its games): it may be printed "
                        "more than a week after the game, and --replace may put it over another issue's table")
    p.add_argument("--deleted-name-ok", type=_owner_yes, metavar="WHO, DATE: WHY",
                   help="the name was deleted before and the owner agreed to use it again, e.g. a wrong "
                        "table deleted to make room for the right one: '<who>, DD-MM-YYYY: <why>'")
    p.add_argument("--over-cap-ok", type=_owner_yes, metavar="WHO, DATE: WHY",
                   help="the game is at its cap and the owner agreed to add this one clip anyway, e.g. the "
                        "only one that proves the score: '<who>, DD-MM-YYYY: <why>'")
    p.add_argument("--comment", default="", help="upload summary; a new file has none, a new version a short default")
    p.add_argument("--rename", action="store_true",
                   help="with --replace: rename to the convention name even without an 'עמוד N' suffix")
    p.add_argument("--rename-only", action="store_true",
                   help="with --replace and no image: the file is already right, only fix its name")
    p.add_argument("--apply", action="store_true", help="upload; without it, a dry run")
    args = p.parse_args(argv)
    if args.rename_only and (not args.replace or args.orig or args.image):
        p.error("--rename-only needs --replace and no image")
    if args.deleted_name_ok and args.replace:
        p.error("--deleted-name-ok is for a new file; --replace needs a file that exists")
    if args.over_cap_ok and args.replace:
        p.error("--over-cap-ok is for a new file; --replace adds none")
    if args.orig and not args.spec:
        p.error("--orig needs --spec")
    if args.image and not args.no_edge_check_because:
        p.error("--image skips the edge check; say why with --no-edge-check-because")
    if args.no_game_because is not None and not args.no_game_because.strip():
        p.error("--no-game-because needs a reason")
    if args.no_game_because:
        game_only = [flag for flag, value in (("--opponent", args.opponent), ("--game-date", args.game_date),
                                              ("--game-page", args.game_page), ("--tier", args.tier),
                                              ("--rename", args.rename), ("--rename-only", args.rename_only),
                                              ("--final-table-because", args.final_table_because),
                                              ("--over-cap-ok", args.over_cap_ok))
                     if value]
        if game_only:
            p.error(f"--no-game-because has no game: drop {', '.join(game_only)}")
        if not args.about or not args.description:
            p.error("--no-game-because needs --about (the page it is about) and --description (its name)")
    else:
        if not args.opponent or not args.game_date:
            p.error("--opponent and --game-date are required (or --no-game-because for a piece with no game)")
        if args.about:
            p.error("--about is only for --no-game-because")
        args.tier = args.tier or "regular"
    return args


def api(**params) -> dict:
    """GET the API and return its JSON, refusing an HTML error page (CLAUDE.md: validate first)."""
    response = _session.get(API_URL, params={**params, "format": "json", "formatversion": "2"})
    if response.status_code != 200 or "application/json" not in response.headers.get("Content-Type", ""):
        raise WikiCheckError(f"API {params.get('action')} returned {response.status_code}: {response.text[:300]}")
    data = response.json()
    if "error" in data:
        raise WikiCheckError(f"API error: {data['error']}")
    return data


def find_game(sport: Sport, game_date: date, override: str | None) -> str:
    from maccabipediabot.maintenance.tickets.wiki_tickets import find_game_page
    title = game_page_title(override or find_game_page(sport, game_date))
    check_page_exists(title, "game page")
    return title


def check_page_exists(title: str, what: str, article: bool = False) -> None:
    """A link the file page writes must name a real page, never a redirect. An --about page
    must be an article too: [[קטגוריה:...]] would file the clip there and [[קובץ:...]] would
    show an image, instead of a link."""
    page = api(action="query", titles=title, redirects=0)["query"]["pages"][0]
    if page.get("missing") or page.get("invalid"):
        raise NewspaperClipError(f"{what} {title!r} does not exist")
    if "redirect" in page:
        raise NewspaperClipError(f"{what} {title!r} is a redirect; link the page it points to")
    if article and page.get("ns") != 0:
        raise NewspaperClipError(f"{what} {title!r} is not an article; name the page the piece is about")


# Each sport's game template, and the field that names a table file its game page can't find by name.
GAME_TEMPLATES = {Sport.FOOTBALL: ("קטלוג משחקים", FOOTBALL_TABLE_FIELD), Sport.BASKETBALL: ("משחק כדורסל", "טבלת משחק"),
                  Sport.VOLLEYBALL: ("משחק כדורעף", "טבלת ליגה")}


def game_template(text: str, sport: Sport):
    """The page's game template, so a field can be read."""
    name = GAME_TEMPLATES[sport][0]
    found = [t for t in mwparserfromhell.parse(text).filter_templates() if t.name.strip() == name]
    if len(found) != 1:
        raise NewspaperClipError(f"the game page has {len(found)} {name!r} templates, not 1")
    return found[0]


def _field(template, name: str) -> str:
    return template.get(name).value.strip() if template.has(name) else ""


def page_text_of(title: str) -> str:
    page = api(action="query", titles=title, prop="revisions", rvprop="content", rvslots="main")["query"]["pages"][0]
    return page["revisions"][0]["slots"]["main"]["content"]


def table_round_of(game_text: str, sport: Sport) -> TableRound:
    template = game_template(game_text, sport)
    return TableRound(competition=_field(template, "מפעל"), stage=_field(template, "שלב במפעל"),
                      season=_field(template, "עונה"))


def check_table_field(game_text: str, sport: Sport, file_name: str) -> None:
    """The game page finds its table by the file's name, but a file named in its own field comes
    first: a new table would not show there. A name whose file is gone is passed over by the template."""
    template, field = game_template(game_text, sport), GAME_TEMPLATES[sport][1]
    named = template.get(field).value.strip_code().strip().replace("_", " ") if template.has(field) else ""
    if named and named != file_name and file_text(named) is not None:
        raise NewspaperClipError(f"the game page already shows another table, {named!r}, named in its |{field}=")


def check_one_table(linked: list[str], clip: NewspaperClip, replace: str) -> None:
    """A game has one table. One still under an old name is replaced, never joined by a second."""
    names = [f.split(":", 1)[-1] for f in linked]
    others = [n for n in names if n.startswith(TABLE_NAME_STARTS) and n not in (clip.file_name, replace)]
    if others:
        raise NewspaperClipError(f"the game already has a table, {others[0]!r}; --replace it")


def name_new_issue(site, file_name: str, page_text: str) -> None:
    """The file page says which paper and day the picture is from; a table from another issue changes both."""
    import pywikibot as pw
    page = pw.FilePage(site, f"File:{file_name}")
    if page.text.strip() == page_text:
        return
    print(f"file page was: {page.text!r}")
    page.text = page_text
    page.save(summary="עדכון העיתון שממנו הטבלה", bot=True, quiet=True)


def check_season_over(sport: Sport, game_page: str, game_date: date) -> None:
    from maccabipediabot.maintenance.tickets.wiki_tickets import later_games_of_stage
    later = later_games_of_stage(sport, game_page, game_date)
    if later:
        raise NewspaperClipError(f"--final-table-because: Maccabi played {len(later)} more game(s) in these rounds "
                                 f"after this one, up to {later[-1]!r}; the final table goes on the last one")


def build_image(args: argparse.Namespace) -> tuple[Image.Image, list[str], list[str], Image.Image | None]:
    """The crop, the problems that block the upload, the waived checks, and a before/after preview."""
    overrides = []
    if args.image:
        overrides.append(f"no edge check: {args.no_edge_check_because}")
        if args.whole_page_because:
            overrides.append(f"whole page: {args.whole_page_because}")
        return load_scan(args.image), [], overrides, None
    orig = load_scan(args.orig)
    spec = load_spec(args.spec)
    accepted = dict(args.accept_edge)
    problems = []
    share = kept_fraction(orig.size, spec)
    print(f"kept:      {share:.0%} of a page")
    if share > MAX_KEPT_SHARE:
        if args.whole_page_because:
            overrides.append(f"whole page: {args.whole_page_because}")
        else:
            problems.append(f"the crop keeps {share:.0%} of a page, a whole page; crop to the Maccabi article, "
                            f"or --whole-page-because '<the page is all one Maccabi story, or the crop is only the Maccabi article: name it>'")
    flagged = []
    for edge in check_edges(orig, spec):
        print("   ", edge)
        if edge.verdict == "cuts_ink":
            flagged.append(edge)
            if edge.label in accepted:
                overrides.append(f"{edge.label}: {accepted[edge.label]}")
            else:
                problems.append(f"{edge.label} cuts ink: move it onto the rule or gutter, or "
                                f"--accept-edge '{edge.label}=<why it is not a cut>'")
        if edge.verdict == "off_rule":
            flagged.append(edge)
            if edge.label in args.blanks_read:
                overrides.append(f"{edge.label}: blank read")
            else:
                problems.append(f"{edge.label} is a blank edge off any rule: zoom into what it covers, "
                                f"then --blanks-read '{edge.label}'")
    crop = compose(orig, spec)
    return crop, problems, overrides, before_after(orig, spec, crop, flagged)


def linked_newspaper_files(game_page: str) -> list[str]:
    """Newspaper files linked to the game, also through a redirect to it (old spaced titles)."""
    templates = {f"תבנית:{name}" for name in TEMPLATES.values()}
    data = api(action="query", generator="backlinks", gbltitle=game_page, gblnamespace=6,
               gblredirect=1, gbllimit="max", prop="templates", tllimit="max",
               tltemplates="|".join(sorted(templates)))
    return sorted(p["title"] for p in data.get("query", {}).get("pages", [])
                  if any(t["title"] in templates for t in p.get("templates", [])))


def same_bytes_on_wiki(data: bytes) -> list[str]:
    sha1 = hashlib.sha1(data).hexdigest()
    found = api(action="query", list="allimages", aisha1=sha1, ailimit=10)["query"]["allimages"]
    return [f["title"] for f in found]


def was_deleted(file_name: str) -> bool:
    events = api(action="query", list="logevents", letype="delete", letitle=f"File:{file_name}", lelimit=1)
    return bool(events["query"]["logevents"])


def file_text(file_name: str) -> str | None:
    page = api(action="query", titles=f"File:{file_name}", prop="revisions", rvprop="content",
               rvslots="main")["query"]["pages"][0]
    if page.get("missing"):
        return None
    return page["revisions"][0]["slots"]["main"]["content"]


def resolved_title(title: str) -> str:
    """Follow a redirect (e.g. Oren's old spaced 'כדורסל: 13-04-1956 ...' titles)."""
    data = api(action="query", titles=title, redirects=1)["query"]
    return data["pages"][0]["title"]


def current_sha1(file_name: str) -> str | None:
    page = api(action="query", titles=f"File:{file_name}", prop="imageinfo", iiprop="sha1")["query"]["pages"][0]
    info = page.get("imageinfo")
    return info[0]["sha1"] if info else None


def check_replace_target(file_name: str, game_page: str, data: bytes, clip: NewspaperClip) -> list[str]:
    text = file_text(file_name)
    if clip.final_table_because and file_name == clip.file_name and text is not None:
        # The game's own table file, by its exact name: another issue's print may replace it, and
        # its page may have no tagging template yet. name_new_issue() writes the new issue there.
        return final_table_replace_problems(file_name, text, data, clip)
    problems = replace_base_problems(file_name, text)
    if problems:
        return problems
    link = re.search(r"שיוך משחק\s*=\s*([^\n|}]*)", text)
    linked = link.group(1).strip() if link else ""
    if not linked or resolved_title(linked) != game_page:
        return [f"--replace: {file_name} is linked to {linked or 'no game'!r}, not to {game_page!r}"]
    return replace_same_piece_problems(file_name, text, data, clip)


def final_table_replace_problems(file_name: str, text: str, data: bytes, clip: NewspaperClip) -> list[str]:
    if current_sha1(file_name) == hashlib.sha1(data).hexdigest():
        return [f"--replace: the wiki already has exactly this image as {file_name}"]
    printed = re.search(r"תאריך פרסום\s*=\s*(\d\d-\d\d-\d{4})", text)
    if printed and _date(printed[1]) > clip.publish_date:
        return [f"--replace: the table on the wiki was printed later ({printed[1]}); an earlier print can't "
                f"be more final"]
    return []


def check_no_game_replace_target(file_name: str, data: bytes, clip: NoGameClip) -> list[str]:
    """A new version of a no-game file: it must be one already (ללא משחק=כן, no game link),
    about the same page, and the same piece (paper, date, סיווג)."""
    text = file_text(file_name)
    problems = replace_base_problems(file_name, text)
    if problems:
        return problems
    if not re.search(rf"{NO_GAME_PARAM}\s*=\s*כן", text) or re.search(r"שיוך משחק\s*=\s*[^\s|}]", text):
        return [f"--replace: {file_name} is not a no-game file ({NO_GAME_PARAM}=כן, no שיוך משחק); "
                f"replace a game's file with the game params instead"]
    if file_name != clip.file_name:
        return [f"--replace: --description builds {clip.file_name!r}, not {file_name!r}; "
                f"give the file's own description"]
    if f"[[{clip.about_page}]]" not in text:
        return [f"--replace: {file_name} is not about [[{clip.about_page}]]"]
    return replace_same_piece_problems(file_name, text, data, clip)


def replace_base_problems(file_name: str, text: str | None) -> list[str]:
    if text is None:
        return [f"--replace: {file_name} does not exist"]
    if not file_name.lower().endswith((".jpg", ".jpeg")):
        return [f"--replace: {file_name} is not a JPEG; the crop is uploaded as JPEG bytes"]
    if not any(f"{{{{{t}" in text for t in TEMPLATES.values()):
        return [f"--replace: {file_name} is not a newspaper file"]
    return []


def replace_same_piece_problems(file_name: str, text: str, data: bytes,
                                clip: NewspaperClip | NoGameClip) -> list[str]:
    for param, wanted in (("שם עיתון", clip.paper), ("תאריך פרסום", f"{clip.publish_date:%d-%m-%Y}"),
                          ("סיווג", clip.classification)):
        found = re.search(rf"{param}\s*=\s*([^\n|}}]*)", text)
        if not found or found.group(1).strip() != wanted:
            return [f"--replace: {file_name} has {param}={found.group(1).strip() if found else '(none)'!r}, "
                    f"but this clip is {wanted!r}: a new version must be the same piece"]
    if current_sha1(file_name) == hashlib.sha1(data).hexdigest():
        return [f"--replace: the wiki already has exactly this image as {file_name}"]
    return []


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    sport = _SPORTS[args.sport]
    if args.no_game_because:
        return main_no_game(args, sport)

    from maccabipediabot.maintenance.tickets.wiki_tickets import GameLookupError
    try:
        game_page = find_game(sport, args.game_date, args.game_page)
        is_table = args.classification == "טבלת ליגה"
        game_text = page_text_of(game_page) if is_table else ""
        clip = NewspaperClip(paper=args.paper, publish_date=args.publish_date,
                             classification=args.classification, sport=sport, opponent=args.opponent,
                             game_date=args.game_date, game_page=game_page, description=args.description,
                             table_round=table_round_of(game_text, sport) if is_table else None,
                             final_table_because=args.final_table_because.strip())
        if is_table:
            check_table_field(game_text, sport, args.replace or clip.file_name)
        if clip.final_table_because:
            check_season_over(sport, game_page, args.game_date)
        file_name = args.replace or clip.file_name
        linked = linked_newspaper_files(game_page)
        existing = counted_for_cap(clip, linked)
        if is_table:
            check_one_table(linked, clip, args.replace)
        print(f"game page: {game_page}\nfile:      {file_name}")
        if args.replace and not args.rename_only and rename_target(args.replace, clip, args.rename):
            print(f"rename to: {rename_target(args.replace, clip, args.rename)}  (after the new version)")
        print(file_text(file_name) if args.replace else clip.page_text)
        if args.replace and clip.final_table_because:
            print(f"page text becomes:\n{clip.page_text}")
        foreign = is_foreign(clip)
        cap = game_cap(args.tier, foreign)
        cap_note = ("a table is outside the cap" if clip.is_table
                    else f"{len(existing)} of the opponent's press count toward its own cap of {cap}" if foreign
                    else f"{len(existing)} count toward the cap of {cap}; tables and the opponent's press don't")
        print(f"linked:    {len(linked)} newspaper file(s) on this game ({cap_note})"
              f"{''.join(chr(10) + '           ' + f for f in linked)}")
        if not args.replace and not clip.is_table and len(existing) >= cap:
            hint = "" if foreign else f" ({args.tier}; ask whether the game is a higher --tier)"
            print(f"AT CAP:    this makes {len(existing) + 1} on a cap of {cap}, agreed: {args.over_cap_ok}" if args.over_cap_ok
                  else f"AT CAP:    no room for a new file; a swap needs the maintainer's choice{hint}")
        if not args.replace and file_text(file_name) is not None:
            print(f"EXISTS:    {file_name} is already on the wiki; {taken_hint(clip)}")
        if not (args.orig or args.image):
            if args.rename_only:
                return rename_only(args, clip, game_page)
            print("info only: no image given (add --orig/--spec or --image to check a crop)")
            return 0
        print("edges:")
        image, problems, overrides, comparison = build_image(args)
    except (NewspaperClipError, GameLookupError, CropSpecError, WikiCheckError) as error:
        print(f"REFUSED: {error}")
        return 2

    print(f"image:     {image.width}x{image.height} ({image.width * image.height / 1e6:.1f} MP)")
    data = image_bytes(args, image)
    names_new_issue = bool(args.replace and clip.final_table_because and file_name == clip.file_name)
    already_uploaded = (current_sha1(file_name) == hashlib.sha1(data).hexdigest()
                        and (not args.replace or (names_new_issue and file_text(file_name) != clip.page_text)))
    if already_uploaded:
        print(f"finish:    the wiki already has exactly this image as {file_name} (an earlier --apply "
              f"stopped after the upload); --apply now only finishes the file page and checks the link")
    else:
        problems += upload_problems(args, clip, file_name, game_page, existing, image, data)

    save_previews(args, image, comparison)
    if problems:
        print("REFUSED:\n  " + "\n  ".join(problems))
        return 2
    if not args.apply:
        print("dry run: everything passes; add --apply to upload")
        return 0
    comment = upload_summary(args, "חיתוך לכתבה על מכבי בלבד")
    print_waived(overrides)
    from maccabipediabot.common.wiki_login import get_site
    if not already_uploaded:
        from maccabipediabot.maintenance.tickets.wiki_tickets import upload_file
        upload_file(get_site(), file_name, data, file_text(file_name) if args.replace else clip.page_text, comment)
    if names_new_issue:  # after the picture; a run that stops between the two finishes here when run again
        name_new_issue(get_site(), file_name, clip.page_text)
    finish(file_name, game_page, game_category=sport is Sport.FOOTBALL)
    target = rename_target(args.replace, clip, args.rename) if args.replace else None
    if target:
        rename(file_name, target, game_page)
    # A table shows apart from the press gallery, so it doesn't make a page one "with a newspaper".
    return verify_after(game_page, target or file_name, require_media=not clip.is_table)


def main_no_game(args: argparse.Namespace, sport: Sport) -> int:
    """A piece with no game page: the same crop checks, no cap or game dates, and the file
    page links the page it is about instead of a game."""
    try:
        clip = NoGameClip(paper=args.paper, publish_date=args.publish_date, sport=sport,
                          description=args.description, about_page=args.about,
                          classification=args.classification)
        check_page_exists(args.about, "--about page", article=True)
        file_name = args.replace or clip.file_name
        print(f"no game:   {args.no_game_because}\nabout:     {args.about}\nfile:      {file_name}")
        if args.replace:
            print(f"replace:   a new version of {file_name}; its page text stays")
        else:
            print(clip.page_text)
            if file_text(file_name) is not None:
                print(f"EXISTS:    {file_name} is already on the wiki; {taken_hint(clip)}")
        if not (args.orig or args.image):
            print("info only: no image given (add --orig/--spec or --image to check a crop)")
            return 0
        print("edges:")
        image, problems, overrides, comparison = build_image(args)
    except (NewspaperClipError, CropSpecError, WikiCheckError) as error:
        print(f"REFUSED: {error}")
        return 2

    print(f"image:     {image.width}x{image.height} ({image.width * image.height / 1e6:.1f} MP)")
    data = image_bytes(args, image)
    already_uploaded = not args.replace and current_sha1(file_name) == hashlib.sha1(data).hexdigest()
    if already_uploaded:
        print(f"finish:    the wiki already has exactly this image as {file_name}; --apply now only purges")
    elif args.replace:
        problems += image_problems(args, file_name, image, data)
        problems += check_no_game_replace_target(file_name, data, clip)
    else:
        problems += new_file_problems(args, clip, file_name, image, data)
    save_previews(args, image, comparison)
    if problems:
        print("REFUSED:\n  " + "\n  ".join(problems))
        return 2
    if not args.apply:
        print("dry run: everything passes; add --apply to upload")
        return 0
    comment = upload_summary(args, "גרסה חדשה של הקטע")
    print_waived(overrides)
    from maccabipediabot.common.wiki_login import get_site
    from maccabipediabot.common.wiki_purge import purge_pages
    from maccabipediabot.maintenance.tickets.wiki_tickets import upload_file
    site = get_site()
    if not already_uploaded:
        upload_file(site, file_name, data, file_text(file_name) if args.replace else clip.page_text, comment)
    purge_pages(site, [args.about, f"File:{file_name}"])
    print(f"uploaded: https://www.maccabipedia.co.il/File:{file_name.replace(' ', '_')}")
    return verify_after(args.about, file_name)


def verify_after(page: str, file_name: str, *, require_media: bool = False) -> int:
    """Look at the page and the file the way a reader gets them. The upload already happened,
    so whatever goes wrong here says so: running --apply again is not the fix."""
    from maccabipediabot.maintenance.verify_page import verify_untouched
    try:
        fine = verify_untouched([page, f"File:{file_name}"], require_media=require_media)
    except (requests.RequestException, RuntimeError) as error:
        print(f"UPLOADED, NOT CHECKED: verify_page could not finish ({error}); run it on the page yourself")
        return 1
    if not fine:
        flag = " --require-media" if require_media else ""
        print(f"UPLOADED, BUT THE PAGE IS NOT RIGHT: fix what is named above, then check again (do not upload):\n"
              f"  uv run python -m maccabipediabot.maintenance.verify_page{flag} {shlex.quote(page)} "
              f"{shlex.quote(f'File:{file_name}')}")
        return 1
    return 0


def upload_summary(args: argparse.Namespace, new_version_line: str) -> str:
    """The note in the file history. A new file has none: a fixed line only repeated the
    classification in its name. A new version says in a short line what changed."""
    return args.comment or (new_version_line if args.replace else "")


def print_waived(overrides: list[str]) -> None:
    """Why a check was waived is for whoever runs the tool, not for the file's history:
    the upload summary never carries it."""
    for note in overrides:
        print(f"waived:    {note}")


def rename_only(args: argparse.Namespace, clip: NewspaperClip, game_page: str) -> int:
    """A file that is already the right image (a whole Maccabi page) only needs its name fixed."""
    problems = check_replace_target(args.replace, game_page, b"", clip)
    target = rename_target(args.replace, clip, args.rename)
    if not target:
        problems.append(f"{args.replace} has no 'עמוד N' to fix, or already has the convention name")
    elif file_text(target) is not None:
        problems.append(f"{target} is taken; give this piece its own --description")
    if problems:
        print("REFUSED:\n  " + "\n  ".join(problems))
        return 2
    print(f"rename to: {target}")
    if not args.apply:
        print("dry run: the rename passes; add --apply to rename")
        return 0
    rename(args.replace, target, game_page)
    return verify_after(game_page, target, require_media=not clip.is_table)


def rename_target(file_name: str, clip: NewspaperClip, force: bool = False) -> str | None:
    """The clip's convention name, for a replaced file still named for a whole page
    ('... עמוד 68.jpg'), for a table (its game page finds it by that name only), or for any
    off-convention name when --rename asks for it."""
    if clip.file_name == file_name or not (force or clip.is_table or re.search(r"עמוד \d+", file_name)):
        return None
    return clip.file_name


def rename(old: str, new: str, game_page: str) -> None:
    import pywikibot as pw

    from maccabipediabot.common.wiki_login import get_site
    from maccabipediabot.common.wiki_purge import purge_pages

    site = get_site()
    old_page = pw.FilePage(site, f"File:{old}")
    old_page.move(f"File:{new}", reason="שם לפי המוסכמה, אחרי חיתוך לכתבה", noredirect=True)
    print(f"renamed:  {old}\n       -> https://www.maccabipedia.co.il/File:{new.replace(' ', '_')}")
    # No redirect is left, so every page still pointing at the old name shows a red link.
    # Pages that list the file through a query (season pages, date pages) heal on a purge;
    # a page that types the name into its own text does not, and needs an edit.
    users = _old_name_users(old_page)
    purge_pages(site, [game_page, *users])
    time.sleep(3)
    for title in sorted(_old_name_users(old_page)):
        print(f"FIX BY HAND: {title} still links the old name in its text")


def _old_name_users(old_page) -> set[str]:
    return {p.title() for p in old_page.using_pages()} | {p.title() for p in old_page.backlinks()}


def image_bytes(args: argparse.Namespace, image: Image.Image) -> bytes:
    """A finished JPEG --image goes up byte for byte; anything built here is encoded once."""
    if args.image and args.image.suffix.lower() in (".jpg", ".jpeg"):
        original = Image.open(args.image)
        if original.getexif().get(0x0112, 1) == 1:  # no EXIF rotation to bake in
            return args.image.read_bytes()
    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=92)
    return buffer.getvalue()


def upload_problems(args: argparse.Namespace, clip: NewspaperClip, file_name: str, game_page: str,
                    existing: list[str], image: Image.Image, data: bytes) -> list[str]:
    """Every wiki-side rule for one upload, in one place. Wiki reads all go through api()."""
    if not args.replace:
        problems = new_file_problems(args, clip, file_name, image, data)
        try:
            check_cap(existing, 1, args.tier, is_foreign(clip))
        except NewspaperClipError as error:
            if not args.over_cap_ok:
                problems.append(f"{error}. If the owner agreed to this clip on top of the cap: "
                                f"--over-cap-ok '<who>, DD-MM-YYYY: <why>'")
        return problems
    problems = image_problems(args, file_name, image, data)
    problems += check_replace_target(args.replace, game_page, data, clip)
    target = rename_target(args.replace, clip, args.rename)
    if target and file_text(target) is not None:
        problems.append(f"after the new version, {args.replace} would be renamed to {target}, which is "
                        f"taken; give this piece its own --description")
    return problems


def new_file_problems(args: argparse.Namespace, clip: NewspaperClip | NoGameClip, file_name: str,
                      image: Image.Image, data: bytes) -> list[str]:
    """A new file: a whole page, a taken or deleted name, the same bytes under another name."""
    problems = image_problems(args, file_name, image, data)
    if file_text(file_name) is not None:
        problems.append(f"{file_name} already exists with a different image; {taken_hint(clip)}")
    if was_deleted(file_name):
        if args.deleted_name_ok:
            print(f"deleted:   {file_name} was deleted before; uploading it again was agreed: {args.deleted_name_ok}")
        else:
            problems.append(f"{file_name} was deleted by an admin before; ask before uploading it again, "
                            f"then --deleted-name-ok '<who>, DD-MM-YYYY: <why>'")
    return problems


def image_problems(args: argparse.Namespace, file_name: str, image: Image.Image, data: bytes) -> list[str]:
    problems = []
    megapixels = image.width * image.height / 1e6
    if args.image and megapixels > MAX_MEGAPIXELS and not args.whole_page_because:
        problems.append(f"{megapixels:.1f} MP is a whole page; crop to the Maccabi article, or "
                        f"--whole-page-because '<the page is all one Maccabi story, or the crop is only the Maccabi article: name it>'")
    duplicates = [t for t in same_bytes_on_wiki(data) if t.removeprefix("File:").removeprefix("קובץ:") != file_name]
    if duplicates:
        problems.append(f"the same image is already on the wiki: {', '.join(duplicates)}")
    return problems


def save_previews(args: argparse.Namespace, image: Image.Image, comparison: Image.Image | None) -> None:
    preview = (args.spec or args.image).with_suffix(".preview.jpg")
    image.save(preview, quality=90)
    print(f"preview:   {preview}")
    if comparison is not None:
        comparison_path = preview.with_suffix("").with_suffix(".before_after.jpg")
        comparison.save(comparison_path, quality=85)
        print(f"compare:   {comparison_path}  (show this to the maintainer)")


def finish(file_name: str, game_page: str, game_category: bool) -> None:
    """After the upload: purge, then confirm the game link took. Safe to re-run."""
    import pywikibot as pw

    from maccabipediabot.common.wiki_login import get_site
    from maccabipediabot.common.wiki_purge import purge_pages

    site = get_site()
    purge_pages(site, [game_page, f"File:{file_name}"])
    # The templates file a wrong or empty game link under a tracking category. Categories
    # land after the links update, so look a few times before concluding.
    for _ in range(4):
        time.sleep(5)
        categories = [c.title() for c in pw.FilePage(site, f"File:{file_name}").categories()]
        if categories:
            break
    bad = [c for c in categories if "שיוך לא תקין" in c or "ללא שיוך" in c]
    if not categories:
        raise RuntimeError(f"uploaded, but {file_name} has no categories yet: open it and check the game link")
    if bad:
        raise RuntimeError(f"uploaded, but the game link is broken: {', '.join(bad)}")
    # Football files also land in a per-game category ("עיתונות למשחק מה-..."); its absence
    # means the template did not recognise the game.
    if game_category and not any("עיתונות למשחק" in c for c in categories):
        raise RuntimeError(f"uploaded, but {file_name} is not in its per-game category: check the game link")
    print(f"uploaded: https://www.maccabipedia.co.il/File:{file_name.replace(' ', '_')}")


if __name__ == "__main__":
    sys.exit(main())
