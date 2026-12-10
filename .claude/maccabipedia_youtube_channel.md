# MaccabiPedia YouTube Channel

Our channel — used to host Maccabi Tel Aviv match videos referenced from the wiki: new finds (an archive copy, a donated recording) and re-hosts of videos deleted from an external channel (see `find_broken_videos.py`).

This doc captures the conventions that aren't obvious from the code: title format quirks (BIDI), brand-account OAuth gotchas, and the Google Drive backup folder layout. Keep it current when the upload workflow changes — the next operator will read it first. The step-by-step procedure, approvals included, is the `upload-game-video` skill (`.claude/skills/upload-game-video/SKILL.md`).

## Upload-video workflow

One tool does both a new upload and a restore: `upload_game_video`. It backs the file up to the Drive, uploads it, adds it to the season playlist, and sets the video field on the game page.

1. **Auth**, once (the OAuth app is published, so the token does not expire weekly):
   ```
   uv run python -m maccabipediabot.maintenance.videos.youtube.auth
   ```
   Open the printed URL, sign in with the Gmail that **manages the MaccabiPedia brand**, then pick **MaccabiPedia** on the next screen. Any other account is rejected by the token verifier, including a MaccabiPedia Gmail that is not the brand manager.

2. **Dry-run first**: prints the Drive path, title, playlist and wiki field without copying, uploading or editing:
   ```
   uv run python -m maccabipediabot.maintenance.videos.upload_game_video \
     --file "<video>.mp4" \
     --wiki-page "משחק:DD-MM-YYYY …" \
     --video-type full-match|highlights \
     --drive-root "$MACCABIPEDIA_GOOGLE_DRIVE_ROOT" \
     --dry-run
   ```
   `--drive-root` is the local mount of the shared Drive (the folder holding `מכביפדיה_ראשי`); it defaults to `$MACCABIPEDIA_GOOGLE_DRIVE_ROOT`.

3. **Real run**: drop `--dry-run`. Order: Drive backup → YouTube upload → playlist → wiki field.

Options:
- `--slot 2` fills `משחק מלא2` / `תקציר וידאו2` when the first field already holds another video. The tool refuses a filled field and never overwrites a link.
- `--drive-dir <folder>` backs up into that folder instead of the conventional one. It is needed for competitions with no folder rule (European games, friendlies); the file name still follows the convention.
- A file that already lives in the Drive video tree (a restore) is not copied again.

All game metadata (season, competition, stage, opponent, scores) is read from the wiki page; the home side comes from the page title. The local file is kept after the backup. Scope: football only.

Channel: https://www.youtube.com/@MaccabiPedia

## Video Metadata Conventions

- **Titles:** `עונת [YEAR] [COMPETITION] [ROUND] מכבי תל אביב - [OPPONENT] ([OPPONENT_SCORE]-[MACCABI_SCORE]) [TYPE]`
  - Score is in parentheses at the end, digits **stored reversed** (opponent's goals first). YouTube's BIDI renderer flips digit order inside parens in RTL context, so storing `(2-0)` displays as `(0-2)` — and Hebrew readers interpret `Maccabi - Hapoel (0-2)` as Maccabi=0, Hapoel=2, which is the intended semantics.
  - TYPE: `משחק מלא` for full match, `תקציר` for highlights
  - Example: `עונת 2008-09 גביע המדינה סיבוב ט מכבי תל אביב - הפועל תל אביב (2-0) תקציר` (Maccabi lost 0-2; displayed as `(0-2)`)
  - Competition: use the name from the wiki page (`ליגת העל`, `ליגה לאומית`, `גביע המדינה`, `גביע הטוטו`, `ליגת האלופות`, `ליגה האירופאית`, `גביע אירופה למחזיקות גביע`)
- **Description:** the wiki game-page URL, **URL-encoded** so YouTube auto-linkifies it (YouTube's linkifier is unreliable with non-ASCII URLs). Example: `https://www.maccabipedia.co.il/%D7%9E%D7%A9%D7%97%D7%A7:...`
- **Tags:** empty
- **Category:** Sports (ID 17)
- **Privacy:** public

## Playlists

One playlist per season: `מכביפדיה | עונת YYYY/YY` (e.g. `מכביפדיה | עונת 2001/02`).

**Every uploaded video is added to its season playlist.** If a season playlist doesn't exist yet, create it (public) before adding the video.

## Google Drive Video Backup Structure

All paths below are relative to `$MACCABIPEDIA_GOOGLE_DRIVE_ROOT/מכביפדיה_ראשי/וידאו/`.

### Football (כדורגל)
```
כדורגל/עונות/עונת [YEAR]/[COMPETITION]/[ROUND]/[תקציר|משחק מלא]/[filename]
```

Domestic competitions (Hebrew names, Hebrew filenames):
- `ליגה לאומית/מחזור [N]/תקציר|משחק מלא/`
- `גביע המדינה/סיבוב [X]/תקציר|משחק מלא/` (also `שמינית גמר`, `רבע גמר`, `חצי גמר`, `גמר`)
- `גביע הטוטו/מחזור [N]/תקציר|משחק מלא/`

European competitions (English round names, English filenames):
- `Europa League/[Round]/[Team1 Score-Score Team2]/Full Match|Highlights/`
- `Champions League/[Round]/[Team1 Score-Score Team2]/Full Match|Highlights/`
- `Cup Winner's Cup/[Round]/[Team1 Score-Score Team2]/Full Match|Highlights/`

Note: the league folder is `ליגה לאומית` in every season, also after 1999 when the wiki and YouTube call the competition `ליגת העל`.

**File name** (what `upload_game_video` writes; older files in the archive vary):
```
עונת [YEAR] [COMPETITION] [ROUND] [HOME] [AWAY_SCORE]-[HOME_SCORE] [AWAY] [משחק מלא|תקציר].mp4
```
- HOME/AWAY in the order of the game page title (home team first). COMPETITION is the wiki name (`ליגת העל`, not the folder name).
- Score digits away-first, the same reversal as the YouTube titles: a 3-0 home win is `0-3`. The archive's `עונת 2003-04 ליגת העל מחזור 20 מכבי תל אביב 0-3 הפועל תל אביב משחק מלא.mp4` is that game.
- A `"` in a name is written `''` (Windows file names cannot hold `"`).

### Basketball (כדורסל)
```
כדורסל/[YEAR]/[competition]/
```
Only `2000-01/suproleague/` confirmed so far.

### Volleyball (כדורעף)
Files directly under `כדורעף/` named `כדורעף - [DD-MM-YYYY] [teams] - [competition]`

Formats found: `.webm`, `.mp4`, `.m4v`, `.mkv`, `.flv`

## OAuth Credentials

- Client secret: `~/.config/maccabipedia/youtube_client_secret.json`
- Token (reusable): `~/.config/maccabipedia/youtube_token.json`
- Scopes: `youtube.upload` + `youtube` (the second is needed to create playlists and add items to them)
- Auth: `uv run python -m maccabipediabot.maintenance.videos.youtube.auth`. The local callback uses a free port the OS picks, because a fixed port (8080) is often taken on the dev machine.

**IMPORTANT:** @MaccabiPedia is a **Google Brand Account**. Sign in with the Gmail that manages the brand, then pick MaccabiPedia on the account/channel screen. Any other account (a personal one, or a MaccabiPedia Gmail that is not the brand manager) gives a token whose `channels().list(mine=True)` returns 0 items; `youtube_client()` stops there with "owns no YouTube channel" before anything is uploaded.

**Token expiry:** the OAuth app is published (Production), so the refresh token does not expire after 7 days as it did in Testing mode.

## YouTube-only upload

`uv run python -m maccabipediabot.maintenance.videos.youtube.upload --file … --title … --playlist … --description …` uploads and adds to the playlist, with no Drive backup and no wiki edit. Use `upload_game_video` for game videos; this is for anything else.

## API Quota

YouTube Data API default quota: **10,000 units/day**. Each upload costs 1,600 units, and a playlist insert/add costs 50 — so ~6 uploads per day max before the quota resets.

## Useful Commands (no API key needed)

List recent videos:
```
yt-dlp --flat-playlist --print "%(title)s | %(id)s" "https://www.youtube.com/@MaccabiPedia/videos"
```

List all playlists (title + ID):
```
yt-dlp --flat-playlist --print "%(title)s | %(id)s" "https://www.youtube.com/@MaccabiPedia/playlists"
```
