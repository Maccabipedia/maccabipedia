"""From an IVA match to the wiki page text: names, player entries, orientation, the page layout."""
from datetime import datetime

import pytest

from maccabipediabot.volleyball.gamesbot_volleyball import build_page_text
from maccabipediabot.volleyball.iva_dataproject import IvaMatch, IvaMatchSummary, IvaPlayer, IvaTeamBox
from maccabipediabot.volleyball.iva_names import NameTranslator, english_given_name_first, load_names, save_names
from maccabipediabot.volleyball.upload_volleyball_games_from_iva_site import apply_iva_match, format_player_entry
from maccabipediabot.volleyball.volleyball_game import VolleyballGame

NAMES = {"players": {"BEHAR Daniel": "דניאל בהר", "SOKOLOV Genadi": "גנדי סוקולוב"},
         "coaches": {"GALILI Gal": "גל גלילי"},
         "referees": {"BUSCEMI Luciano": "לוסיאנו בושמי", "KATZ Dan": "דן כץ"}}


def _player(number, name, played, points=None, libero=False):
    return IvaPlayer(number=number, name=name, is_libero=libero, played=played, points=points)


def _away_win_at_rehovot():
    summary = IvaMatchSummary(match_id=4166, date=datetime(2026, 12, 1, 20, 0), home_team="Maccabi SVA Rehovot",
                              guest_team="Maccabi Yeadim Tel Aviv", home_sets=1, guest_sets=3, venue="Begin Rehovot")
    match = IvaMatch(
        home=IvaTeamBox("Maccabi SVA Rehovot", "MARSHANSKI Omer", [_player(2, "FRANÇA Gabriel", True, 16)]),
        guest=IvaTeamBox("Maccabi Yeadim Tel Aviv", "GALILI Gal", [
            _player(1, "BEHAR Daniel", False), _player(18, "SOKOLOV Genadi", True, 12)]),
        set_scores=[(25, 27), (21, 25), (25, 18), (13, 25)],
        referees=["BUSCEMI Luciano", "KATZ Dan"], spectators=120)
    game = VolleyballGame(date=summary.date, fixture="מחזור 9", opponent="מכבי רחובות", home_game=False,
                          competition="ליגת העל", season="2026/27", stadium="אולם בגין רחובות",
                          maccabi_result="3", opponent_result="1")
    return game, summary, match


@pytest.mark.parametrize("iva, english", [
    ("DE CARVALHO Gabriel", "Gabriel De Carvalho"),
    ("HAR-NOY Maor", "Maor Har-Noy"),
    ("FRANÇA Gabriel", "Gabriel França"),
    ("Madonna", "Madonna"),
])
def test_english_given_name_first(iva, english):
    assert english_given_name_first(iva) == english


def test_unknown_names_are_written_in_english_and_reported():
    translator = NameTranslator(NAMES)

    assert translator.translate("players", "BEHAR Daniel") == "דניאל בהר"
    assert translator.translate("players", "KOTAS Roi") == "Roi Kotas"
    assert translator.unknown["players"] == {"KOTAS Roi"}


@pytest.mark.parametrize("player, entry", [
    (_player(18, "SOKOLOV Genadi", True, 12), "גנדי סוקולוב::18::12"),
    (_player(13, "SOKOLOV Genadi", True, None), "גנדי סוקולוב::13::ללא-נקודות"),
    (_player(13, "SOKOLOV Genadi", True, 0), "גנדי סוקולוב::13::ללא-נקודות"),
    (_player(1, "BEHAR Daniel", False), "דניאל בהר::1::ללא-נקודות::לא-שיחק"),
])
def test_player_entry_follows_the_wiki_format(player, entry):
    assert format_player_entry(player, NameTranslator(NAMES)) == entry


def test_away_game_turns_sets_and_boxes_to_maccabi_first():
    game, summary, match = _away_win_at_rehovot()

    apply_iva_match(game, summary, match, NameTranslator(NAMES))

    assert game.set_scores == [(27, 25), (25, 21), (18, 25), (25, 13)]
    assert game.maccabi_players == ["דניאל בהר::1::ללא-נקודות::לא-שיחק", "גנדי סוקולוב::18::12"]
    assert game.opponent_players == ["Gabriel França::2::16"]
    assert (game.maccabi_coach, game.opponent_coach) == ("גל גלילי", "Omer Marshanski")
    assert (game.referee, game.referee_helpers, game.crowd) == ("לוסיאנו בושמי", "דן כץ", 120)


def test_box_score_that_disagrees_with_the_result_is_refused():
    game, summary, match = _away_win_at_rehovot()
    game.maccabi_result, game.opponent_result = "3", "0"

    with pytest.raises(RuntimeError, match="3-1"):
        apply_iva_match(game, summary, match, NameTranslator(NAMES))


def test_page_text_has_sets_and_player_lists_on_their_own_lines():
    game, summary, match = _away_win_at_rehovot()
    apply_iva_match(game, summary, match, NameTranslator(NAMES))

    text = build_page_text(game)

    assert "|מערכה1 מכבי=27\n|מערכה1 יריבה=25\n" in text
    assert "|מערכה5 מכבי=\n|מערכה5 יריבה=\n" in text
    assert "|כמות קהל=120\n" in text
    assert ("|שחקנים מכבי=\nדניאל בהר::1::ללא-נקודות::לא-שיחק\n,גנדי סוקולוב::18::12\n"
            "|שחקנים יריבה=\nGabriel França::2::16\n}}") in text


def test_game_without_box_score_keeps_empty_fields():
    game, _, _ = _away_win_at_rehovot()

    text = build_page_text(game)

    assert "|שחקנים מכבי=\n|שחקנים יריבה=\n}}" in text
    assert "|מאמן מכבי=\n" in text and "|מערכה1 מכבי=\n" in text


def test_names_file_round_trips(tmp_path):
    path = tmp_path / "names.json"
    save_names(NAMES, path)

    assert load_names(path) == NAMES
    assert "דניאל בהר" in path.read_text(encoding="utf-8")  # Hebrew kept readable, not \u-escaped
