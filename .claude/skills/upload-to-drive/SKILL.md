---
name: upload-to-drive
description: Use whenever someone asks to upload / put / save files "to the Drive" or "לדרייב" (photos from a chat, crops, reports, scans). Copies them into a new dated subfolder of the one uploads folder on the MaccabiPedia Drive and returns Drive links. Not for a downloaded newspaper page (save_newspaper) or a game video (the upload-game-video skill), which have their own places.
---

# Upload to Drive

Every "upload to the Drive" lands in one place: `<uploads folder>/<YYYY-MM-DD> <name>/`. The Drive is
a local folder that Google Drive for Desktop keeps in sync, so copying a file there uploads it. No
connector is involved (`.claude/drive_research_sources.md`, "Access").

```
uv run python .claude/skills/upload-to-drive/upload_to_drive.py --name "<short Hebrew description>" <files or folders...>
```

- `--name` describes the batch, e.g. `כרטיסים סרוקים (וואטסאפ)`. The date is added for you.
- Sources are **copied**, never moved. To group files, build the folders in the scratchpad first
  (e.g. `חסר בטוח/`, `אולי חסר/`) and pass the folders.
- The script refuses to overwrite, to reuse an existing subfolder, or to write anywhere else.
- It waits for the sync (up to 10 minutes) and prints the folder's link and one link per item.
  `--no-wait` skips the wait.
- More files for a batch you already uploaded today: run it again with a new `--name`. Do not copy
  into the old folder by hand.

## Rules

- Create no folders anywhere else on the Drive, its root included. Do not move or rename what is
  there unless the owner asks for that specific change.
- Files that came through a chat may be temporary. Upload them promptly, then send the link.

## Setup, once per machine

Two variables in the `env` block of `.claude/settings.local.json` (gitignored; new worktrees copy it
from the main clone):

- `MACCABIPEDIA_GOOGLE_DRIVE_ROOT`: the local mount of the Drive, the folder that holds `מכביפדיה_ראשי`.
- `MACCABIPEDIA_DRIVE_UPLOADS_FOLDER`: the uploads folder, as a path relative to that mount. Its name
  stays out of this repo; ask the owner.
