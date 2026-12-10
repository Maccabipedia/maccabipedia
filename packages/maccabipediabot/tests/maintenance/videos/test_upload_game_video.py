from pathlib import Path

import pytest

from maccabipediabot.maintenance.videos.upload_game_video import (
    GameMetadata,
    sport_label,
    sport_of,
    wiki_field_for,
    drive_destination,
    parse_game_metadata,
    wiki_page_url,
)
from maccabipediabot.maintenance.videos.sport_templates import BASKETBALL, FOOTBALL, VOLLEYBALL
from maccabipediabot.maintenance.videos.youtube.title import (
    FULL_MATCH,
    HIGHLIGHTS,
    format_video_title,
    season_playlist_title,
)


def _game_page_wikitext(**overrides: str) -> str:
    fields = {
        "עונה": "2018/19",
        "מפעל": "הליגה האירופית",
        "שלב במפעל": "סיבוב שלישי - משחק 2",
        "שם יריבה": "פיוניק",
        "תוצאת משחק מכבי": "2",
        "תוצאת משחק יריבה": "1",
    }
    fields.update(overrides)
    lines = "\n".join(f"|{k}={v}" for k, v in fields.items())
    return "{{קטלוג משחקים\n" + lines + "\n}}"


def test_parse_game_metadata_reads_all_fields_and_normalizes_season():
    result = parse_game_metadata(_game_page_wikitext(), page_title_hint="test")
    assert result == GameMetadata(
        season="2018-19",
        competition="הליגה האירופית",
        stage="סיבוב שלישי - משחק 2",
        opponent="פיוניק",
        maccabi_score=2,
        opponent_score=1,
    )


def test_parse_game_metadata_normalizes_season_with_dash_already():
    result = parse_game_metadata(_game_page_wikitext(**{"עונה": "2008-09"}), page_title_hint="test")
    assert result.season == "2008-09"


def test_parse_game_metadata_raises_when_template_missing():
    with pytest.raises(LookupError, match="Template"):
        parse_game_metadata("just some text with no template", page_title_hint="test")


def test_parse_game_metadata_raises_on_missing_required_field():
    wikitext = "{{קטלוג משחקים\n|עונה=2018/19\n|מפעל=הליגה האירופית\n}}"
    with pytest.raises(LookupError, match="שלב במפעל"):
        parse_game_metadata(wikitext, page_title_hint="test")


def test_parse_game_metadata_raises_on_empty_required_field():
    with pytest.raises(LookupError, match="שלב במפעל"):
        parse_game_metadata(_game_page_wikitext(**{"שלב במפעל": ""}), page_title_hint="test")


def test_parse_game_metadata_handles_whitespace_around_values():
    wikitext = _game_page_wikitext(**{"שם יריבה": "  פיוניק  "})
    assert parse_game_metadata(wikitext, page_title_hint="test").opponent == "פיוניק"


def test_wiki_page_url_encodes_hebrew_characters():
    title = "משחק:16-02-2009 הפועל תל אביב נגד מכבי תל אביב - גביע המדינה"
    url = wiki_page_url(title)
    assert url.startswith("https://www.maccabipedia.co.il/")
    assert all(ord(c) < 128 for c in url)
    assert "%D7%9E%D7%A9%D7%97%D7%A7" in url
    assert ":" in url


def test_wiki_page_url_preserves_colon_namespace_separator():
    assert wiki_page_url("משחק:foo") == "https://www.maccabipedia.co.il/" + "%D7%9E%D7%A9%D7%97%D7%A7" + ":foo"


@pytest.mark.parametrize("sport", [FOOTBALL, BASKETBALL, VOLLEYBALL])
def test_wiki_field_for_every_sport_and_slot(sport):
    assert wiki_field_for(sport, FULL_MATCH, 1) == "משחק מלא"
    assert wiki_field_for(sport, FULL_MATCH, 2) == "משחק מלא2"
    assert wiki_field_for(sport, HIGHLIGHTS, 1) == "תקציר וידאו"
    assert wiki_field_for(sport, HIGHLIGHTS, 2) == "תקציר וידאו2"


def test_wiki_field_for_rejects_a_third_slot():
    with pytest.raises(ValueError, match="slot"):
        wiki_field_for(FOOTBALL, HIGHLIGHTS, 3)


@pytest.mark.parametrize(("title", "sport"), [
    ("משחק:07-10-1970 מכבי תל אביב נגד מכבי נתניה - גביע המדינה", FOOTBALL),
    ("כדורסל:01-02-2001 מכבי תל אביב נגד אוסטנדה - סופרוליג", BASKETBALL),
    ("כדורעף:01-02-2011 הפועל מטה אשר נגד מכבי תל אביב - ליגת העל", VOLLEYBALL),
])
def test_sport_of_reads_the_page_prefix(title, sport):
    assert sport_of(title) is sport


def test_sport_of_refuses_a_page_that_is_not_a_game():
    with pytest.raises(ValueError, match="not a game page"):
        sport_of("מכבי תל אביב")


def test_football_keeps_its_titles_and_playlists_without_a_sport_word():
    assert sport_label(FOOTBALL) == ""
    assert season_playlist_title("1969-70", sport_label(FOOTBALL)) == "מכביפדיה | עונת 1969/70"


def test_other_sports_add_the_sport_to_title_and_playlist():
    title = format_video_title(
        season="2000-01", competition="סופרוליג", round_name="שלב ראשון - מחזור 12",
        maccabi_score=96, opponent="אוסטנדה", opponent_score=79, video_type=FULL_MATCH,
        sport_label=sport_label(BASKETBALL),
    )
    assert title == "עונת 2000-01 כדורסל סופרוליג שלב ראשון - מחזור 12 מכבי תל אביב - אוסטנדה (79-96) משחק מלא"
    assert season_playlist_title("2010-11", sport_label(VOLLEYBALL)) == "מכביפדיה כדורעף | עונת 2010/11"


def test_parse_game_metadata_reads_a_volleyball_page():
    wikitext = (
        "{{משחק כדורעף\n|עונה=2010/11\n|מפעל=ליגת העל\n|שלב במפעל=מחזור 17\n"
        "|שם יריבה=הפועל מטה אשר\n|תוצאת משחק מכבי=3\n|תוצאת משחק יריבה=2\n}}"
    )
    result = parse_game_metadata(wikitext, "test", VOLLEYBALL.template_name)
    assert (result.season, result.opponent, result.maccabi_score) == ("2010-11", "הפועל מטה אשר", 3)


def _1970_final() -> GameMetadata:
    return GameMetadata(season="1969-70", competition="גביע המדינה", stage="גמר",
                        opponent="מכבי נתניה", maccabi_score=2, opponent_score=1)


def test_drive_destination_refuses_a_drive_dir_outside_the_video_tree(tmp_path):
    with pytest.raises(ValueError, match="not inside"):
        drive_destination(
            video_path=tmp_path / "v.mp4",
            wiki_page_title="משחק:07-10-1970 מכבי תל אביב נגד מכבי נתניה - גביע המדינה",
            sport=FOOTBALL, metadata=_1970_final(), video_type=FULL_MATCH, drive_root=tmp_path / "drive",
            drive_dir=Path("relative/folder"),
        )


def test_drive_destination_builds_the_conventional_path(tmp_path):
    dest = drive_destination(
        video_path=tmp_path / "v.mp4",
        wiki_page_title="משחק:07-10-1970 מכבי תל אביב נגד מכבי נתניה - גביע המדינה",
        sport=FOOTBALL, metadata=_1970_final(), video_type=FULL_MATCH, drive_root=tmp_path, drive_dir=None,
    )
    assert dest.name == "עונת 1969-70 גביע המדינה גמר מכבי תל אביב 1-2 מכבי נתניה משחק מלא.mp4"
    assert dest.parent.name == "משחק מלא"
