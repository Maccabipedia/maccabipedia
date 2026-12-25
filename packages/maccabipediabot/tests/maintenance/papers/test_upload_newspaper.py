"""The wiki-side rules of upload_newspaper, with the wiki replaced by a fake ``api()``."""
import hashlib
from argparse import Namespace
from datetime import date

import pytest
from PIL import Image

from maccabipediabot.maintenance.papers import upload_newspaper as tool
from maccabipediabot.maintenance.papers.newspaper_names import NewspaperClip, NewspaperClipError, NoGameClip
from maccabipediabot.maintenance.tickets.ticket_names import Sport

GAME = "כדורסל:29-10-1998 הכוכב האדום בלגרד נגד מכבי תל אביב - פיבא יורוליג"
OLD_GAME = "כדורסל: 29-10-1998 הכוכב האדום בלגרד נגד מכבי תל אביב - פיבא יורוליג"  # spaced redirect
FILE = "ידיעות אחרונות 30-10-1998 סיקור משחק כדורסל הכוכב האדום בלגרד (29.10.1998) עמוד 11.jpg"
TEXT = ("{{תיוג עיתוני כדורסל\n|שם עיתון=ידיעות אחרונות\n|תאריך פרסום=30-10-1998\n"
        "|סיווג=סיקור משחק\n|שיוך משחק=" + OLD_GAME + "\n}}")
CLIP = NewspaperClip(paper="ידיעות אחרונות", publish_date=date(1998, 10, 30), classification="סיקור משחק",
                     sport=Sport.BASKETBALL, opponent="הכוכב האדום בלגרד", game_date=date(1998, 10, 29),
                     game_page=GAME)
DATA = b"new crop bytes"


class FakeWiki:
    def __init__(self, files=None, sha1=None, backlinks=(), deleted=(), same_bytes=()):
        self.files = files or {}
        self.sha1 = sha1 or {}
        self.backlinks = backlinks
        self.deleted = set(deleted)
        self.same_bytes = list(same_bytes)

    def __call__(self, **p):
        if p.get("list") == "allimages":
            return {"query": {"allimages": [{"title": t} for t in self.same_bytes]}}
        if p.get("list") == "logevents":
            name = p["letitle"].removeprefix("File:")
            return {"query": {"logevents": [{}] if name in self.deleted else []}}
        if p.get("generator") == "backlinks":
            return {"query": {"pages": [{"title": t, "templates": [{"title": tpl}]} for t, tpl in self.backlinks]}}
        title = p["titles"]
        if p.get("redirects") == 1:
            return {"query": {"pages": [{"title": GAME if title in (GAME, OLD_GAME) else title}]}}
        name = title.removeprefix("File:")
        if p.get("prop") == "revisions":
            if name not in self.files:
                return {"query": {"pages": [{"missing": True}]}}
            return {"query": {"pages": [{"revisions": [{"slots": {"main": {"content": self.files[name]}}}]}]}}
        if p.get("prop") == "imageinfo":
            return {"query": {"pages": [{"imageinfo": [{"sha1": self.sha1[name]}]} if name in self.sha1 else {}]}}
        raise AssertionError(f"unexpected api call {p}")


@pytest.fixture
def wiki(monkeypatch):
    def install(**kwargs):
        fake = FakeWiki(**kwargs)
        monkeypatch.setattr(tool, "api", fake)
        return fake
    return install


def args(**changes):
    base = dict(replace=None, image=None, tier="regular", whole_page_because="")
    return Namespace(**{**base, **changes})


def test_replace_accepts_the_same_piece_linked_through_the_old_title(wiki):
    wiki(files={FILE: TEXT}, sha1={FILE: "old"})
    assert tool.check_replace_target(FILE, GAME, DATA, CLIP) == []


@pytest.mark.parametrize("text, reason", [
    (TEXT.replace("שם עיתון=ידיעות אחרונות", "שם עיתון=מעריב"), "שם עיתון"),
    (TEXT.replace("30-10-1998", "05-11-1998"), "תאריך פרסום"),
    (TEXT.replace("סיווג=סיקור משחק", "סיווג=רגע ממשחק"), "סיווג"),
    (TEXT.replace(OLD_GAME, "כדורסל:01-01-1999 אחר נגד מכבי תל אביב - ליגה"), "linked to"),
    ("[[קטגוריה:תמונות]]", "not a newspaper file"),
])
def test_replace_refuses_a_different_piece(wiki, text, reason):
    wiki(files={FILE: text}, sha1={FILE: "old"})
    assert reason in " ".join(tool.check_replace_target(FILE, GAME, DATA, CLIP))


def test_replace_refuses_the_identical_image(wiki):
    wiki(files={FILE: TEXT}, sha1={FILE: hashlib.sha1(DATA).hexdigest()})
    assert "exactly this image" in " ".join(tool.check_replace_target(FILE, GAME, DATA, CLIP))


def test_linked_files_count_only_newspaper_templates(wiki):
    wiki(backlinks=[("קובץ:א.jpg", "תבנית:תיוג עיתוני כדורסל"), ("קובץ:כרטיס.jpg", "תבנית:תיוג כרטיס משחק כדורסל")])
    assert tool.linked_newspaper_files(GAME) == ["קובץ:א.jpg"]


def test_new_upload_over_the_cap_is_refused(wiki):
    wiki()
    problems = tool.upload_problems(args(), CLIP, CLIP.file_name, GAME, ["קובץ:א.jpg", "קובץ:ב.jpg", "קובץ:ג.jpg"],
                                    Image.new("RGB", (800, 600)), DATA)
    assert any("up to 3" in p for p in problems)


def test_new_upload_refuses_taken_deleted_or_duplicate(wiki):
    wiki(files={CLIP.file_name: TEXT}, deleted=[CLIP.file_name], same_bytes=["קובץ:עותק.jpg"])
    problems = " ".join(tool.upload_problems(args(), CLIP, CLIP.file_name, GAME, [],
                                             Image.new("RGB", (800, 600)), DATA))
    assert "already exists" in problems and "deleted" in problems and "same image" in problems


NO_GAME = ["--sport", "כדורגל", "--paper", "חדשות הספורט", "--publish-date", "26-06-1961",
           "--classification", "אחר", "--no-game-because", "קבוצת ילדים", "--about", 'מכבי "שמעון"',
           "--description", "קבוצת הילדים מכבי שמעון זוכה בתואר המשולש"]


def test_no_game_args_parse():
    parsed = tool.parse_args(NO_GAME)
    assert parsed.about == 'מכבי "שמעון"' and parsed.opponent is None and parsed.game_date is None


@pytest.mark.parametrize("argv", [
    NO_GAME + ["--opponent", "מכבי יפו"],
    NO_GAME + ["--game-date", "24-06-1961"],
    NO_GAME + ["--rename"],  # renames follow the game's convention name
    NO_GAME + ["--tier", "legendary"],  # no game, no cap
    [a for a in NO_GAME if a not in ("--about", 'מכבי "שמעון"')],
    NO_GAME[:NO_GAME.index("--no-game-because")] + ["--about", 'מכבי "שמעון"'],  # no game, no --no-game-because
    [" " if a == "קבוצת ילדים" else a for a in NO_GAME],  # a blank reason
])
def test_no_game_args_refuse_mixing_or_missing(argv):
    with pytest.raises(SystemExit):
        tool.parse_args(argv)


@pytest.mark.parametrize("page, message", [({"missing": True}, "does not exist"),
                                           ({"redirect": True, "title": "x"}, "is a redirect")])
def test_about_page_must_exist_and_not_redirect(monkeypatch, page, message):
    monkeypatch.setattr(tool, "api", lambda **p: {"query": {"pages": [page]}})
    with pytest.raises(tool.NewspaperClipError, match=message):
        tool.check_page_exists('מכבי "שמעון"', "--about page")


@pytest.mark.parametrize("ns", [6, 14])  # a file would show an image, a category would file the clip
def test_about_page_must_be_an_article(monkeypatch, ns):
    monkeypatch.setattr(tool, "api", lambda **p: {"query": {"pages": [{"ns": ns, "title": "x"}]}})
    with pytest.raises(tool.NewspaperClipError, match="not an article"):
        tool.check_page_exists("x", "--about page", article=True)
    tool.check_page_exists("x", "game page")  # games are not held to it


NO_GAME_CLIP = NoGameClip(paper="חדשות הספורט", publish_date=date(1961, 6, 26), sport=Sport.FOOTBALL,
                          description="קבוצת הילדים מכבי שמעון זוכה בתואר המשולש",
                          about_page='מכבי "שמעון"')
NO_GAME_FILE = NO_GAME_CLIP.file_name
NO_GAME_TEXT = NO_GAME_CLIP.page_text


def test_taken_no_game_name_suggests_replace_or_another_description():
    hint = tool.taken_hint(NO_GAME_CLIP)
    assert "--replace it" in hint and "--description" in hint


def test_no_game_args_accept_replace():
    assert tool.parse_args(NO_GAME + ["--replace", f"קובץ:{NO_GAME_FILE}"]).replace == NO_GAME_FILE


def test_no_game_replace_accepts_the_same_piece(wiki):
    wiki(files={NO_GAME_FILE: NO_GAME_TEXT}, sha1={NO_GAME_FILE: "old"})
    assert tool.check_no_game_replace_target(NO_GAME_FILE, DATA, NO_GAME_CLIP) == []


@pytest.mark.parametrize("text, reason", [
    (None, "does not exist"),
    ("no template here", "not a newspaper file"),
    (NO_GAME_TEXT.replace("|ללא משחק=כן\n", ""), "not a no-game file"),  # a game's file: use the game params
    (NO_GAME_TEXT.replace("|ללא משחק=כן\n", "|ללא משחק=כן\n|שיוך משחק=משחק:x\n"), "not a no-game file"),
    (NO_GAME_TEXT.replace('[[מכבי "שמעון"]]', "[[מכבי תל אביב]]"), "is not about"),
    (NO_GAME_TEXT.replace("26-06-1961", "16-03-1961"), "תאריך פרסום"),
    (NO_GAME_TEXT.replace("שם עיתון=חדשות הספורט", "שם עיתון=דבר"), "שם עיתון"),
])
def test_no_game_replace_refuses_a_different_piece(wiki, text, reason):
    wiki(files={} if text is None else {NO_GAME_FILE: text}, sha1={NO_GAME_FILE: "old"})
    assert reason in " ".join(tool.check_no_game_replace_target(NO_GAME_FILE, DATA, NO_GAME_CLIP))


def test_no_game_replace_refuses_a_description_that_names_another_file(wiki):
    other = NoGameClip(paper=NO_GAME_CLIP.paper, publish_date=NO_GAME_CLIP.publish_date, sport=Sport.FOOTBALL,
                       description="משהו אחר", about_page=NO_GAME_CLIP.about_page)
    wiki(files={NO_GAME_FILE: NO_GAME_TEXT}, sha1={NO_GAME_FILE: "old"})
    assert "--description builds" in " ".join(tool.check_no_game_replace_target(NO_GAME_FILE, DATA, other))


def test_no_game_replace_apply_uploads_a_new_version_with_the_old_text(wiki, monkeypatch, tmp_path, capsys):
    import maccabipediabot.common.wiki_login as wiki_login
    import maccabipediabot.common.wiki_purge as wiki_purge
    import maccabipediabot.maintenance.tickets.wiki_tickets as wiki_tickets
    wiki(files={NO_GAME_FILE: NO_GAME_TEXT}, sha1={NO_GAME_FILE: "old"})
    image = Image.new("RGB", (600, 500), "white")
    image.save(tmp_path / "x.jpg")
    monkeypatch.setattr(tool, "check_page_exists", lambda *a, **k: None)
    monkeypatch.setattr(tool, "build_image", lambda a: (image, [], [], None))
    monkeypatch.setattr(tool, "image_problems", lambda *a: [])
    monkeypatch.setattr(tool, "new_file_problems", lambda *a: ["new_file_problems must not run on --replace"])
    monkeypatch.setattr(tool, "save_previews", lambda *a: None)
    uploads, purges, checked = [], [], []
    monkeypatch.setattr(wiki_login, "get_site", lambda: "site")
    monkeypatch.setattr(tool, "verify_after", lambda page, name: checked.append((page, name)) or 0)
    monkeypatch.setattr(wiki_tickets, "upload_file", lambda *a: uploads.append(a))
    monkeypatch.setattr(wiki_purge, "purge_pages", lambda site, pages: purges.append(pages))
    argv = NO_GAME + ["--replace", NO_GAME_FILE, "--image", str(tmp_path / "x.jpg"),
                      "--no-edge-check-because", "test", "--apply"]
    assert tool.main(argv) == 0, capsys.readouterr().out
    (_, name, _, text, comment), = uploads
    assert (name, text, comment) == (NO_GAME_FILE, NO_GAME_TEXT, "גרסה חדשה של הקטע")
    assert purges == [['מכבי "שמעון"', f"File:{NO_GAME_FILE}"]]
    assert checked == [('מכבי "שמעון"', NO_GAME_FILE)]


def test_new_upload_has_no_summary(wiki, monkeypatch, tmp_path, capsys):
    """The file history's note column stays empty: a fixed line only repeated the name's classification."""
    import maccabipediabot.common.wiki_login as wiki_login
    import maccabipediabot.common.wiki_purge as wiki_purge
    import maccabipediabot.maintenance.tickets.wiki_tickets as wiki_tickets
    wiki()
    image = Image.new("RGB", (600, 500), "white")
    image.save(tmp_path / "x.jpg")
    monkeypatch.setattr(tool, "check_page_exists", lambda *a, **k: None)
    monkeypatch.setattr(tool, "build_image", lambda a: (image, [], [], None))
    monkeypatch.setattr(tool, "new_file_problems", lambda *a: [])
    monkeypatch.setattr(tool, "save_previews", lambda *a: None)
    uploads, checked = [], []
    monkeypatch.setattr(wiki_login, "get_site", lambda: "site")
    monkeypatch.setattr(tool, "verify_after", lambda page, name: checked.append((page, name)) or 0)
    monkeypatch.setattr(wiki_tickets, "upload_file", lambda *a: uploads.append(a))
    monkeypatch.setattr(wiki_purge, "purge_pages", lambda site, pages: None)
    argv = NO_GAME + ["--image", str(tmp_path / "x.jpg"), "--no-edge-check-because", "test", "--apply"]
    assert tool.main(argv) == 0, capsys.readouterr().out
    (_, name, _, text, comment), = uploads
    assert (name, text, comment) == (NO_GAME_FILE, NO_GAME_TEXT, "")


@pytest.mark.parametrize("replace, comment, expected", [
    ("", "", ""),
    (FILE, "", "גרסה"),
    ("", "הערה של המעלה", "הערה של המעלה"),
    (FILE, "הערה של המעלה", "הערה של המעלה"),
])
def test_upload_summary_is_empty_only_for_a_new_file(replace, comment, expected):
    """Both paths (game and no-game) take their note from here."""
    args = Namespace(replace=replace, comment=comment)
    assert tool.upload_summary(args, "גרסה") == expected


def test_no_game_replace_refuses_the_identical_image(wiki):
    wiki(files={NO_GAME_FILE: NO_GAME_TEXT}, sha1={NO_GAME_FILE: hashlib.sha1(DATA).hexdigest()})
    assert "exactly this image" in " ".join(tool.check_no_game_replace_target(NO_GAME_FILE, DATA, NO_GAME_CLIP))


def test_no_game_dry_run_refuses_a_missing_about_page(monkeypatch, capsys):
    monkeypatch.setattr(tool, "api", lambda **p: {"query": {"pages": [{"missing": True}]}})
    assert tool.main(NO_GAME) == 2
    assert "--about page" in capsys.readouterr().out


@pytest.mark.parametrize("answer, code, said", [
    (True, 0, ""),
    (False, 1, "UPLOADED, BUT THE PAGE IS NOT RIGHT"),
    (RuntimeError("HTTP 508"), 1, "UPLOADED, NOT CHECKED"),
])
def test_the_page_is_checked_after_the_upload(monkeypatch, capsys, answer, code, said):
    """A failed check is a non-zero exit that says the file is up, so nobody uploads it twice."""
    from maccabipediabot.maintenance import verify_page
    asked = []

    def verify(titles, *, require_media):
        asked.append((titles, require_media))
        if isinstance(answer, Exception):
            raise answer
        return answer
    monkeypatch.setattr(verify_page, "verify_untouched", verify)
    assert tool.verify_after(GAME, FILE, require_media=True) == code
    assert asked == [([GAME, f"File:{FILE}"], True)]
    out = capsys.readouterr().out
    assert said in out
    # The same strictness on the second look, or it would pass with nothing fixed.
    assert ("verify_page --require-media" in out) is (answer is False)


GAME_TEXT = "{{קטלוג משחקים\n|עונה=1947/48\n|מפעל=ליגת החירום\n|שלב במפעל=מחזור 1\n%s|מדים=\n|אירועי שחקנים=\n}}"
TABLE = "טבלת ליגה לאחר מחזור 1 עונת 1947-48 - ליגת החירום.jpg"


def test_league_round_is_read_from_the_game_page():
    assert tool.league_round_of(GAME_TEXT % "").file_name == TABLE


@pytest.mark.parametrize("field", ["", "|טבלת ליגה=\n", f"|טבלת ליגה={TABLE}\n"])
def test_the_table_is_named_once_on_the_game_page_and_nothing_else_changes(field):
    assert tool.with_table_field(GAME_TEXT % field, TABLE) == GAME_TEXT % f"|טבלת ליגה={TABLE}\n"


def test_a_table_already_named_with_underscores_is_left_alone():
    text = GAME_TEXT % f"|טבלת ליגה={TABLE.replace(' ', '_')}\n"
    assert tool.with_table_field(text, TABLE) == text


def test_another_table_on_the_game_page_is_never_overwritten():
    with pytest.raises(NewspaperClipError, match="already shows another table"):
        tool.with_table_field(GAME_TEXT % "|טבלת ליגה=אחרת.jpg\n", TABLE)


@pytest.fixture
def table_run(monkeypatch, tmp_path):
    """main() for a football table with the wiki stubbed; returns the writes, in order."""
    import maccabipediabot.common.wiki_login as wiki_login
    import maccabipediabot.maintenance.tickets.wiki_tickets as wiki_tickets
    writes = []
    image = Image.new("RGB", (10, 10))
    for name, fake in {
        "find_game": lambda *a: "משחק:13-03-1948 מכבי תל אביב נגד הפועל פתח תקווה - ליגת החירום",
        "page_text_of": lambda title: GAME_TEXT % "", "linked_newspaper_files": lambda page: [],
        "file_text": lambda name: None, "current_sha1": lambda name: None, "upload_problems": lambda *a: [],
        "build_image": lambda a: (image, [], [], None), "save_previews": lambda *a: None,
        "name_table_on_game_page": lambda site, page, name: writes.append(("field", name)),
        "finish": lambda *a: None, "verify_after": lambda *a, **k: 0,
        "rename": lambda *a: writes.append(("rename",)),
    }.items():
        monkeypatch.setattr(tool, name, fake)
    monkeypatch.setattr(wiki_login, "get_site", lambda: "site")
    monkeypatch.setattr(wiki_tickets, "upload_file", lambda site, name, *a: writes.append(("upload", name)))
    spec = tmp_path / "s.json"

    def run(*extra):
        argv = ["--sport", "כדורגל", "--paper", "The Palestine Post", "--publish-date", "17-03-1948",
                "--classification", "טבלת ליגה", "--opponent", "הפועל פתח תקווה", "--game-date", "13-03-1948",
                "--apply", *extra]
        if "--rename-only" not in extra:
            argv += ["--orig", str(spec), "--spec", str(spec)]
        return tool.main(argv), writes
    return run


def test_a_new_table_is_uploaded_and_then_named_on_the_page(table_run):
    assert table_run() == (0, [("upload", TABLE), ("field", TABLE)])


def test_a_replaced_table_is_named_first_so_a_stopped_run_can_be_repeated(table_run):
    assert table_run("--replace", "ישנה.jpg") == (0, [("field", "ישנה.jpg"), ("upload", "ישנה.jpg")])


@pytest.mark.parametrize("flags", [["--rename"], ["--rename", "--rename-only"]])
def test_a_table_is_never_renamed_away_from_the_page_that_names_it(table_run, flags):
    assert table_run("--replace", "ישנה.jpg", *flags) == (2, [])


LATE = ["--publish-date", "25-05-1948", "--late-table-because", "ruling"]


def late_clip(**changes):
    from maccabipediabot.maintenance.papers.newspaper_names import LeagueRound, NewspaperClip
    return NewspaperClip(**{**dict(
        paper="ידיעות אחרונות", publish_date=date(2001, 8, 23), classification="טבלת ליגה", sport=tool.Sport.FOOTBALL,
        opponent="מכבי חיפה", game_date=date(2001, 5, 26),
        game_page="משחק:26-05-2001 מכבי חיפה נגד מכבי תל אביב - ליגת העל",
        league_round=LeagueRound("ליגת העל", "מחזור 38", "2000/01"), late_table_because="ruling"), **changes})


def test_a_late_table_replaces_one_from_another_issue_and_retags_it(monkeypatch):
    monkeypatch.setattr(tool, "current_sha1", lambda name: "other")
    old = late_clip(publish_date=date(2001, 5, 27), late_table_because="")
    late = late_clip()
    assert tool.replace_same_piece_problems("א.jpg", old.page_text, b"x", late) == []
    assert tool.with_issue(old.page_text, late) == late.page_text


def test_a_table_from_another_issue_needs_the_late_reason():
    old = late_clip(publish_date=date(2001, 5, 27), late_table_because="")
    other_day = late_clip(publish_date=date(2001, 5, 28), late_table_because="")
    assert "same piece" in tool.replace_same_piece_problems("א.jpg", old.page_text, b"x", other_day)[0]


def test_a_late_replacement_retags_the_file_before_the_upload(table_run, monkeypatch):
    _, writes = table_run(*LATE)
    assert writes == [("upload", TABLE), ("field", TABLE)]  # a new file's page has its own date already
    writes.clear()
    monkeypatch.setattr(tool, "retag_issue", lambda site, name, clip: writes.append(("retag", clip.publish_date)))
    assert table_run("--replace", "ישנה.jpg", *LATE)[0] == 0
    assert writes == [("field", "ישנה.jpg"), ("retag", date(1948, 5, 25)), ("upload", "ישנה.jpg")]


def test_a_late_replacement_shows_the_new_page_or_refuses_before_any_save(table_run, monkeypatch, capsys):
    old = late_clip(publish_date=date(2001, 5, 27), late_table_because="").page_text
    monkeypatch.setattr(tool, "retag_issue", lambda *a: None)
    monkeypatch.setattr(tool, "file_text", lambda name: old)
    assert table_run("--replace", "ישנה.jpg", *LATE)[0] == 0
    assert "|תאריך פרסום=25-05-1948" in capsys.readouterr().out
    monkeypatch.setattr(tool, "file_text", lambda name: old + old)
    code, writes = table_run("--replace", "ישנה.jpg", *LATE)
    assert code == 2 and writes[2:] == []  # nothing after the first run's two writes


@pytest.mark.parametrize("extra", [
    ["--late-table-because", "  "],
    ["--late-table-because", "ruling", "--replace", "א.jpg", "--rename-only"],
])
def test_the_late_reason_is_real_and_comes_with_an_image(extra, capsys):
    with pytest.raises(SystemExit):
        tool.parse_args(["--sport", "כדורסל", "--paper", "מעריב", "--publish-date", "01-12-1998", "--opponent", "א",
                         "--classification", "טבלת ליגה", "--game-date", "29-10-1998", *extra])
    assert "--late-table-because" in capsys.readouterr().err


def test_a_piece_with_no_game_takes_no_late_reason(capsys):
    with pytest.raises(SystemExit):
        tool.parse_args([*NO_GAME, "--late-table-because", "ruling"])
    assert "drop --late-table-because" in capsys.readouterr().err
