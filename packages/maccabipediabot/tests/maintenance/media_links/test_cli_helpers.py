from datetime import date

import pytest

from maccabipediabot.maintenance.media_links.find_broken_media_links import render_report, should_report
from maccabipediabot.maintenance.media_links.move_game_page import Move, date_changes, parse_moves
from maccabipediabot.maintenance.media_links.retag_moved_media import select

OLD = "משחק:30-08-1980 מכבי תל אביב נגד בני יהודה - ידידות"
NEW = "משחק:30-08-1980 מכבי תל אביב נגד בני יהודה - גביע לייבו"


def test_parse_moves():
    text = f"{OLD}\t{NEW}\tשם המפעל בכותרת תואם לשדה המפעל\n\n"
    assert parse_moves(text) == [Move(OLD, NEW, "שם המפעל בכותרת תואם לשדה המפעל")]


@pytest.mark.parametrize("line", [
    f"{OLD}\t{NEW}",  # no reason
    f"{OLD}\t\tסיבה",  # empty new title
    f"{OLD}\tכדורסל:30-08-1980 מכבי תל אביב נגד בני יהודה - גביע לייבו\tסיבה",  # other sport
    f"{OLD}\tמשחק: 30-08-1980 מכבי תל אביב נגד בני יהודה - גביע לייבו\tסיבה",  # spaced prefix
    f"{OLD}\tבני יהודה\tסיבה",  # not a game title
    f"{OLD}\t{OLD}\tסיבה",  # same title
])
def test_parse_moves_refuses(line):
    with pytest.raises(ValueError):
        parse_moves(line)


def test_date_changes():
    assert not date_changes(Move(OLD, NEW, "x"))
    assert date_changes(Move("משחק:27-10-1949 מכבי תל אביב נגד הפועל תל אביב - ליגה א",
                             "משחק:29-10-1949 מכבי תל אביב נגד הפועל תל אביב - ליגה א", "x"))


def _finding(file, auto, target=NEW, reason="moved page, same teams, date agrees"):
    return {"file": file, "raw": OLD, "title": OLD, "target": target, "auto": auto, "reason": reason,
            "param": "שיוך משחק", "kind": "redirect", "severity": "gallery broken"}


def test_select_honours_guard_skip_and_chosen():
    findings = [_finding("קובץ:a.jpg", True), _finding("קובץ:b.jpg", False), _finding("קובץ:c.jpg", False),
                _finding("קובץ:d.jpg", False, target=None), _finding("קובץ:e.jpg", True)]
    todo, left = select(findings, chosen={"קובץ:c.jpg", "קובץ:d.jpg"}, skip={"קובץ:e.jpg"})
    assert [f["file"] for f in todo] == ["קובץ:a.jpg", "קובץ:c.jpg"]
    assert [f["file"] for f in left] == ["קובץ:b.jpg", "קובץ:d.jpg"]  # d has no target to point at


def test_should_report():
    a, b = _finding("קובץ:a.jpg", True), _finding("קובץ:b.jpg", False)
    monday, sunday = date(2026, 12, 7), date(2026, 12, 13)
    assert should_report([a], None, monday)
    assert not should_report([], None, monday)
    assert should_report([a, b], [a], monday)  # changed
    assert not should_report([a], [a], monday)  # unchanged
    assert should_report([a], [a], sunday)  # weekly reminder
    assert not should_report([], [], sunday)


def test_render_report_marks_new_rows():
    a, b = _finding("קובץ:a.jpg", True), _finding("קובץ:b.jpg", False, reason="the teams differ")
    report = render_report([a, b], [a])
    assert "Media tags that miss their game page: 2 (1 new since the last run)" in report
    assert "Fixable by the bot: 1" in report
    assert "1 x the teams differ" in report
    assert "[new] קובץ:b.jpg" in report
    assert "[new] קובץ:a.jpg" not in report
