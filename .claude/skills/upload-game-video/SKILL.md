---
name: upload-game-video
description: Use whenever a football game video goes up on the MaccabiPedia YouTube channel and onto its game page, either a new find (an archive copy, a recording someone sent) or a re-host of a deleted video from the Drive backup. One tool, upload_game_video, backs the file up to the Drive under the archive's naming convention, uploads it, adds it to the season playlist and fills the video field. Nothing is uploaded before the maintainer has approved the dry run.
---

# Upload a game video

The conventions behind every name the tool builds (title, playlist, Drive folder and file
name) are in `.claude/maccabipedia_youtube_channel.md`. The tool enforces them, so never
upload through YouTube Studio, `youtube.upload` or by hand-editing the wiki field.

## 1. Check the video before anything

- **It is this game.** Watch enough to be sure: the date, the opponent, the competition
  (a cup game is not a league game), the score on screen or in the commentary. A video
  that settles a disputed score is evidence; tell the maintainer, do not edit the score.
- **It is a whole game or a real summary.** A single goal or a few seconds is not
  `highlights`.
- **The page still needs it.** Read the game page's four video fields (`תקציר וידאו`,
  `תקציר וידאו2`, `משחק מלא`, `משחק מלא2`). The same video already linked from another
  channel is a duplicate, not an upload.

## 2. Dry run

```
uv run python -m maccabipediabot.maintenance.videos.upload_game_video \
  --file "<video>" --wiki-page "משחק:…" --video-type full-match|highlights \
  --drive-root "$MACCABIPEDIA_GOOGLE_DRIVE_ROOT" --dry-run
```

It prints the Drive path, the YouTube title, the playlist and the wiki field, and changes
nothing. What it refuses, and what to do:

| Refusal | Do |
|---|---|
| field already set | another video of that type is linked: `--slot 2`, or ask the maintainer whether the old one is broken |
| no Drive folder rule | European games and friendlies: pick the existing folder in the archive and pass `--drive-dir` |
| `--drive-root` is required | the local mount of the shared Drive, the folder holding `מכביפדיה_ראשי` |
| cannot read the teams / neither side is Maccabi | the page title is off; fix the page first (`.claude/maccabipedia_structure_knowledge.md`, game page moves) |

## 3. Get the maintainer's OK

Show the four lines from the dry run: Drive path, title, playlist, field and page, each
page as a link. The OK covers this one video. YouTube allows about 6 uploads a day
(1,600 of 10,000 quota units each), so plan a batch across days.

## 4. Run it

Drop `--dry-run`. A 2 GB file takes about 20 minutes, so run it in the background. The
order is Drive backup → YouTube → playlist → wiki field; the local file is kept.

- **"owns no YouTube channel"**: the saved login is for the wrong account. Run
  `uv run python -m maccabipediabot.maintenance.videos.youtube.auth`, and have the
  maintainer sign in with the Gmail that manages the brand and then pick MaccabiPedia.
  Nothing was copied or uploaded.
- **Upload succeeded, wiki step failed**: the log prints the exact
  `update_wiki_video_field` command that finishes the job. Run it; do not upload again.

## 5. Look at it

- The game page shows the video (Cargo `Games_Videos` has the URL).
- About an hour later, check the video on YouTube: processing finished, still public, no
  copyright block or region restriction. If YouTube blocked it, clear the wiki field and
  tell the maintainer. The Drive backup stays.

## 6. Tell the group

A video on a game page is a change to the live wiki: announce it in the Updates group as
`CLAUDE.md` describes (one message for the whole batch, with links to the pages).
