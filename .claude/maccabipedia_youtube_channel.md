# MaccabiPedia YouTube Channel

Our channel — used to host Maccabi Tel Aviv match videos referenced from the wiki: new finds (an archive copy, a donated recording) and re-hosts of videos deleted from an external channel (see `find_broken_videos.py`).

This doc captures the conventions that aren't obvious from the code: title format quirks (BIDI), brand-account OAuth gotchas, and the Google Drive backup folder layout. Keep it current when the upload workflow changes — the next operator will read it first. The step-by-step procedure, approvals included, is the `upload-game-video` skill (`.claude/skills/upload-game-video/SKILL.md`).

## Upload-video workflow

One tool does both a new upload and a restore: `uv run python -m maccabipediabot.maintenance.videos.upload_game_video`. In this order, it backs the file up to the Drive, uploads it, adds it to the season playlist, and sets the video field on the game page. The steps and the approvals around it are in the `upload-game-video` skill; this section is the reference.

`--drive-root` is the local mount of the shared Drive (the folder holding `מכביפדיה_ראשי`); it defaults to `$MACCABIPEDIA_GOOGLE_DRIVE_ROOT`. `--dry-run` prints the Drive path, title, playlist and wiki field and changes nothing.

Options:
- `--slot 2` fills `משחק מלא2` / `תקציר וידאו2` when the first field already holds another video. The tool refuses a filled field and never overwrites a link.
- `--drive-dir <folder>` backs up into that folder instead of the conventional one; it must be an absolute path inside the Drive video tree. It is needed for competitions with no folder rule (European games); the file name still follows the convention. A game with an empty `שלב במפעל` (most friendlies) is refused, because the title needs the stage.
- A file that already lives in the Drive video tree (a restore) is not copied again.

All game metadata (season, competition, stage, opponent, scores) is read from the wiki page; the home side comes from the page title. The local file is kept after the backup. Every sport: the page prefix (`משחק:`, `כדורסל:`, `כדורעף:`) picks the template, fields, title form, playlist and Drive tree.

Channel: https://www.youtube.com/@MaccabiPedia

## Video Metadata Conventions

- **Titles:** `עונת [YEAR] [COMPETITION] [ROUND] מכבי תל אביב - [OPPONENT] ([OPPONENT_SCORE]-[MACCABI_SCORE]) [TYPE]`
  - Basketball and volleyball add the sport after the season: `עונת 2000-01 כדורסל סופרוליג שלב ראשון - מחזור 12 מכבי תל אביב - אוסטנדה (79-96) משחק מלא`. Football titles have no sport word.
  - Score is in parentheses at the end, digits **stored reversed** (opponent's goals first). YouTube's BIDI renderer flips digit order inside parens in RTL context, so storing `(2-0)` displays as `(0-2)` — and Hebrew readers interpret `Maccabi - Hapoel (0-2)` as Maccabi=0, Hapoel=2, which is the intended semantics.
  - TYPE: `משחק מלא` for full match, `תקציר` for highlights
  - Example: `עונת 2008-09 גביע המדינה סיבוב ט מכבי תל אביב - הפועל תל אביב (2-0) תקציר` (Maccabi lost 0-2; displayed as `(0-2)`)
  - Competition: use the name from the wiki page (`ליגת העל`, `ליגה לאומית`, `גביע המדינה`, `גביע הטוטו`, `ליגת האלופות`, `ליגה האירופאית`, `גביע אירופה למחזיקות גביע`)
- **Description:** the wiki game-page URL, **URL-encoded** so YouTube auto-linkifies it (YouTube's linkifier is unreliable with non-ASCII URLs). Example: `https://www.maccabipedia.co.il/%D7%9E%D7%A9%D7%97%D7%A7:...`
- **Tags:** empty
- **Category:** Sports (ID 17)
- **Privacy:** public

## Playlists

One playlist per season and sport. Football: `מכביפדיה | עונת YYYY/YY` (e.g. `מכביפדיה | עונת 2001/02`), unchanged. Basketball and volleyball: `מכביפדיה כדורסל | עונת YYYY/YY`, `מכביפדיה כדורעף | עונת YYYY/YY`.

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

Two football folders hold videos that belong to no single game: `כדורגל/שחקנים/` (player
compilations) and `כדורגל/עונות/מיוחדים/` (special moments and general compilations).

### Basketball (כדורסל) and Volleyball (כדורעף)
New backups (what `upload_game_video` writes) mirror the football tree, with the wiki's competition and stage names as folders and the same file name:
```
כדורסל/עונות/עונת [YEAR]/[COMPETITION]/[ROUND]/[תקציר|משחק מלא]/[filename]
כדורעף/עונות/עונת [YEAR]/[COMPETITION]/[ROUND]/[תקציר|משחק מלא]/[filename]
```
Older files stay where they are: basketball has only `כדורסל/2000-01/suproleague/`; volleyball files sit directly under `כדורעף/`, named `כדורעף - [DD-MM-YYYY] [teams] - [competition]`.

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
