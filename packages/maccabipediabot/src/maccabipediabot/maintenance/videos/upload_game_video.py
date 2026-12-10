"""Put one game video (football, basketball or volleyball) on MaccabiPedia, end to end:

  1. Back the file up to the MaccabiPedia Google Drive, under the archive's folder and
     file-name convention (`drive_backup.py`). Skipped when the file already lives in the
     Drive video tree (restoring a deleted video from its backup).
  2. Upload it to MaccabiPedia's YouTube channel.
  3. Add it to its season playlist (creating the playlist if missing).
  4. Set the matching video field on the wiki game page to the new URL.

Game metadata (season, competition, stage, opponent, scores, home side) is read from the
wiki page: the wiki is the single source of truth. The operator supplies the file, the
page title, the video type, and where the Drive is mounted.

Pre-flight: the target wiki field must be empty. If it's already filled we abort before
touching Drive or YouTube (don't clobber a working link). `--slot 2` targets the second
field (`משחק מלא2` / `תקציר וידאו2`).

If upload succeeds but the wiki step fails, the video URL is logged loudly with the exact
recovery command. There is no rollback: YouTube uploads cost 1,600 quota units and the
daily cap is 10,000, so re-uploading on every retry would burn through fast.

Every sport: the page prefix (`משחק:`, `כדורסל:`, `כדורעף:`) picks the template, the
video fields, the title and playlist form and the Drive tree (`sport_templates.py`).
"""
import argparse
import logging
import os
import shlex
import urllib.parse
from dataclasses import dataclass
from pathlib import Path

import mwparserfromhell as mw
import pywikibot as pw

from maccabipediabot.common.logging_setup import setup_logging
from maccabipediabot.common.wiki_login import get_site
from maccabipediabot.maintenance.videos.drive_backup import (
    DRIVE_ROOT_ENV,
    backup_file_name,
    backup_folder,
    copy_to_drive,
    is_inside_video_backup,
    maccabi_is_home,
)
from maccabipediabot.maintenance.videos.sport_templates import (
    FOOTBALL,
    SPORT_TEMPLATES,
    SportTemplate,
    sport_for_page,
)
from maccabipediabot.maintenance.videos.update_wiki_video_field import set_video_field
from maccabipediabot.maintenance.videos.youtube.title import (
    FULL_MATCH,
    HIGHLIGHTS,
    VideoType,
    format_video_title,
    season_playlist_title,
)
from maccabipediabot.maintenance.videos.youtube.upload import upload_and_add_to_playlist

logger = logging.getLogger(__name__)

SLOTS = (1, 2)
YOUTUBE_TITLE_LIMIT = 100


def sport_of(wiki_page_title: str) -> SportTemplate:
    """The sport of a game page, from its prefix."""
    sport = sport_for_page(wiki_page_title)
    if sport is None:
        raise ValueError(f"{wiki_page_title!r} is not a game page of any sport")
    return SPORT_TEMPLATES[sport]


def wiki_field_for(sport: SportTemplate, video_type: VideoType, slot: int) -> str:
    """The video parameter for this type and slot, e.g. `משחק מלא` or `תקציר וידאו2`."""
    if slot not in SLOTS:
        raise ValueError(f"slot must be one of {SLOTS}, got {slot}")
    params = sport.full_game_params if video_type == FULL_MATCH else sport.highlights_params
    return params[slot - 1]


def sport_label(sport: SportTemplate) -> str:
    """The word added to titles and playlists: none for football, which keeps its old form."""
    return "" if sport is FOOTBALL else sport.hebrew_name


CLI_VIDEO_TYPE_TO_INTERNAL: dict[str, VideoType] = {
    "full-match": FULL_MATCH,
    "highlights": HIGHLIGHTS,
}


@dataclass(frozen=True)
class GameMetadata:
    season: str  # normalized to "YYYY-YY" (dash form, matching channel title convention)
    competition: str
    stage: str
    opponent: str
    maccabi_score: int
    opponent_score: int


def wiki_page_url(wiki_page_title: str) -> str:
    """URL-encode the title so YouTube's auto-linkifier treats the description as clickable."""
    return "https://www.maccabipedia.co.il/" + urllib.parse.quote(wiki_page_title.replace(" ", "_"), safe=":")


def _game_template(wikitext: str, template_name: str, page_title_hint: str) -> mw.nodes.Template:
    parsed = mw.parse(wikitext)
    templates = parsed.filter_templates(matches=lambda tmpl: tmpl.name.strip() == template_name)
    if not templates:
        raise LookupError(f"Template '{template_name}' not found on {page_title_hint}")
    return templates[0]


def parse_game_metadata(
    wikitext: str, page_title_hint: str = "", template_name: str = FOOTBALL.template_name,
) -> GameMetadata:
    """Pure function: extract `GameMetadata` from the page's wikitext.

    The three sports' game templates share these field names.
    """
    tmpl = _game_template(wikitext, template_name, page_title_hint)

    def required(field: str) -> str:
        if not tmpl.has(field):
            raise LookupError(f"Required field '{field}' missing on {page_title_hint}")
        value = str(tmpl.get(field).value).strip()
        if not value:
            raise LookupError(f"Required field '{field}' is empty on {page_title_hint}")
        return value

    return GameMetadata(
        season=required("עונה").replace("/", "-"),
        competition=required("מפעל"),
        stage=required("שלב במפעל"),
        opponent=required("שם יריבה"),
        maccabi_score=int(required("תוצאת משחק מכבי")),
        opponent_score=int(required("תוצאת משחק יריבה")),
    )


def fetch_game_metadata(site: pw.Site, page_title: str, sport: SportTemplate) -> GameMetadata:
    page = pw.Page(site, page_title)
    if not page.exists():
        raise LookupError(f"Wiki page not found: {page_title}")
    return parse_game_metadata(page.text, page_title, sport.template_name)


def _check_wiki_field_empty(
    site: pw.Site, wiki_page_title: str, sport: SportTemplate, field: str,
) -> None:
    """Abort if the target wiki field already has a value — we don't want to clobber it.

    Race note: a concurrent edit between this check and `set_video_field`'s save can still
    happen; set_video_field re-checks at save time and raises if the field became non-empty.
    """
    page = pw.Page(site, wiki_page_title)
    if not page.exists():
        raise LookupError(f"Wiki page not found: {wiki_page_title}")
    tmpl = _game_template(page.text, sport.template_name, wiki_page_title)
    existing = str(tmpl.get(field).value).strip() if tmpl.has(field) else ""
    if existing:
        raise ValueError(
            f"Wiki field '{field}' on {wiki_page_title} is already set to '{existing}'. "
            f"Refusing to clobber. If the existing value is broken, clear it manually first."
        )


def drive_destination(
    *,
    video_path: Path,
    wiki_page_title: str,
    sport: SportTemplate,
    metadata: GameMetadata,
    video_type: VideoType,
    drive_root: Path,
    drive_dir: Path | None,
) -> Path | None:
    """Where the backup goes; None when the file already lives in the Drive video tree."""
    if is_inside_video_backup(video_path, drive_root):
        return None
    if drive_dir and not is_inside_video_backup(drive_dir, drive_root):
        raise ValueError(f"--drive-dir {drive_dir} is not inside the Drive video tree under {drive_root}")
    folder = drive_dir or drive_root / backup_folder(
        sport=sport,
        season=metadata.season,
        competition=metadata.competition,
        stage=metadata.stage,
        video_type=video_type,
    )
    name = backup_file_name(
        season=metadata.season,
        competition=metadata.competition,
        stage=metadata.stage,
        opponent=metadata.opponent,
        maccabi_score=metadata.maccabi_score,
        opponent_score=metadata.opponent_score,
        maccabi_home=maccabi_is_home(wiki_page_title),
        video_type=video_type,
        suffix=video_path.suffix,
    )
    return folder / name


def upload_game_video(
    *,
    video_path: Path,
    wiki_page_title: str,
    video_type: VideoType,
    drive_root: Path,
    drive_dir: Path | None = None,
    slot: int = 1,
    dry_run: bool = False,
) -> str:
    """Run the full pipeline: Drive backup, YouTube upload + playlist, wiki field.

    When `dry_run=True`, fetches metadata, runs the pre-flight check, and prints the
    Drive path / YouTube title / playlist / wiki field it *would* produce, without
    copying, uploading or editing the wiki. Returns an empty string.
    """
    if not video_path.is_file():
        raise FileNotFoundError(f"Video not found: {video_path}")
    if not (drive_root / "מכביפדיה_ראשי").is_dir():
        raise FileNotFoundError(
            f"No מכביפדיה_ראשי folder under the Drive root {drive_root}. "
            f"Pass --drive-root or set {DRIVE_ROOT_ENV}."
        )

    sport = sport_of(wiki_page_title)
    wiki_field = wiki_field_for(sport, video_type, slot)
    site = get_site()
    _check_wiki_field_empty(site, wiki_page_title, sport, wiki_field)

    metadata = fetch_game_metadata(site, wiki_page_title, sport)
    logger.info("Fetched metadata from wiki: %s", metadata)
    backup_path = drive_destination(
        video_path=video_path,
        wiki_page_title=wiki_page_title,
        sport=sport,
        metadata=metadata,
        video_type=video_type,
        drive_root=drive_root,
        drive_dir=drive_dir,
    )

    youtube_title = format_video_title(
        season=metadata.season,
        competition=metadata.competition,
        round_name=metadata.stage,
        maccabi_score=metadata.maccabi_score,
        opponent=metadata.opponent,
        opponent_score=metadata.opponent_score,
        video_type=video_type,
        sport_label=sport_label(sport),
    )
    description = wiki_page_url(wiki_page_title)
    playlist_title = season_playlist_title(metadata.season, sport_label(sport))
    if len(youtube_title) > YOUTUBE_TITLE_LIMIT:
        # Refused here, so the dry run catches it before anything is copied or uploaded.
        raise ValueError(
            f"YouTube title is {len(youtube_title)} characters, over YouTube's "
            f"{YOUTUBE_TITLE_LIMIT}: {youtube_title}"
        )

    drive_line = str(backup_path) if backup_path else "skip, the file is already in the Drive video tree"
    if dry_run:
        logger.info("DRY RUN — would upload:")
        logger.info("  file:        %s", video_path)
        logger.info("  drive:       %s", drive_line)
        logger.info("  title:       %s", youtube_title)
        logger.info("  playlist:    %s", playlist_title)
        logger.info("  description: %s", description)
        logger.info("  wiki field:  %s on %s", wiki_field, wiki_page_title)
        return ""

    if backup_path:
        copied = copy_to_drive(video_path, backup_path)
        logger.info("Drive backup %s: %s", "written" if copied else "already there", backup_path)
    else:
        logger.info("Drive backup: %s", drive_line)

    logger.info("Uploading %s as %r to %r", video_path, youtube_title, playlist_title)
    video_id = upload_and_add_to_playlist(video_path, youtube_title, playlist_title, description)
    video_url = f"https://www.youtube.com/watch?v={video_id}"
    logger.info("Uploaded %s — now updating wiki field %r on %s", video_url, wiki_field, wiki_page_title)

    try:
        set_video_field(site, wiki_page_title, wiki_field, video_url, sport=sport.sport)
    except Exception:
        # Build a copy-pasteable recovery command — %r wraps Hebrew strings in single
        # quotes that the shell re-interprets, breaking the paste. shlex.quote emits
        # shell-safe quoting that survives a real copy-paste.
        recovery = " ".join([
            "uv run python -m maccabipediabot.maintenance.videos.update_wiki_video_field",
            f"--page {shlex.quote(wiki_page_title)}",
            f"--field {shlex.quote(wiki_field)}",
            f"--url {shlex.quote(video_url)}",
        ])
        logger.exception(
            "Upload succeeded (%s) but wiki update failed. Run this to finish the job:\n%s",
            video_url, recovery,
        )
        raise
    return video_id


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--file", required=True, help="Path to the video file")
    parser.add_argument("--wiki-page", required=True, help="Full wiki page title (e.g. 'משחק:...')")
    parser.add_argument(
        "--video-type", required=True, choices=sorted(CLI_VIDEO_TYPE_TO_INTERNAL.keys()),
    )
    parser.add_argument(
        "--slot", type=int, choices=SLOTS, default=1,
        help="Which video field to fill: 1 (default) or 2 for the second video of that type.",
    )
    parser.add_argument(
        "--drive-root", default=os.environ.get(DRIVE_ROOT_ENV),
        help=f"Local mount of the shared Drive, the folder holding מכביפדיה_ראשי "
             f"(default: ${DRIVE_ROOT_ENV}).",
    )
    parser.add_argument(
        "--drive-dir",
        help="Back up into this folder instead of the one the convention picks. Needed for "
             "competitions with no folder rule (European games).",
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="Fetch metadata and print the computed Drive path / YouTube title / playlist / "
             "wiki field, but don't copy, upload or edit the wiki. No quota cost.",
    )
    args = parser.parse_args()
    if not args.drive_root:
        parser.error(f"--drive-root is required when ${DRIVE_ROOT_ENV} is not set")

    setup_logging(level=logging.INFO)
    pw.config.verbose_output = False

    video_id = upload_game_video(
        video_path=Path(args.file),
        wiki_page_title=args.wiki_page,
        video_type=CLI_VIDEO_TYPE_TO_INTERNAL[args.video_type],
        drive_root=Path(args.drive_root),
        drive_dir=Path(args.drive_dir) if args.drive_dir else None,
        slot=args.slot,
        dry_run=args.dry_run,
    )
    if video_id:
        logger.info("Done. https://www.youtube.com/watch?v=%s", video_id)


if __name__ == "__main__":
    main()
