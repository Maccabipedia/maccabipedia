"""Where a game video is backed up on the MaccabiPedia Google Drive, and the copy.

Football follows what the archive already holds
(`.claude/maccabipedia_youtube_channel.md`, "Google Drive Video Backup Structure"):

    מכביפדיה_ראשי/וידאו/כדורגל/עונות/עונת 1993-94/גביע המדינה/גמר/משחק מלא/
        עונת 1993-94 גביע המדינה גמר מכבי תל אביב 0-2 הפועל תל אביב משחק מלא.mp4

Basketball and volleyball mirror it under `וידאו/כדורסל/עונות/` and `וידאו/כדורעף/עונות/`,
with the wiki's competition name as the folder. Their older files, outside that tree,
stay where they are.

The home team comes first, as in the game page title. The score digits are written
away-first (`0-2` for a 2-0 home win), the same reversal the YouTube titles use.
"""
import filecmp
import re
import shutil
from pathlib import Path

from maccabipediabot.maintenance.videos.sport_templates import FOOTBALL, SportTemplate
from maccabipediabot.maintenance.videos.youtube.title import FULL_MATCH, HIGHLIGHTS, VideoType

DRIVE_ROOT_ENV = "MACCABIPEDIA_GOOGLE_DRIVE_ROOT"
VIDEO_DIR = Path("מכביפדיה_ראשי", "וידאו")
MACCABI = "מכבי תל אביב"

# Football: wiki competition name -> its folder. The league folder kept its old name
# after the top division became ליגת העל in 1999. European competitions use English
# folders with a different depth, so they are not mapped: the operator places those by
# hand. The other sports have no older tree to match and use the wiki name as is.
FOOTBALL_COMPETITION_FOLDERS = {
    "ליגת העל": "ליגה לאומית",
    "ליגה לאומית": "ליגה לאומית",
    "גביע המדינה": "גביע המדינה",
    "גביע הטוטו": "גביע הטוטו",
}
TYPE_FOLDERS: dict[VideoType, str] = {FULL_MATCH: "משחק מלא", HIGHLIGHTS: "תקציר"}

_TITLE_TEAMS = re.compile(r"^[^:]+:\d{2}-\d{2}-\d{4} (?P<home>.+?) נגד (?P<away>.+?) - .+$")
_FORBIDDEN_IN_NAME = re.compile(r'[\\/:*?<>|]')


def maccabi_is_home(page_title: str) -> bool:
    """Read the side from the page title, which lists the home team first."""
    match = _TITLE_TEAMS.match(page_title)
    if not match:
        raise ValueError(f"Cannot read the teams from page title {page_title!r}")
    if match["home"] == MACCABI:
        return True
    if match["away"] == MACCABI:
        return False
    raise ValueError(f"Neither side is {MACCABI!r} in page title {page_title!r}")


def _safe(part: str) -> str:
    """Windows names cannot hold `"`; the archive writes it as `''` (e.g. `ת''א`).

    A `/` (`משחק דירוג 5/6`) becomes `-`; any other forbidden character is refused.
    """
    part = part.replace('"', "''").replace("/", "-")
    if _FORBIDDEN_IN_NAME.search(part):
        raise ValueError(f"{part!r} holds a character a Drive file name cannot have")
    return part


_TOTO_GROUP_PREFIX = "שלב הבתים - "
_LEG = re.compile(r"^(?P<round>.+?) - (?P<leg>משחק \d+)$")


def stage_folders(stage: str) -> tuple[str, ...]:
    """The wiki's football stage as the football archive's folders.

    - A cup round keeps no geresh: wiki `סיבוב ח'` is folder `סיבוב ח`.
    - The Toto Cup group stage drops its prefix: `שלב הבתים - מחזור 3` is `מחזור 3`.
    - A two-legged tie gets a leg subfolder: `רבע גמר - משחק 1` is `רבע גמר/משחק 1`.
    """
    stage = stage.removeprefix(_TOTO_GROUP_PREFIX)
    leg = _LEG.match(stage)
    parts = (leg["round"], leg["leg"]) if leg else (stage,)
    return tuple(_safe(part.rstrip("'׳")) for part in parts)


def seasons_dir(sport: SportTemplate) -> Path:
    return VIDEO_DIR / sport.hebrew_name / "עונות"


def backup_folder(
    *, sport: SportTemplate, season: str, competition: str, stage: str, video_type: VideoType,
) -> Path:
    """The backup folder under the Drive root. `season` is in dash form (`1969-70`)."""
    if sport is FOOTBALL:
        folder = FOOTBALL_COMPETITION_FOLDERS.get(competition)
        if folder is None:
            raise ValueError(
                f"No Drive folder rule for competition {competition!r}. "
                f"Pass --drive-dir with the folder to back it up to."
            )
        stages = stage_folders(stage)
    else:
        # No older tree to match: the wiki's names as they are.
        folder, stages = _safe(competition), (_safe(stage),)
    return seasons_dir(sport).joinpath(f"עונת {season}", folder, *stages, TYPE_FOLDERS[video_type])


def backup_file_name(
    *,
    season: str,
    competition: str,
    stage: str,
    opponent: str,
    maccabi_score: int,
    opponent_score: int,
    maccabi_home: bool,
    video_type: VideoType,
    suffix: str,
) -> str:
    """The backup file name: home team first, score digits away-first."""
    if maccabi_home:
        home, away, home_score, away_score = MACCABI, opponent, maccabi_score, opponent_score
    else:
        home, away, home_score, away_score = opponent, MACCABI, opponent_score, maccabi_score
    name = (
        f"עונת {season} {competition} {stage} {home} {away_score}-{home_score} {away} "
        f"{TYPE_FOLDERS[video_type]}"
    )
    return _safe(name) + suffix.lower()


def is_inside_video_backup(path: Path, drive_root: Path) -> bool:
    """True when the file already lives in the Drive video tree, as in a restore."""
    return path.resolve().is_relative_to((drive_root / VIDEO_DIR).resolve())


def copy_to_drive(src: Path, dest: Path) -> bool:
    """Copy `src` to `dest`; False when an identical file is already there.

    Writes to a `.partial` name first, so a copy cut short never looks like a backup.
    A different file already at `dest` is an error, never overwritten.
    """
    if dest.exists():
        if filecmp.cmp(src, dest, shallow=False):
            return False
        raise FileExistsError(f"A different file is already at {dest}; not overwriting it")
    dest.parent.mkdir(parents=True, exist_ok=True)
    partial = dest.with_name(dest.name + ".partial")
    try:
        shutil.copyfile(src, partial)
        if partial.stat().st_size != src.stat().st_size:
            raise OSError(f"Copy to {dest} came out the wrong size; removed it")
        partial.rename(dest)
    except BaseException:
        # Ctrl-C included: a half-written file must not sit on the shared Drive.
        partial.unlink(missing_ok=True)
        raise
    return True
