"""The message formatting of `.claude/scripts/notify_updates.py`. Nothing here sends anything."""
import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / ".claude" / "scripts" / "notify_updates.py"
_spec = importlib.util.spec_from_file_location("notify_updates", SCRIPT)
notify_updates = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(notify_updates)

RLM = "\u200f"
ZWSP = "\u200b"
SITE = "https://www.maccabipedia.co.il"


def first_line(text: str) -> str:
    return notify_updates.format_message(text, "Dana").split("\n")[0]


def test_link_sits_on_the_words():
    assert first_line(f"ראו [השינוי בתבנית]({SITE}/index.php?diff=12&oldid=11) היום") == (
        f'{RLM}ראו <a href="{SITE}/index.php?diff=12&amp;oldid=11">השינוי בתבנית</a>{ZWSP} היום')


def test_every_line_starts_with_rlm_and_author_is_last():
    message = notify_updates.format_message(f"[א]({SITE}/a) ו[ב]({SITE}/b)\n\n שורה שנייה \n", "Dana <x>")
    assert message.split("\n") == [
        f'{RLM}<a href="{SITE}/a">א</a>{ZWSP} ו<a href="{SITE}/b">ב</a>{ZWSP}',
        f"{RLM}שורה שנייה",
        f"{RLM}— Dana &lt;x&gt;",
    ]


@pytest.mark.parametrize("path, href", [
    ("/מכבי", "/%D7%9E%D7%9B%D7%91%D7%99"),
    ("/%D7%9E%D7%9B%D7%91%D7%99", "/%D7%9E%D7%9B%D7%91%D7%99"),
    ("/א_(ב)", "/%D7%90_(%D7%91)"),
    ('/ת"א', "/%D7%AA%22%D7%90"),
])
def test_hebrew_urls(path, href):
    assert first_line(f"([עמוד]({SITE}{path}))") == f'{RLM}(<a href="{SITE}{href}">עמוד</a>{ZWSP})'


def test_everything_but_the_link_is_escaped():
    assert first_line(f'<b>x</b> & [ת"א <i>]({SITE}/a) <a href="x">y</a>') == (
        f'{RLM}&lt;b&gt;x&lt;/b&gt; &amp; <a href="{SITE}/a">ת&quot;א &lt;i&gt;</a>{ZWSP}'
        f" &lt;a href=&quot;x&quot;&gt;y&lt;/a&gt;")


def test_plain_brackets_stay_text():
    assert first_line("[הערה] (סוגריים)") == f"{RLM}[הערה] (סוגריים)"


@pytest.mark.parametrize("text", [
    "[עמוד](www.maccabipedia.co.il/a)",
    "[עמוד](javascript:alert(1))",
    "[עמוד]()",
    f"[ ]({SITE}/a)",
    f"[]({SITE}/a)",
    f"[עמוד]({SITE}/שם עם רווח)",
    f"[עמוד]({SITE}/a",
    f"[עמוד] ({SITE}/a)",
    f"[עמוד\nראשי]({SITE}/a)",
    f"ראו {SITE}/a",
    f"[{SITE}/a עמוד]",
    f"(עמוד)[{SITE}/a]",
    "[עמוד] (www.maccabipedia.co.il/a)",
    f"[עמוד]{RLM}({SITE}/a)",
    f"[עמוד]({SITE}/a{RLM})",
    f"[{RLM}]({SITE}/a)",
    f"([א]({SITE}/a,ו[ב]({SITE}/b))",
    f"[עמוד]({SITE}/a_(b_(c)))",
])
def test_broken_link_is_refused(text):
    with pytest.raises(notify_updates.LinkError):
        notify_updates.format_message(text, "Dana")


def test_link_between_plain_brackets_is_not_a_broken_link():
    assert first_line(f"[א][ב]({SITE}/b)(ג)") == f'{RLM}[א]<a href="{SITE}/b">ב</a>{ZWSP}(ג)'


def test_empty_message():
    assert notify_updates.format_message(" \n ", "Dana") == ""


def test_broken_link_stops_the_script_before_sending(tmp_path, monkeypatch, capsys):
    note = tmp_path / "note.txt"
    note.write_text("[עמוד](www.example.com)", encoding="utf-8")

    def fail_if_sent(*args):
        raise AssertionError("sent")

    monkeypatch.setattr(notify_updates, "load_settings", lambda: ("token", -1, "Dana"))
    monkeypatch.setattr(notify_updates.TelegramApi, "send_message", fail_if_sent)
    monkeypatch.setattr(sys, "argv", ["notify_updates.py", "--file", str(note)])
    assert notify_updates.main() == 2
    assert "[עמוד](www.example.com)" in capsys.readouterr().err
