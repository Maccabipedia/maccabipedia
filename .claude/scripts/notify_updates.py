"""Post a "what changed" note to the MaccabiPedia Updates Telegram group.

The `maccabipedia-add-feature` skill runs `--check` before any work and sends the note as
its last step. The text is 2-3 lines of Hebrew. A link goes on words already in the
sentence, written `[words](https://...)`; Hebrew URLs may be pasted as they are. Everything
else is HTML-escaped, each line is prefixed with a right-to-left mark so it reads the same
on every Telegram client, and the note ends with who made the change. A broken link or a
raw URL stops the script before anything is sent.

Setup, once per clone: copy `.env.example` to `.env` at the repo root (gitignored; the
worktree hook copies it into every worktree) and fill in:
  TELEGRAM_UPDATES_BOT_TOKEN   the Updates bot's token — ask a maintainer
  TELEGRAM_UPDATES_CHAT_ID     the group's chat id (negative) — ask a maintainer
  MACCABIPEDIA_AUTHOR          your name, as the group should read it

Usage — write the message to a file first (a multi-line argv string needs a multi-line
command, which CLAUDE.md forbids):
  uv run python .claude/scripts/notify_updates.py --check                  # setup is complete
  uv run python .claude/scripts/notify_updates.py --file <path> --dry-run  # print the note
  uv run python .claude/scripts/notify_updates.py --file <path>            # send it
"""
import argparse
import html
import os
import pathlib
import re
import sys
from urllib.parse import quote

from dotenv import load_dotenv

from maccabipediabot.maintenance.tickets.telegram_api import TelegramApi

REPO = pathlib.Path(__file__).resolve().parents[2]
RIGHT_TO_LEFT_MARK = "‏"
ZERO_WIDTH_SPACE = "\u200b"  # after a link, or Telegram adds a dot when it ends the line
# Direction marks that come along when text is copied; inside a URL they change the address.
INVISIBLE = r"\u200b\u200e\u200f\u202a-\u202e\u2066-\u2069\ufeff"
URL_CHARACTER = rf"[^\s()\[\]{INVISIBLE}]"
# [words](url); the url may hold (one level of) parentheses, as wiki titles often do.
LINK = re.compile(
    rf"\[([^\[\]]*[^\[\]\s{INVISIBLE}][^\[\]]*)\]"
    rf"\((https?://(?:{URL_CHARACTER}|\({URL_CHARACTER}*\))+)\)", re.IGNORECASE)
# What a mistyped link leaves behind once the good links are taken out.
BROKEN_LINK = re.compile(r"\]\(|https?://|www\.", re.IGNORECASE)
URL_CHARACTERS_TO_KEEP = "%:/?#[]@!$&'()*+,;=~"
REQUIRED = ("TELEGRAM_UPDATES_BOT_TOKEN", "TELEGRAM_UPDATES_CHAT_ID", "MACCABIPEDIA_AUTHOR")


class SetupError(Exception):
    pass


class LinkError(Exception):
    pass


def format_line(line: str) -> str:
    """The line as Telegram HTML: `[words](url)` becomes an anchor, the rest is escaped."""
    if BROKEN_LINK.search(LINK.sub(" ", line)):
        raise LinkError("broken link or raw URL. Write [words](https://...), with no spaces, brackets or "
                        f"invisible marks in the URL and nested parentheses as %28 %29: {line}")
    parts = []
    end = 0
    for link in LINK.finditer(line):
        words, url = link.groups()
        href = html.escape(quote(url, safe=URL_CHARACTERS_TO_KEEP))
        parts.append(html.escape(line[end:link.start()]))
        parts.append(f'<a href="{href}">{html.escape(words)}</a>{ZERO_WIDTH_SPACE}')
        end = link.end()
    parts.append(html.escape(line[end:]))
    return RIGHT_TO_LEFT_MARK + "".join(parts)


def format_message(text: str, author: str) -> str:
    lines = [line.strip() for line in text.strip().splitlines() if line.strip()]
    if not lines:
        return ""
    author_line = RIGHT_TO_LEFT_MARK + html.escape(f"— {author.strip()}")
    return "\n".join([format_line(line) for line in lines] + [author_line])


def load_settings() -> tuple[str, int, str]:
    """Token, chat id and author from `.env`; raises SetupError naming what is wrong."""
    load_dotenv(REPO / ".env")
    missing = [name for name in REQUIRED if not os.environ.get(name, "").strip()]
    if missing:
        raise SetupError(f"missing in {REPO / '.env'}: {', '.join(missing)}")
    chat_id = os.environ["TELEGRAM_UPDATES_CHAT_ID"].strip()
    if not chat_id.lstrip("-").isdigit():
        raise SetupError("TELEGRAM_UPDATES_CHAT_ID must be a number")
    return (os.environ["TELEGRAM_UPDATES_BOT_TOKEN"].strip(), int(chat_id),
            os.environ["MACCABIPEDIA_AUTHOR"].strip())


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--check", action="store_true",
                        help="verify .env is complete and the bot can reach the group")
    action.add_argument("--file", type=pathlib.Path,
                        help="file holding the message: Hebrew, links written [words](URL)")
    parser.add_argument("--dry-run", action="store_true", help="print the note, send nothing")
    args = parser.parse_args()

    try:
        token, chat_id, author = load_settings()
    except SetupError as error:
        print(f"STOP: {error}. Setup is in this script's docstring and .env.example.",
              file=sys.stderr)
        return 2

    api = TelegramApi(token)
    if args.check:
        try:
            chat = api.get_chat(chat_id)
        except RuntimeError as error:
            print(f"STOP: the bot cannot reach the group ({error}). Ask a maintainer.",
                  file=sys.stderr)
            return 2
        print(f"ok: posting to '{chat.get('title', chat_id)}' as {author}")
        return 0

    try:
        message = format_message(args.file.read_text(encoding="utf-8"), author)
    except LinkError as error:
        print(f"STOP, nothing sent: {error}", file=sys.stderr)
        return 2
    if not message:
        print(f"nothing to send: {args.file} is empty", file=sys.stderr)
        return 2
    if args.dry_run:
        print(message)
        return 0
    api.send_message(chat_id, message)
    print("sent")
    return 0


if __name__ == "__main__":
    sys.exit(main())
