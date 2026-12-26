import importlib.util
from datetime import date
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[5] / ".claude/skills/upload-to-drive/upload_to_drive.py"
_spec = importlib.util.spec_from_file_location("upload_to_drive", SCRIPT)
upload_to_drive = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(upload_to_drive)
main = upload_to_drive.main


@pytest.fixture
def uploads(tmp_path, monkeypatch):
    folder = tmp_path / "drive" / "ראשי" / "העלאות"
    folder.mkdir(parents=True)
    monkeypatch.setenv("MACCABIPEDIA_GOOGLE_DRIVE_ROOT", str(tmp_path / "drive"))
    monkeypatch.setenv("MACCABIPEDIA_DRIVE_UPLOADS_FOLDER", "ראשי/העלאות")
    monkeypatch.setattr(upload_to_drive, "drive_databases", lambda: [Path("database")])
    monkeypatch.setattr(upload_to_drive, "drive_links", lambda paths, _root, _databases: {})
    monkeypatch.setattr(upload_to_drive, "POLL_SECONDS", 0)
    return folder


@pytest.fixture
def ticket(tmp_path):
    path = tmp_path / "ticket.jpg"
    path.write_text("scan")
    return path


def test_copies_files_and_folders_and_prints_links(uploads, ticket, tmp_path, monkeypatch, capsys):
    group = tmp_path / "group"
    group.mkdir()
    (group / "a.jpg").write_text("a")
    monkeypatch.setattr(upload_to_drive, "drive_links", lambda paths, _root, _databases: {p: f"link/{p.name}" for p in paths})
    main(["--name", " כרטיסים ", str(ticket), str(group)])
    folder = uploads / f"{date.today().isoformat()} כרטיסים"
    assert (folder / "ticket.jpg").read_text() == "scan"
    assert (folder / "group" / "a.jpg").read_text() == "a"
    assert ticket.exists() and (group / "a.jpg").exists()
    output = capsys.readouterr().out
    assert f"Folder: link/{folder.name}" in output
    assert "ticket.jpg: link/ticket.jpg" in output and "group: link/group" in output


def test_waits_until_every_item_has_a_link(uploads, ticket, monkeypatch, capsys):
    asked = []

    def one_link_per_poll(paths, _root, _databases):
        asked.append(len(paths))
        return {paths[0]: f"link/{paths[0].name}"}

    monkeypatch.setattr(upload_to_drive, "drive_links", one_link_per_poll)
    main(["--name", "כרטיס", str(ticket)])
    assert asked == [2, 1]
    assert "ticket.jpg: link/ticket.jpg" in capsys.readouterr().out


def test_says_when_the_sync_did_not_finish(uploads, ticket, monkeypatch, capsys):
    monkeypatch.setattr(upload_to_drive, "SYNC_TIMEOUT_SECONDS", -1)
    main(["--name", "כרטיס", str(ticket)])
    assert "Sync not finished" in capsys.readouterr().out


def test_an_existing_subfolder_is_never_reused(uploads, ticket):
    main(["--name", "כרטיס", "--no-wait", str(ticket)])
    with pytest.raises(SystemExit, match="already exists"):
        main(["--name", "כרטיס", "--no-wait", str(ticket)])


@pytest.mark.parametrize("name", ["", " ", "..", "a/b", "a\\b", 'ת"א', "a:b"])
def test_a_name_that_is_not_one_plain_folder_is_refused(uploads, ticket, name):
    with pytest.raises(SystemExit, match="Invalid --name"):
        main(["--name", name, "--no-wait", str(ticket)])
    assert not list(uploads.iterdir())


def test_missing_and_same_named_sources_are_refused_before_any_copy(uploads, ticket, tmp_path):
    twin = tmp_path / "other" / "ticket.jpg"
    twin.parent.mkdir()
    twin.touch()
    with pytest.raises(SystemExit, match="share a file name"):
        main(["--name", "כרטיס", "--no-wait", str(ticket), str(twin)])
    with pytest.raises(SystemExit, match="Missing sources"):
        main(["--name", "כרטיס", "--no-wait", str(tmp_path / "none.jpg")])
    assert not list(uploads.iterdir())


@pytest.mark.parametrize("folder", ["", "..", ".", "/", "אין כזאת"])
def test_an_uploads_folder_outside_the_drive_or_missing_is_refused(uploads, ticket, monkeypatch, folder):
    monkeypatch.setenv("MACCABIPEDIA_DRIVE_UPLOADS_FOLDER", folder)
    with pytest.raises(SystemExit, match="MACCABIPEDIA_DRIVE_UPLOADS_FOLDER|not found"):
        main(["--name", "כרטיס", "--no-wait", str(ticket)])
