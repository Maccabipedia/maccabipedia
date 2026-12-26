import sqlite3

import pytest

from maccabipediabot.maintenance.papers import drive_link as drive_link_module
from maccabipediabot.maintenance.papers.drive_link import drive_links, main


def test_link_needs_the_same_folders_and_a_real_id(tmp_path):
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
    assert drive_links([folder / "1977.pdf"], tmp_path, [database]) == {folder / "1977.pdf": "https://drive.google.com/file/d/PAGE2/view"}
    assert drive_links([tmp_path / "Trouw" / "new.pdf"], tmp_path, [database]) == {}
    assert drive_links([tmp_path / "Other" / "1977.pdf"], tmp_path, [database]) == {}
    database.write_bytes(b"torn copy " * 1000)
    assert drive_links([folder / "1977.pdf"], tmp_path, [database]) == {}


@pytest.fixture
def drive(tmp_path, monkeypatch):
    """A Drive holding ספרים/ (with synced.pdf and new.pdf, only the first one uploaded)."""
    root = tmp_path / "drive"
    (root / "ספרים").mkdir(parents=True)
    for name in ("synced.pdf", "new.pdf"):
        (root / "ספרים" / name).touch()
    database = tmp_path / "metadata_sqlite_db"
    connection = sqlite3.connect(database)
    connection.executescript("""
        CREATE TABLE items (id TEXT, stable_id INTEGER, local_title TEXT, trashed INTEGER);
        CREATE TABLE stable_parents (item_stable_id INTEGER, parent_stable_id INTEGER);
        INSERT INTO items VALUES ('FOLDER', 1, 'ספרים', 0), ('FILE', 2, 'synced.pdf', 0), ('local-3', 3, 'new.pdf', 0);
        INSERT INTO stable_parents VALUES (2, 1), (3, 1);
    """)
    connection.commit()
    connection.close()
    monkeypatch.setenv("MACCABIPEDIA_GOOGLE_DRIVE_ROOT", str(root))
    monkeypatch.setattr(drive_link_module, "drive_databases", lambda: [database])
    return root


def test_the_second_database_is_asked_only_for_what_the_first_lacks(drive, tmp_path, monkeypatch):
    asked = []

    def ids(database, titles_by_path):
        asked.append((database.name, sorted(path.name for path in titles_by_path)))
        return {path: "ID" for path in titles_by_path if database.name == "mirror" or path.name == "synced.pdf"}

    monkeypatch.setattr(drive_link_module, "_find_ids_in_copy", ids)
    synced, new = drive / "ספרים" / "synced.pdf", drive / "ספרים" / "new.pdf"
    databases = [tmp_path / "cache", tmp_path / "mirror"]
    assert set(drive_links([synced, new], drive, databases)) == {synced, new}
    assert asked == [("cache", ["new.pdf", "synced.pdf"]), ("mirror", ["new.pdf"])]
    asked.clear()
    drive_links([synced], drive, databases)
    assert asked == [("cache", ["synced.pdf"])]


def test_a_google_doc_is_linked_from_its_own_file(drive, capsys):
    (drive / "ראיון.gdoc").write_text('{"doc_id": "DOC"}', encoding="utf-8")
    assert main([str(drive / "ראיון.gdoc")]) == 0
    assert "https://drive.google.com/file/d/DOC/view" in capsys.readouterr().out


def test_command_links_files_and_folders(drive, capsys):
    assert main([str(drive / "ספרים"), str(drive / "ספרים" / "synced.pdf")]) == 0
    assert capsys.readouterr().out.splitlines() == [
        "ספרים: https://drive.google.com/drive/folders/FOLDER",
        "synced.pdf: https://drive.google.com/file/d/FILE/view",
    ]


def test_command_says_which_file_has_no_link(drive, capsys):
    assert main([str(drive / "ספרים" / "synced.pdf"), str(drive / "ספרים" / "new.pdf")]) == 1
    assert "new.pdf: NO LINK" in capsys.readouterr().out


def test_command_refuses_a_path_outside_the_drive(drive, tmp_path, capsys):
    (tmp_path / "elsewhere.pdf").touch()
    for path in (tmp_path / "elsewhere.pdf", drive, drive / "missing.pdf"):
        with pytest.raises(SystemExit):
            main([str(path)])
    assert "not inside the Drive" in capsys.readouterr().err
