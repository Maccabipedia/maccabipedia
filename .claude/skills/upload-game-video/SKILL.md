---
name: upload-game-video
description: Use whenever a game video file (football, basketball or volleyball) goes up on the MaccabiPedia YouTube channel and onto its game page, either a new find (an archive copy, a recording someone sent) or a re-host of a deleted video from the Drive backup, including the Drive backup of that file. Not for linking a video that already lives on another channel (club or EuroLeague channels, .claude/basketball_videos.md). Nothing is uploaded before the maintainer has approved the dry run.
---

# Upload a game video

The conventions behind every name the tool builds (title, playlist, Drive folder and file
name) are in `.claude/maccabipedia_youtube_channel.md`. The tool enforces them, so never
put a game video up through YouTube Studio, `youtube.upload` or by hand-editing the wiki
field.

## 1. Check the video before anything

- **It is this game.** Sample frames (`ffmpeg -ss <seconds> -i <file> -frames:v 1 f.png`,
  then Read the image) at the start, a few points in, and the end: the kit colours, the
  opponent, a scoreboard or caption, the date if shown. Check the date, the opponent and
  the competition (a cup game is not a league game) against the page. If the frames
  cannot settle it, ask the maintainer. A video that settles a disputed score is
  evidence; tell the maintainer, do not edit the score.
- **It is a whole game or a real summary.** A single goal or a few seconds is not
  `highlights`.
- **The page still needs it.** Read the game page's four video fields (`תקציר וידאו`,
  `תקציר וידאו2`, `משחק מלא`, `משחק מלא2`). The same video already linked from another
  channel is a duplicate, not an upload.

## 2. Dry run

```
uv run python -m maccabipediabot.maintenance.videos.upload_game_video \
  --file "<video>" --wiki-page "משחק:…|כדורסל:…|כדורעף:…" --video-type full-match|highlights \
  --drive-root "$MACCABIPEDIA_GOOGLE_DRIVE_ROOT" --dry-run
```

It prints the Drive path, the YouTube title, the playlist and the wiki field, and changes
nothing. What it refuses, and what to do:

| Refusal | Do |
|---|---|
| field already set | another video of that type is linked: `--slot 2`, or ask the maintainer whether the old one is broken |
| no Drive folder rule | football only (European games): find the existing folder in the archive and pass its absolute path as `--drive-dir` (it must be inside the Drive video tree) |
| required field `שלב במפעל` is empty | most football friendlies and some old league games have no stage; the title needs one, so the tool cannot take them yet. Report it to the maintainer |
| `--drive-root` is required / no `מכביפדיה_ראשי` folder under the Drive root | pass the local mount of the shared Drive, the folder that holds `מכביפדיה_ראשי` |
| cannot read the teams / neither side is Maccabi | the page title is off. Stop and report it to the maintainer; moving a game page is a separate change |
| YouTube title over 100 characters | YouTube refuses it. Tell the maintainer; a shorter stage or competition name on the page is their call |

## 3. Get the maintainer's OK

Show the dry run's `drive`, `title`, `playlist` and `wiki field` lines, with the game page
as a link. The OK covers this one video. YouTube allows about 6 uploads a day (1,600 of
10,000 quota units each), so plan a batch across days.

## 4. Run it

Drop `--dry-run`. A 2 GB file takes about 20 minutes, so run it in the background. The
order is Drive backup → YouTube → playlist → wiki field; the local file is kept.

- **"owns no YouTube channel"**: the saved login is for the wrong account. Run
  `uv run python -m maccabipediabot.maintenance.videos.youtube.auth`, and have the
  maintainer sign in with the Gmail that manages the brand and then pick MaccabiPedia.
  Nothing was copied or uploaded.
- **Any failure after the log says `Uploaded https://www.youtube.com/watch?v=…`**: the
  video is already public. Never re-run the tool, which would upload a second copy. If
  the wiki step failed, the log prints the exact `update_wiki_video_field` command that
  finishes the job. If the playlist step failed (quota), the tool logs it and still fills
  the wiki field; add the video to the playlist by hand the next day.

## 5. Look at it

- The game page shows the video. Cargo has the URL: `Games_Videos` for football, `Basketball_Games` / `Volleyball_Games` (`FullGameVideo`, `HighlightsVideo`, …) for the others.
- About an hour later, check the video: `videos().list(part="status,processingDetails,contentDetails")`
  through `youtube_client()`, or YouTube Studio → Content → Restrictions. Processing
  finished, still public, no copyright claim or region restriction.
- If YouTube blocked it, tell the maintainer. Clearing the wiki field and making the video
  private are writes that need their OK. The Drive backup stays.

## 6. Tell the group

A video on a game page is a change to the live wiki: announce it in the Updates group as
`CLAUDE.md` describes (one message for the whole batch, with links to the pages).
