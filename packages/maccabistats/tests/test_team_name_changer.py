import datetime
from types import SimpleNamespace

import pytest

from maccabistats.parse.teams_names_changer import teams_names_changer


def _game(year):
    return SimpleNamespace(date=datetime.datetime(year, 2, 9))


@pytest.mark.parametrize("source_name", ["הפועל קרית שמונה", "הפועל קריית שמונה"])
@pytest.mark.parametrize("year, expected", [
    (1975, "הפועל קרית שמונה"),
    (1999, "הפועל קרית שמונה"),
    (2000, "עירוני קריית שמונה"),
    (2025, "עירוני קריית שמונה"),
])
def test_kiryat_shmona_is_hapoel_before_the_2000_merger_and_ironi_after(source_name, year, expected):
    assert teams_names_changer[source_name].change_name(_game(year)) == expected


def test_kiryat_shmona_games_group_under_the_current_club_name():
    assert teams_names_changer["הפועל קרית שמונה"].current_name == "עירוני קריית שמונה"
    assert teams_names_changer["עירוני קרית שמונה"].change_name(_game(2016)) == "עירוני קריית שמונה"
