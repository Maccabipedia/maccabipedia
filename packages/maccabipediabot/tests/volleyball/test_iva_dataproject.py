from datetime import datetime

import pytest

from maccabipediabot.volleyball.iva_dataproject import (
    is_maccabi_tel_aviv, parse_competition_matches, parse_match_statistics)
from .iva_pages import list_block, match_page, player_row, team_section

REHOVOT, MACCABI = "Maccabi SVA Rehovot", "Maccabi Yeadim Tel Aviv"


def _rehovot_game(**overrides) -> str:
    sections = (
        team_section("Home", 0, REHOVOT, "MARSHANSKI Omer", [
            player_row(2, "FRANÇA Gabriel", ["1", "6", "1", "6"], "16")]) +
        team_section("Guest", 0, MACCABI, "GALILI Gal", [
            player_row(1, "BEHAR Daniel", ["", "", "", ""], "-"),
            player_row(4, "FERREIRA DO NASCIMENTO Leonardo", ["4", "4", "4", "6"], "24"),
            player_row(13, "ROITMAN Omri (L)", ["*", "*", "", "*"], "-")]) +
        # Per-set sections repeat the teams with other numbers; they must not leak in
        team_section("Home", 1, REHOVOT, "MARSHANSKI Omer", [player_row(2, "FRANÇA Gabriel", ["1"], "3")]) +
        team_section("Guest", 1, MACCABI, "GALILI Gal", [player_row(4, "FERREIRA DO NASCIMENTO Leonardo", ["4"], "7")])
    )
    args = dict(home=REHOVOT, guest=MACCABI, sets="25/27 21/25 25/18 13/25",
                referees="BUSCEMI Luciano - KATZ Dan", sections=sections)
    args.update(overrides)
    return match_page(**args)


def test_match_reads_sets_referees_and_coaches():
    match = parse_match_statistics(_rehovot_game(spectators=63))

    assert match.set_scores == [(25, 27), (21, 25), (25, 18), (13, 25)]
    assert match.referees == ["BUSCEMI Luciano", "KATZ Dan"]
    assert match.spectators == 63
    assert (match.home.team, match.home.coach) == (REHOVOT, "MARSHANSKI Omer")
    assert (match.guest.team, match.guest.coach) == (MACCABI, "GALILI Gal")


def test_match_reads_only_the_whole_match_box_score():
    match = parse_match_statistics(_rehovot_game())

    assert [(p.number, p.name, p.points) for p in match.guest.players] == [
        (1, "BEHAR Daniel", None),
        (4, "FERREIRA DO NASCIMENTO Leonardo", 24),
        (13, "ROITMAN Omri", None),
    ]
    assert [(p.number, p.points) for p in match.home.players] == [(2, 16)]


def test_player_played_when_on_court_in_any_set_and_libero_marker_is_removed():
    behar, leo, roitman = parse_match_statistics(_rehovot_game()).guest.players

    assert not behar.played
    assert leo.played and not leo.is_libero
    assert roitman.played and roitman.is_libero and roitman.name == "ROITMAN Omri"


def test_match_without_box_score_still_has_sets_and_teams():
    match = parse_match_statistics(_rehovot_game(sections=""))

    assert not match.has_box_score
    assert (match.home.team, match.guest.team) == (REHOVOT, MACCABI)
    assert match.set_scores == [(25, 27), (21, 25), (25, 18), (13, 25)]
    assert match.spectators is None


def test_match_without_sets_is_refused():
    page = _rehovot_game().replace('id="Content_Main_LB_SetsPartials"', 'id="something_else"')
    with pytest.raises(ValueError, match="set scores"):
        parse_match_statistics(page)


def test_competition_list_reads_each_match():
    html = "<html><body>" + list_block(0, 0, 4110, "13/10/2026 - 19:00", MACCABI, "Hapoel Hussam Nazareth",
                                       "3", "0", "Hadar Yosef") + \
           list_block(8, 2, 4209, "08/12/2026 - 19:00", MACCABI, "Hapoel Ariot Jerusalem", "0", "0", "Hadar Yosef") + \
           "</body></html>"

    played, future = parse_competition_matches(html)

    assert (played.match_id, played.date, played.home_team, played.guest_team) == (
        4110, datetime(2026, 10, 13, 19, 0), MACCABI, "Hapoel Hussam Nazareth")
    assert (played.home_sets, played.guest_sets, played.venue) == (3, 0, "Hadar Yosef")
    assert played.is_played
    assert future.match_id == 4209 and not future.is_played
    assert played.statistics_url(50, 60).endswith("MatchStatistics.aspx?mID=4110&ID=50&PID=60&type=LegList")


@pytest.mark.parametrize("name, expected", [
    ("Maccabi Yeadim Tel Aviv", True),
    ("Maccabi Tel Aviv", True),
    ("Hapoel Tel Aviv", False),
    ("Maccabi SVA Rehovot", False),
])
def test_is_maccabi_tel_aviv(name, expected):
    assert is_maccabi_tel_aviv(name) is expected
