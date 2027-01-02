"""The wiki-side rules of upload_newspaper, with the wiki replaced by a fake ``api()``."""
import argparse
import hashlib
from argparse import Namespace
from datetime import date

import pytest
from PIL import Image

from maccabipediabot.maintenance.papers import upload_newspaper as tool
from maccabipediabot.maintenance.papers.newspaper_names import NewspaperClip, NewspaperClipError, NoGameClip, TableRound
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
    base = dict(replace=None, image=None, tier="regular", whole_page_because="", deleted_name_ok="", over_cap_ok="")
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


def test_the_owners_yes_opens_a_full_game_but_no_other_rule(wiki):
    full = ["קובץ:א.jpg", "קובץ:ב.jpg", "קובץ:ג.jpg"]
    image = Image.new("RGB", (800, 600))
    agreed = args(over_cap_ok="the owner, 02-01-2027: the only clip that prints the score")
    wiki()
    assert tool.upload_problems(agreed, CLIP, CLIP.file_name, GAME, full, image, DATA) == []
    wiki(files={CLIP.file_name: TEXT})
    [problem] = tool.upload_problems(agreed, CLIP, CLIP.file_name, GAME, full, image, DATA)
    assert "already exists" in problem


def test_the_yes_to_go_over_the_cap_is_read_from_the_command_line():
    yes = "the owner, 02-01-2027: the only clip that prints the score"
    assert tool.parse_args([*TABLE_ARGS, "--over-cap-ok", yes]).over_cap_ok == yes


def test_a_clip_with_no_game_has_no_cap_to_go_over(capsys):
    with pytest.raises(SystemExit):
        tool.parse_args([*NO_GAME, "--over-cap-ok", "the owner, 02-01-2027: x"])
    assert "drop --over-cap-ok" in capsys.readouterr().err


@pytest.mark.parametrize("extra", [["--over-cap-ok", "it proves the score"],
                                   ["--over-cap-ok", "the owner, 02-01-2027: x", "--replace", FILE]])
def test_over_the_cap_needs_a_named_yes_and_a_new_file(extra):
    with pytest.raises(SystemExit):
        tool.parse_args([*TABLE_ARGS, *extra])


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
TABLE = "טבלת ליגת החירום לאחר מחזור 1 עונת 1947-48 (כדורגל).jpg"


@pytest.mark.parametrize("sport, template", [
    (Sport.FOOTBALL, "קטלוג משחקים"), (Sport.BASKETBALL, "משחק כדורסל"), (Sport.VOLLEYBALL, "משחק כדורעף")])
def test_the_table_round_is_read_from_each_sports_game_page(sport, template):
    text = (GAME_TEXT % "").replace("קטלוג משחקים", template)
    assert tool.table_round_of(text, sport) == TableRound("ליגת החירום", "מחזור 1", "1947/48")


@pytest.mark.parametrize("field, refused", [
    ("", False), ("|טבלת ליגה=\n", False), (f"|טבלת ליגה={TABLE.replace(' ', '_')}\n", False),
    ("|טבלת ליגה=נמחקה.jpg\n", False), ("|טבלת ליגה=<!-- אין -->\n", False), ("|טבלת ליגה=אחרת.jpg\n", True)])
def test_a_table_the_page_would_not_show_is_refused(wiki, field, refused):
    """The page's own field wins while its file exists, so another table would stay hidden behind it."""
    wiki(files={"אחרת.jpg": ""})
    if refused:
        with pytest.raises(NewspaperClipError, match="already shows another table"):
            tool.check_table_field(GAME_TEXT % field, Sport.FOOTBALL, TABLE)
    else:
        tool.check_table_field(GAME_TEXT % field, Sport.FOOTBALL, TABLE)


def test_basketball_names_its_table_in_a_field_of_its_own(wiki):
    wiki(files={"אחרת.jpg": ""})
    text = "{{משחק כדורסל\n|טבלת ליגה=אחרת.jpg\n|טבלת משחק=%s\n}}"
    tool.check_table_field(text % "", Sport.BASKETBALL, TABLE)
    with pytest.raises(NewspaperClipError, match="already shows another table"):
        tool.check_table_field(text % "אחרת.jpg", Sport.BASKETBALL, TABLE)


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
        "finish": lambda *a, **k: None, "verify_after": lambda *a, **k: 0,
        "rename": lambda old, new, page: writes.append(("rename", old, new)),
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


def test_a_table_is_uploaded_and_the_game_page_is_left_alone(table_run):
    assert table_run() == (0, [("upload", TABLE)])


def test_a_replaced_table_always_gets_the_name_its_game_page_looks_for(table_run):
    assert table_run("--replace", "ישנה.jpg") == (0, [("upload", "ישנה.jpg"), ("rename", "ישנה.jpg", TABLE)])


@pytest.mark.parametrize("replace, code", [((), 2), (("--replace", "טבלת ליגה לאחר מחזור 1 עונת 1947-48.jpg"), 0)])
def test_a_second_table_for_a_game_is_refused(table_run, monkeypatch, replace, code):
    monkeypatch.setattr(tool, "linked_newspaper_files", lambda page: ["קובץ:טבלת ליגה לאחר מחזור 1 עונת 1947-48.jpg"])
    assert table_run(*replace)[0] == code


FINAL = dict(paper="חדשות הספורט", publish_date=date(1999, 11, 6), classification="טבלת ליגה", sport=Sport.BASKETBALL,
             opponent="הכוכב האדום בלגרד", game_date=date(1998, 10, 29), game_page=GAME,
             table_round=TableRound("יורוליג", "מחזור 6", "1998/99"))
FINAL_FILE = "טבלת יורוליג לאחר מחזור 6 עונת 1998-99 (כדורסל).jpg"
OTHER_ISSUE = TEXT.replace("סיווג=סיקור משחק", "סיווג=טבלת ליגה")


@pytest.mark.parametrize("old_text", [OTHER_ISSUE, ""])
def test_a_final_table_replaces_another_issues_table_of_the_same_game(wiki, old_text):
    wiki(files={FINAL_FILE: old_text}, sha1={FINAL_FILE: "old"})
    final = NewspaperClip(**FINAL, final_table_because="all played 22")
    assert tool.check_replace_target(FINAL_FILE, GAME, DATA, final) == []


@pytest.mark.parametrize("target, reason", [("אחר.jpg", "not a newspaper file"), ("חסר.jpg", "does not exist")])
def test_a_final_table_replaces_only_the_games_own_table_file(wiki, target, reason):
    wiki(files={"אחר.jpg": ""}, sha1={"אחר.jpg": "old"})
    final = NewspaperClip(**FINAL, final_table_because="all played 22")
    assert reason in " ".join(tool.check_replace_target(target, GAME, DATA, final))


def test_a_final_table_identical_to_the_one_on_the_wiki_is_refused(wiki):
    wiki(files={FINAL_FILE: OTHER_ISSUE}, sha1={FINAL_FILE: hashlib.sha1(DATA).hexdigest()})
    final = NewspaperClip(**FINAL, final_table_because="all played 22")
    assert "exactly this image" in " ".join(tool.check_replace_target(FINAL_FILE, GAME, DATA, final))


def test_a_final_table_never_gives_way_to_an_earlier_print(wiki):
    wiki(files={FINAL_FILE: OTHER_ISSUE.replace("30-10-1998", "07-11-1999")}, sha1={FINAL_FILE: "old"})
    final = NewspaperClip(**FINAL, final_table_because="all played 22")
    assert "printed later (07-11-1999)" in " ".join(tool.check_replace_target(FINAL_FILE, GAME, DATA, final))


@pytest.fixture
def final_run(table_run, monkeypatch):
    """table_run for a replaced final table, its file-page rewrite recorded with the other writes."""
    def run(later=(), sha1=None, page_text="old"):
        import maccabipediabot.maintenance.tickets.wiki_tickets as wiki_tickets
        texts = []
        monkeypatch.setattr(wiki_tickets, "later_games_of_stage", lambda *a: list(later))
        monkeypatch.setattr(tool, "name_new_issue", lambda site, name, text: texts.append(text))
        monkeypatch.setattr(tool, "image_bytes", lambda *a: DATA)
        monkeypatch.setattr(tool, "current_sha1", lambda name: sha1)
        monkeypatch.setattr(tool, "file_text", lambda name: page_text)
        return *table_run("--replace", TABLE, "--final-table-because", "all played"), texts
    return run


def test_a_replaced_final_table_is_uploaded_and_its_page_names_the_new_issue(final_run):
    code, writes, texts = final_run()
    assert (code, writes) == (0, [("upload", TABLE)])
    assert len(texts) == 1 and "|תאריך פרסום=17-03-1948" in texts[0]


def test_a_run_that_stopped_after_the_picture_only_writes_the_page(final_run):
    code, writes, texts = final_run(sha1=hashlib.sha1(DATA).hexdigest())
    assert (code, writes, len(texts)) == (0, [], 1)


def test_a_round_that_is_not_the_last_has_no_final_table(final_run, capsys):
    assert final_run(later=["משחק:20-03-1948 א נגד מכבי תל אביב - ליגת החירום"]) == (2, [], [])
    assert "goes on the last one" in capsys.readouterr().out


def test_without_the_flag_a_replaced_table_keeps_its_file_page(table_run, monkeypatch):
    monkeypatch.setattr(tool, "name_new_issue", lambda *a: pytest.fail("the file page was rewritten"))
    assert table_run("--replace", TABLE)[0] == 0


def test_a_deleted_name_needs_the_owners_yes(wiki, monkeypatch, capsys):
    monkeypatch.setattr(tool, "image_problems", lambda *a: [])
    wiki(deleted=[FILE])
    [problem] = tool.new_file_problems(args(), CLIP, FILE, None, DATA)
    assert "ask before uploading it again" in problem
    yes = "the owner, 28-12-2026: another season's table"
    assert tool.new_file_problems(args(deleted_name_ok=yes), CLIP, FILE, None, DATA) == []
    assert yes in capsys.readouterr().out


def test_the_owners_yes_does_not_open_a_taken_name(wiki, monkeypatch):
    monkeypatch.setattr(tool, "image_problems", lambda *a: [])
    wiki(files={FILE: TEXT}, deleted=[FILE])
    [problem] = tool.new_file_problems(args(deleted_name_ok="the owner, 28-12-2026: x"), CLIP, FILE, None, DATA)
    assert "already exists" in problem


@pytest.mark.parametrize("text", ["the right table", "28-12-2026: the right table", "the owner: the right table",
                                  "the owner, 28-12-2026:", "the owner, 45-12-2026: the right table", ", 28-12-2026: x"])
def test_the_owners_yes_names_who_when_and_why(text):
    with pytest.raises(argparse.ArgumentTypeError):
        tool._owner_yes(text)


TABLE_ARGS = ["--sport", "כדורגל", "--paper", "ידיעות אחרונות", "--publish-date", "14-01-1962",
              "--classification", "טבלת ליגה", "--opponent", "הפועל חיפה", "--game-date", "13-01-1962"]


def test_the_owners_yes_is_read_from_the_command_line():
    yes = "the owner, 28-12-2026: another season's table"
    assert tool.parse_args([*TABLE_ARGS, "--deleted-name-ok", yes]).deleted_name_ok == yes


@pytest.mark.parametrize("extra", [["--deleted-name-ok", "the right table"],
                                   ["--deleted-name-ok", "the owner, 28-12-2026: x", "--replace", FILE]])
def test_the_command_line_refuses_a_bare_reason_and_a_replace(extra):
    with pytest.raises(SystemExit):
        tool.parse_args([*TABLE_ARGS, *extra])
