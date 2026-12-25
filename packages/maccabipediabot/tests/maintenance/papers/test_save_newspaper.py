import sqlite3
from datetime import date

import pytest
from PIL import Image

from maccabipediabot.maintenance.papers import save_newspaper
from maccabipediabot.maintenance.papers.drive_link import drive_link
from maccabipediabot.maintenance.papers.newspaper_names import KNOWN_PAPERS, PAPERS
from maccabipediabot.maintenance.papers.save_newspaper import (
    SaveNewspaperError, archive_path, check_date, copy_checked, count_pages, file_kind, find_paper, main, plan,
)

DAVAR_DAY = date(1933, 11, 27)


@pytest.fixture
def archive(tmp_path, monkeypatch):
    folder = tmp_path / "ארכיון עיתונים"
    folder.mkdir()
    monkeypatch.setenv("MACCABIPEDIA_NEWSPAPER_ARCHIVE", str(folder))
    monkeypatch.setattr(save_newspaper, "drive_databases", lambda: [])
    return folder


@pytest.fixture
def downloads(tmp_path):
    folder = tmp_path / "Downloads"
    folder.mkdir()
    return folder


def scan(folder, name, color="white"):
    path = folder / name
    Image.new("RGB", (30, 40), color).save(path)
    return path


def issue(folder, name, pages=2):
    path = folder / name
    Image.init()  # a PDF is saved through the JPEG plugin
    first, *rest = [Image.new("RGB", (30, 40), "white") for _ in range(pages)]
    first.save(path, save_all=True, append_images=rest)
    return path


# One real path per naming form in the archive (read from its folders, 2026-12-22).
@pytest.mark.parametrize("paper, day, page, section, expected", [
    ("דבר", DAVAR_DAY, None, "", "ארכיון דבר/1933/11-27-1933_דבר.pdf"),
    ("חדשות הספורט", date(1970, 9, 2), None, "", "ארכיון חדשות הספורט/1970/09-02-1970.pdf"),
    ("ידיעות אחרונות", date(2000, 1, 6), 79, "", "ארכיון ידיעות אחרונות/עמודים בודדים/2000/2000-01-06_p79.pdf"),
    ("ידיעות אחרונות", date(1969, 1, 5), None, "", "ארכיון ידיעות אחרונות/עיתונים מלאים/1969/1969-01-05.pdf"),
    ("Thuner Tagblatt", date(1995, 8, 10), 13, "",
     "ארכיון עיתונות זרה/שווייץ/Thuner Tagblatt/1995/1995-08-10_p13.pdf"),
    ("Morgunblaðið", date(2017, 7, 14), 2, "sport",
     "ארכיון עיתונות זרה/איסלנד/Morgunblaðið/2017/2017-07-14_sport_p2.pdf"),
    ("Deli Hírlap", date(1939, 2, 3), None, "", "ארכיון עיתונות זרה/רומניה/Deli Hírlap/1939/1939-02-03.pdf"),
])
def test_path_matches_what_the_archive_already_has(archive, paper, day, page, section, expected):
    assert archive_path(archive, find_paper(paper), day, ".pdf", page, section) == archive / expected


def test_a_paper_is_listed_once():
    assert len(set(KNOWN_PAPERS)) == len(PAPERS)


def test_unknown_paper_and_a_paper_not_filed_by_date_are_refused():
    with pytest.raises(SaveNewspaperError, match="unknown paper"):
        find_paper("ידיעות אחרונת")
    with pytest.raises(SaveNewspaperError, match="issue number"):
        find_paper("פנדל")


def test_paper_name_typed_with_combining_accents_is_the_same_paper():
    assert find_paper("Ti\u0301minn").name == "Tíminn"


def test_impossible_dates_are_refused(tmp_path):
    today = date(2026, 12, 22)
    with pytest.raises(SaveNewspaperError, match="future"):
        check_date(tmp_path / "a.pdf", date(2027, 1, 1), today)
    with pytest.raises(SaveNewspaperError, match="before Maccabi"):
        check_date(tmp_path / "a.pdf", date(1033, 11, 27), today)
    for name in ("19331127_01.pdf", "TTB_1933-11-27_p1.pdf"):
        check_date(tmp_path / name, DAVAR_DAY, today)
        with pytest.raises(SaveNewspaperError, match="by its name"):
            check_date(tmp_path / name, date(1933, 11, 28), today)
    check_date(tmp_path / "19339999_01.pdf", DAVAR_DAY, today)


def test_error_page_and_cut_downloads_are_refused(downloads):
    page = downloads / "page.pdf"
    page.write_text("<html>captcha</html>")
    with pytest.raises(SaveNewspaperError, match="not an image or a PDF"):
        file_kind(page)
    whole = issue(downloads, "whole.pdf")
    cut = downloads / "cut.pdf"
    cut.write_bytes(whole.read_bytes()[:-60])
    with pytest.raises(SaveNewspaperError, match="cut"):
        count_pages(cut, ".pdf")
    photo = Image.effect_noise((200, 200), 50)
    photo.save(downloads / "photo.jpg")
    cut_photo = downloads / "cut.jpg"
    cut_photo.write_bytes((downloads / "photo.jpg").read_bytes()[:4000])
    with pytest.raises(SaveNewspaperError, match="does not open"):
        count_pages(cut_photo, ".jpg")


def test_dry_run_copies_nothing_and_prints_no_path(archive, downloads, capsys):
    source = issue(downloads, "19331127_01.pdf")
    assert main([str(source), "--paper", "דבר", "--publish-date", "27-11-1933"]) == 0
    out, err = capsys.readouterr()
    assert out == "" and "would save" in err
    assert list(archive.iterdir()) == []


def test_apply_saves_then_the_same_file_is_already_there(archive, downloads, capsys):
    source = issue(downloads, "19331127_01.pdf")
    command = [str(source), "--paper", "דבר", "--publish-date", "27-11-1933", "--apply"]
    saved = archive / "ארכיון דבר/1933/11-27-1933_דבר.pdf"
    assert main(command) == 0
    assert capsys.readouterr().out == f"{saved}\n"
    assert saved.read_bytes() == source.read_bytes()
    assert main(command) == 0
    out, err = capsys.readouterr()
    assert out == f"{saved}\n" and "already there" in err
    assert list(saved.parent.iterdir()) == [saved]


def test_same_page_under_another_name_is_already_there(archive, downloads):
    paper, day = find_paper("ידיעות אחרונות"), date(1985, 1, 17)
    source = scan(downloads, "a.jpg")
    old = archive_path(archive, paper, day, ".jpg", 1).with_name("1985-01-17_p1 (1).jpg")
    old.parent.mkdir(parents=True)
    old.write_bytes(source.read_bytes())
    [placement] = plan(archive, paper, day, [source], [1])
    assert placement.already_there and placement.target == old
    assert "check the page number" in placement.note


def test_same_file_under_another_date_is_refused(archive, downloads):
    paper, source = find_paper("הארץ"), issue(downloads, "a.pdf")
    copy_checked(source, archive_path(archive, paper, date(1933, 11, 20), ".pdf"))
    with pytest.raises(SaveNewspaperError, match="another date"):
        plan(archive, paper, date(1933, 11, 21), [source], None)


def test_a_different_file_with_the_name_is_never_overwritten(archive, downloads, capsys):
    paper, day = find_paper("Trouw"), date(1977, 7, 11)
    old = archive_path(archive, paper, day, ".jpg", 7)
    copy_checked(scan(downloads, "old.jpg"), old)
    before = old.read_bytes()
    for name in ("new.jpg", "new.png"):  # another format of the page is the same page
        source = scan(downloads, name, "black")
        assert main([str(source), "--paper", "Trouw", "--publish-date", "11-07-1977", "--page", "7", "--apply"]) == 1
        out, err = capsys.readouterr()
        assert out == "" and "different file" in err
    assert old.read_bytes() == before and list(old.parent.iterdir()) == [old]


def test_copy_that_does_not_match_is_removed(archive, downloads, monkeypatch):
    source, target = scan(downloads, "a.jpg"), archive / "x" / "a.jpg"
    monkeypatch.setattr(save_newspaper.shutil, "copyfileobj", lambda original, output: output.write(b"half"))
    with pytest.raises(SaveNewspaperError, match="did not match"):
        copy_checked(source, target)
    assert not target.exists()


def test_copy_refuses_a_file_that_appeared_meanwhile(archive, downloads):
    target = archive / "a.jpg"
    target.write_bytes(b"another session's")
    with pytest.raises(SaveNewspaperError, match="someone else"):
        copy_checked(scan(downloads, "a.jpg"), target)
    assert target.read_bytes() == b"another session's"


def test_page_number_must_fit_the_file(archive, downloads):
    paper, day = find_paper("דבר"), DAVAR_DAY
    with pytest.raises(SaveNewspaperError, match="2 pages"):
        plan(archive, paper, day, [issue(downloads, "issue.pdf")], [1])
    page = scan(downloads, "page.jpg")
    with pytest.raises(SaveNewspaperError, match="single page"):
        plan(archive, paper, day, [page], None)
    [placement] = plan(archive, paper, day, [page], None, whole_issue=True)
    assert placement.target.name == "11-27-1933_דבר.jpg"


def test_page_with_no_number_does_not_take_the_issues_place(archive, downloads):
    page, whole = scan(downloads, "page.jpg"), issue(downloads, "issue.pdf")
    day = ["--paper", "ידיעות אחרונות", "--publish-date", "11-07-1977", "--apply"]
    assert main([str(page), *day, "--no-page-number"]) == 0
    assert (archive / "ארכיון ידיעות אחרונות/עמודים בודדים/1977/1977-07-11_p0.jpg").is_file()
    assert main([str(whole), *day]) == 0


def test_same_file_under_another_paper_is_refused(archive, downloads, capsys):
    source = issue(downloads, "19331120_01.pdf")
    day = ["--publish-date", "20-11-1933", "--apply"]
    assert main([str(source), "--paper", "הארץ", *day]) == 0
    assert main([str(source), "--paper", "דבר", *day]) == 1
    assert "as הארץ, not דבר" in capsys.readouterr().err


def test_collectors_copy_is_found(archive, downloads):
    paper, day = find_paper("דבר"), date(1967, 8, 8)
    source, other = issue(downloads, "a.pdf"), issue(downloads, "b.pdf", pages=3)
    old = archive / "ארכיון סייר לדוגמה/דבר/1967/1967-08-08.pdf"
    copy_checked(source, old)
    [same] = plan(archive, paper, day, [source], None)
    assert same.already_there and same.target == old
    [new] = plan(archive, paper, day, [other], None)
    assert not new.already_there and str(old) in new.note


def test_page_downloaded_twice_is_not_two_pages(archive, downloads):
    files = [scan(downloads, "x.jpg"), scan(downloads, "x (1).jpg")]
    with pytest.raises(SaveNewspaperError, match="the same file"):
        plan(archive, find_paper("Trouw"), date(1977, 7, 11), files, [7, 8])


def test_cut_copy_of_a_killed_save_is_named_as_one(archive, downloads):
    source = issue(downloads, "a.pdf")
    target = archive_path(archive, find_paper("דבר"), DAVAR_DAY, ".pdf")
    target.parent.mkdir(parents=True)
    target.write_bytes(source.read_bytes()[:300])
    with pytest.raises(SaveNewspaperError, match="first part of this same file"):
        plan(archive, find_paper("דבר"), DAVAR_DAY, [source], None)
    assert target.stat().st_size == 300


def test_failure_midway_still_reports_what_was_saved(archive, downloads, monkeypatch, capsys):
    files = [str(scan(downloads, "a.jpg")), str(scan(downloads, "b.jpg", "black"))]
    reported = []
    monkeypatch.setattr(save_newspaper, "report_drive_links", lambda _archive, paths, _wait: reported.extend(paths))

    def copy_first_only(source, target):
        if source.name == "b.jpg":
            raise OSError("disk full")
        copy_checked(source, target)
    monkeypatch.setattr(save_newspaper, "copy_checked", copy_first_only)
    assert main([*files, "--paper", "Trouw", "--publish-date", "11-07-1977", "--page", "7", "8", "--apply"]) == 1
    out, err = capsys.readouterr()
    assert out == f"{reported[0]}\n" and len(reported) == 1 and "disk full" in err


def test_one_bad_file_stops_the_whole_batch(archive, downloads, capsys):
    good, bad = scan(downloads, "p1.jpg"), downloads / "p2.jpg"
    bad.write_text("<html>")
    assert main([str(good), str(bad), "--paper", "Trouw", "--publish-date", "11-07-1977",
                 "--page", "1", "2", "--apply"]) == 1
    assert capsys.readouterr().out == "" and list(archive.iterdir()) == []


def test_two_files_for_one_name_are_refused(archive, downloads):
    files = [scan(downloads, "a.jpg"), scan(downloads, "b.png", "black")]
    with pytest.raises(SaveNewspaperError, match="same name"):
        plan(archive, find_paper("Trouw"), date(1977, 7, 11), files, [7, 7])


def test_archive_not_mounted_is_refused(downloads, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("MACCABIPEDIA_NEWSPAPER_ARCHIVE", str(tmp_path / "gone"))
    source = issue(downloads, "a.pdf")
    assert main([str(source), "--paper", "דבר", "--publish-date", "27-11-1933", "--apply"]) == 1
    assert "mounted" in capsys.readouterr().err


def test_drive_link_needs_the_same_folders_and_a_real_id(tmp_path):
    database = tmp_path / "metadata_sqlite_db"
    connection = sqlite3.connect(database)
    connection.executescript("""
        CREATE TABLE items (id TEXT, stable_id INTEGER, local_title TEXT, trashed INTEGER);
        CREATE TABLE stable_parents (item_stable_id INTEGER, parent_stable_id INTEGER);
        INSERT INTO items VALUES ('F1', 1, 'Trouw', 0), ('F2', 2, 'Die Tat', 0),
            ('PAGE1', 3, '1977.pdf', 0), ('PAGE2', 4, '1977.pdf', 0), (NULL, 5, 'new.pdf', 0);
        INSERT INTO stable_parents VALUES (3, 1), (4, 2), (5, 1);
    """)
    connection.commit()
    connection.close()
    folder = tmp_path / "Die Tat"
    assert drive_link(folder / "1977.pdf", 1, [database]) == "https://drive.google.com/file/d/PAGE2/view"
    assert drive_link(tmp_path / "Trouw" / "new.pdf", 1, [database]) is None
    assert drive_link(tmp_path / "Other" / "1977.pdf", 1, [database]) is None
    database.write_bytes(b"torn copy " * 1000)
    assert drive_link(folder / "1977.pdf", 1, [database]) is None


@pytest.mark.parametrize(("name", "country"), [
    ("l'Unità", "איטליה"), ("The Glasgow Herald", "סקוטלנד"), ("Milliyet", "טורקיה"),
])
def test_opponent_papers_file_under_their_country(tmp_path, name, country):
    paper = next(p for p in PAPERS if p.name == name)
    assert save_newspaper.paper_folder(tmp_path, paper) == tmp_path / "ארכיון עיתונות זרה" / country / name
