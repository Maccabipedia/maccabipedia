from pathlib import Path

import pytest

from maccabipediabot.maintenance.videos.drive_backup import (
    backup_file_name,
    backup_folder,
    copy_to_drive,
    is_inside_video_backup,
    maccabi_is_home,
    stage_folders,
)
from maccabipediabot.maintenance.videos.sport_templates import BASKETBALL, FOOTBALL, VOLLEYBALL
from maccabipediabot.maintenance.videos.youtube.title import FULL_MATCH, HIGHLIGHTS

SEASONS = Path("מכביפדיה_ראשי", "וידאו", "כדורגל", "עונות")


def test_maccabi_is_home_reads_the_title_order():
    assert maccabi_is_home("משחק:14-02-2004 מכבי תל אביב נגד הפועל תל אביב - ליגת העל")
    assert not maccabi_is_home("משחק:16-02-2009 הפועל תל אביב נגד מכבי תל אביב - גביע המדינה")


def test_maccabi_is_home_refuses_a_title_without_maccabi():
    with pytest.raises(ValueError, match="Neither side"):
        maccabi_is_home("משחק:16-02-2009 הפועל תל אביב נגד בני יהודה - גביע המדינה")


def test_maccabi_is_home_refuses_a_title_it_cannot_read():
    with pytest.raises(ValueError, match="Cannot read"):
        maccabi_is_home("משחק:מכבי תל אביב")


def test_home_win_matches_the_file_already_in_the_archive():
    """The archive holds exactly this name for the 3-0 home win of 14.2.2004."""
    name = backup_file_name(
        season="2003-04", competition="ליגת העל", stage="מחזור 20", opponent="הפועל תל אביב",
        maccabi_score=3, opponent_score=0, maccabi_home=True, video_type=FULL_MATCH, suffix=".mp4",
    )
    assert name == "עונת 2003-04 ליגת העל מחזור 20 מכבי תל אביב 0-3 הפועל תל אביב משחק מלא.mp4"


def test_away_game_puts_the_home_team_and_its_score_first():
    name = backup_file_name(
        season="2008-09", competition="גביע המדינה", stage="סיבוב ט'", opponent="הפועל תל אביב",
        maccabi_score=0, opponent_score=2, maccabi_home=False, video_type=HIGHLIGHTS, suffix=".MP4",
    )
    assert name == "עונת 2008-09 גביע המדינה סיבוב ט' הפועל תל אביב 0-2 מכבי תל אביב תקציר.mp4"


def test_quote_in_a_team_name_becomes_two_apostrophes():
    name = backup_file_name(
        season="1987-88", competition="ליגה לאומית", stage="מחזור 23", opponent='בני יהודה ת"א',
        maccabi_score=1, opponent_score=0, maccabi_home=True, video_type=HIGHLIGHTS, suffix=".mp4",
    )
    assert "בני יהודה ת''א" in name
    assert '"' not in name


def test_slash_in_a_stage_becomes_a_dash():
    name = backup_file_name(
        season="2014-15", competition="גביע הטוטו", stage="משחק דירוג 5/6", opponent="בני יהודה",
        maccabi_score=1, opponent_score=0, maccabi_home=True, video_type=HIGHLIGHTS, suffix=".mp4",
    )
    assert "משחק דירוג 5-6" in name


def test_other_forbidden_characters_are_refused():
    with pytest.raises(ValueError, match="cannot have"):
        backup_file_name(
            season="1987-88", competition="ליגה לאומית", stage="מחזור 1?", opponent="בני יהודה",
            maccabi_score=1, opponent_score=0, maccabi_home=True, video_type=HIGHLIGHTS, suffix=".mp4",
        )


@pytest.mark.parametrize(("wiki_stage", "folders"), [
    ("מחזור 20", ("מחזור 20",)),
    ("גמר", ("גמר",)),
    ("סיבוב ח'", ("סיבוב ח",)),
    ("שלב הבתים - מחזור 3", ("מחזור 3",)),
    ("רבע גמר - משחק 1", ("רבע גמר", "משחק 1")),
    ("משחק דירוג 5/6", ("משחק דירוג 5-6",)),
])
def test_stage_folders_match_the_archive(wiki_stage, folders):
    assert stage_folders(wiki_stage) == folders


def test_cup_round_folder_drops_the_geresh():
    folder = backup_folder(sport=FOOTBALL, season="2008-09", competition="גביע המדינה", stage="סיבוב ט'", video_type=HIGHLIGHTS)
    assert folder == SEASONS / "עונת 2008-09" / "גביע המדינה" / "סיבוב ט" / "תקציר"


def test_two_legged_tie_gets_a_leg_subfolder():
    folder = backup_folder(sport=FOOTBALL, season="2021-22", competition="גביע המדינה", stage="רבע גמר - משחק 1", video_type=FULL_MATCH)
    assert folder == SEASONS / "עונת 2021-22" / "גביע המדינה" / "רבע גמר" / "משחק 1" / "משחק מלא"


def test_copy_to_drive_removes_the_partial_file_when_the_copy_fails(tmp_path, monkeypatch):
    src = tmp_path / "src.mp4"
    src.write_bytes(b"video bytes")
    dest = tmp_path / "drive" / "game.mp4"

    def broken_copy(source, target):
        Path(target).write_bytes(b"half")
        raise KeyboardInterrupt

    monkeypatch.setattr("maccabipediabot.maintenance.videos.drive_backup.shutil.copyfile", broken_copy)
    with pytest.raises(KeyboardInterrupt):
        copy_to_drive(src, dest)
    assert not dest.exists()
    assert not dest.with_name("game.mp4.partial").exists()


def test_league_folder_keeps_its_old_name():
    folder = backup_folder(sport=FOOTBALL, season="2003-04", competition="ליגת העל", stage="מחזור 20", video_type=FULL_MATCH)
    assert folder == SEASONS / "עונת 2003-04" / "ליגה לאומית" / "מחזור 20" / "משחק מלא"


def test_cup_folder():
    folder = backup_folder(sport=FOOTBALL, season="1969-70", competition="גביע המדינה", stage="גמר", video_type=HIGHLIGHTS)
    assert folder == SEASONS / "עונת 1969-70" / "גביע המדינה" / "גמר" / "תקציר"


def test_european_competition_has_no_folder_rule():
    with pytest.raises(ValueError, match="--drive-dir"):
        backup_folder(sport=FOOTBALL, season="2018-19", competition="הליגה האירופית", stage="סיבוב שלישי", video_type=FULL_MATCH)


def test_is_inside_video_backup(tmp_path):
    inside = tmp_path / "מכביפדיה_ראשי" / "וידאו" / "כדורגל" / "a.mp4"
    outside = tmp_path / "downloads" / "a.mp4"
    assert is_inside_video_backup(inside, tmp_path)
    assert not is_inside_video_backup(outside, tmp_path)


def test_copy_to_drive_writes_the_file_and_leaves_no_partial(tmp_path):
    src = tmp_path / "src.mp4"
    src.write_bytes(b"video bytes")
    dest = tmp_path / "drive" / "season" / "game.mp4"
    assert copy_to_drive(src, dest) is True
    assert dest.read_bytes() == b"video bytes"
    assert not dest.with_name("game.mp4.partial").exists()


def test_copy_to_drive_skips_an_identical_file(tmp_path):
    src = tmp_path / "src.mp4"
    src.write_bytes(b"video bytes")
    dest = tmp_path / "game.mp4"
    dest.write_bytes(b"video bytes")
    assert copy_to_drive(src, dest) is False


def test_copy_to_drive_refuses_to_overwrite_a_different_file(tmp_path):
    src = tmp_path / "src.mp4"
    src.write_bytes(b"video bytes")
    dest = tmp_path / "game.mp4"
    dest.write_bytes(b"other bytes")
    with pytest.raises(FileExistsError):
        copy_to_drive(src, dest)
    assert dest.read_bytes() == b"other bytes"


def test_basketball_mirrors_the_football_tree_with_the_wiki_competition():
    folder = backup_folder(sport=BASKETBALL, season="2000-01", competition="סופרוליג",
                           stage="שלב ראשון - מחזור 12", video_type=FULL_MATCH)
    assert folder == Path("מכביפדיה_ראשי", "וידאו", "כדורסל", "עונות", "עונת 2000-01", "סופרוליג",
                          "שלב ראשון - מחזור 12", "משחק מלא")


def test_volleyball_folder():
    folder = backup_folder(sport=VOLLEYBALL, season="2010-11", competition="ליגת העל",
                           stage="מחזור 17", video_type=HIGHLIGHTS)
    assert folder == Path("מכביפדיה_ראשי", "וידאו", "כדורעף", "עונות", "עונת 2010-11", "ליגת העל",
                          "מחזור 17", "תקציר")


def test_maccabi_is_home_reads_basketball_and_volleyball_titles():
    assert maccabi_is_home("כדורסל:01-02-2001 מכבי תל אביב נגד אוסטנדה - סופרוליג")
    assert not maccabi_is_home("כדורעף:01-02-2011 הפועל מטה אשר נגד מכבי תל אביב - ליגת העל")


def test_football_stage_rules_do_not_touch_other_sports():
    folder = backup_folder(sport=BASKETBALL, season="2021-22", competition="יורוליג",
                           stage="שלב הבתים - מחזור 3", video_type=HIGHLIGHTS)
    assert folder.parent.name == "שלב הבתים - מחזור 3"
