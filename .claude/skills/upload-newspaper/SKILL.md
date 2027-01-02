---
name: upload-newspaper
description: Use whenever a newspaper scan goes up on MaccabiPedia, in any sport. That covers a new clip for a game, a new version of an uploaded file (a better crop), several pieces for one game, or a piece with no game page (a youth team's title, a club piece). You crop the Maccabi article by eye, never a whole page. The upload_newspaper tool builds the name and page text from strict params and refuses a cut edge, a broken cap or a bad date. Nothing goes up before the `wiki-reviewer` agent has seen the before/after; a person sees it only for the cases step 5 names.
---

# Upload a newspaper clip

The rules and their reasons are in `rules.md` next to this file. Read a section there
when a step points to it. The tool enforces them, so never upload by hand, through MCP
`upload_file` or with pywikibot.

## 1. Find all of the game's coverage

Find every piece first, then decide which ones to upload (`rules.md`, "Find all of the
game's coverage"):
- The scan: `.claude/newspaper_archives.md`, which covers the search script and which
  archive has what.
- A page you fetched or were given: `save_newspaper` files it in the archive on the Drive and
  prints its path; crop from that path. Never pick a folder for it yourself
  (`newspaper_archives.md`, "Saving a downloaded page").
- On the page: continuation notes (`(המשך בעמוד N)`, `(סוף בעמוד אחרון)`), the facing
  page of a spread, a second headline in the same block, a story from the opponent's
  side, a box just below the article, a column that ends mid-word.
- The rest of the issue: `search_newspaper_archive --date … --terms <opponent>`.

Write the list down, including the pieces you won't upload and the ones the archive
doesn't have.

## 2. Pick what goes up

- **No game page at all?** A youth or children's team, a club piece: never tie it to an
  unrelated senior game. Use `--no-game-because "<why>" --about "<article>" --description
  "<what it is>" --classification אחר` in place of the game params; there is no cap or
  tier (`rules.md`, "A piece with no game page at all"). The crop steps below still apply,
  and `--replace "<file>"` uploads a better version of one.

- **Count** what the game already has, before you crop anything. Run the tool with the
  game params and no image. It prints the game page, the file name it would build, and
  every newspaper already linked against the cap. A game at its cap needs a swap
  decision from the maintainer, or their yes to one more clip, before a new crop.
- **Cap by tier** (`--tier`, the maintainer decides): regular **3**, iconic **6**, old-international **10** (any international game before 2000: no need to ask),
  legendary **9**. More candidates than room? Show them to the maintainer as pictures
  and let them choose, or ask whether the game is a higher tier. The opponent's press
  (`FOREIGN_PAPERS`) has its own cap of **6**, outside the tier's.
  When the owner says yes to one clip on top of the cap (it is the only proof of a value on
  the page), pass `--over-cap-ok '<who>, DD-MM-YYYY: <why>'` (a role, not a real name). The
  yes is for that clip only; don't pick a higher tier to make room. If they said it before
  seeing the crop, show them the before/after (step 5).
- **League table:** a file of its own, outside the cap
  (`--classification "טבלת ליגה"`; `rules.md`, "League tables").
- **One image per article.** Anything with its own headline in another area of the
  page is its own file; sub-headlines under the article's own headline stay with it. A box
  score, a table or a photo caption stays with its report. Keep the group table, but
  blank the items about other games in the group.
- **Pick the `--classification` for each file on its own, from what that file shows**
  (`rules.md`, "`סיווג`"). Don't copy it from the report that ran beside it:
  - Article text about the game, published after it: `סיקור משחק`.
  - Only photos and their captions, no article text, published after the game:
    **`רגע ממשחק`**. That holds even when it ran next to the report, and for several photos
    joined into one file.
  - Anything published before the game, a photo too: `לקראת משחק`.
  - If you're about to describe a file as `תמונה - …`, it is a `רגע ממשחק`, not a
    `סיקור משחק`. In basketball 1976/77, 108 photos went up as `סיקור משחק` because this
    step was skipped.

## 3. Crop by eye, into a spec

For each piece, write a crop spec (format at the top of `newspaper_crop.py`), in
original-scan pixels:
- Work from the archive's highest-resolution render (`pdftoppm -r 200`), not a
  downsized copy.
- Get the coordinates from a page map. It draws the detected rules in blue over a grid
  in scan pixels, and `--region` zooms in on one area:
  `uv run python -m maccabipediabot.maintenance.papers.newspaper_pagemap scan.jpg map.jpg --step 50 --region x0 y0 x1 y1`
- Cut along the page's own rules and gutters. Keep the page's layout: one box around the
  article, and every column, photo, table and paragraph stays where it is on the page.
  Remove what isn't Maccabi by blanking it along the rules that bound it, never by moving
  a piece (`rules.md`, "Keep the page's layout"). Use `wipe` polygons for slanted rules.
- Only when the whole page is the Maccabi story, keep the whole page, minus ads.
- When Maccabi gets fewer than 3 sentences in a round-up, too few to crop on their own,
  keep the item and mark the Maccabi text with a yellow highlighter: the spec's
  `highlight` key, one stroke per line, built with `newspaper_lines` (`rules.md`, "A
  short Maccabi item inside a round-up").

## 4. Dry run, until the tool passes

```
uv run python -m maccabipediabot.maintenance.papers.upload_newspaper \
    --sport כדורסל --paper "ידיעות אחרונות" --publish-date 30-10-1998 \
    --classification "סיקור משחק" --opponent "הכוכב האדום בלגרד" --game-date 29-10-1998 \
    --orig scan.jpg --spec crop.json [--description "תגובות קטש"] [--tier iconic]
```

- The main report has no `--description`. Every other piece from the same paper and day
  gets a short Hebrew description of what it is, never a number.
- Set `--classification` again on every run; the example above is a report. A photo from
  the same paper and day keeps the paper and dates but changes the classification:
  `--classification "רגע ממשחק" --description "לו סילבר חוסם את סטיב קפלן"`. The
  classification already says it is a photo, so the description doesn't start with `תמונה`.
- **REFUSED** means fix the spec or a param, then run again. Don't silence a check:
  - `--accept-edge` is only for an edge that really is a rule, a frame line or a seam.
  - `--blanks-read <edge>`, one per edge, is only after you've zoomed into what that blank covers.
  - `--whole-page-because` is only for a page that is all Maccabi, a crop that is only the
    Maccabi article itself (its own box score, photo and sidebars included) and still fills more than half
    the page, or a National Library clip that keeps over half of itself (`rules.md`, "Whole
    page" and "Volleyball"). Name the article in the reason.
- "was deleted by an admin before" means ask the owner. After a yes for that file, pass it as
  `--deleted-name-ok '<who>, DD-MM-YYYY: <why>'` (a role, not a real name). That yes
  is the ask: the crop then gets the normal review of step 5, with no second question.
- Open the `.preview.jpg` and read it zoomed in: all four sides, and every blank.

## 5. Have it reviewed, then upload

1. Give the `wiki-reviewer` agent the `.before_after.jpg` from each dry run: the scan with
   the kept area outlined, with the crop next to it. It checks the crop against `rules.md`
   and the game it is filed under. Fix what it finds.
2. A person sees the before/after first only when: you used an override flag
   (`--accept-edge`, `--blanks-read`, `--whole-page-because`; not `--whole-page-because` on a
   crop that is only the Maccabi article, whose size is not the maintainer's question), the
   crop has to take in another article, the clip replaces one already
   on the page, the game needs a tier above regular (old-international needs no ask), or most
   of the piece is not about Maccabi (the opponent's celebration is one case). Put those in
   one report; they
   answer by picture, not by reading text.
3. `--apply` on **one** file. Open it on the wiki.
   `--apply` ends with `verify_page` on the game page and the file. Exit 1 with `UPLOADED, BUT`
   means the file is up and something shows wrong: fix what it names (a thumbnail that answers
   404 comes with the fix) and run `verify_page` again, not the upload.
4. Then the rest, one run per file. To fix a file the bot already uploaded, use
   `--replace "<existing name>"`, which uploads a new version under the same name.
5. Tell Oren what changed (CLAUDE.md, "Telling the Updates Group What Changed").
