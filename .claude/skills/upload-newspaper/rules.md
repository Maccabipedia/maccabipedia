# Newspaper upload rules: the reasons behind the tool

Reference for the `upload-newspaper` skill (`SKILL.md` next to this file). The tool
`maintenance/papers/upload_newspaper.py` enforces most of these; a new rule goes into
the tool and its tests first, then gets a line here.


File-page text, football version, as the tool writes it (it matches the existing files).
Basketball uses `{{תיוג עיתוני כדורסל}}` and volleyball `{{תיוג עיתוני כדורעף}}`, with the
same params.

```
{{תיוג עיתונים
|שם עיתון=דבר
|תאריך פרסום=14-09-1978
|סיווג=סיקור משחק
|שיוך משחק=משחק:13-09-1978 מכבי תל אביב נגד אנדרלכט - ידידות
}}
```

- **How many, by tier** (`--tier`, which the maintainer decides; the default is regular):
  - **regular**: up to **3** newspaper files.
  - **iconic**: up to **6**.
  - **legendary**: up to **9**.
  - **old-international**: up to **10**, for any international game before 2000 (friendly,
    Intertoto, European or Asian cup). Press from those years is rare, so every clip that
    adds something goes up: a photo, a line-up or a report the other
    clips lack. Skip only a clip that repeats what the game already has, and stop at 10.
  - **The opponent's own press** (`FOREIGN_PAPERS`, up to **6** per game: a Swiss paper on a game against a
    Swiss club, and so on) has its own cap, **outside the tier's** both ways: it goes
    up even on a full game, and it never takes an Israeli clip's place. The maintainer
    wants the opponent's view on every international game. That is the opponent's press on
    the game itself; a story where Maccabi is not the subject (their hotel, their ticket
    sales) follows its own ruling in `.claude/data_rulings.md`. Its file name keeps the
    paper's own masthead name.
  The tier cap counts every Israeli newspaper file linked to the game, whatever its `סיווג`,
  whether it was already on the wiki or is newly uploaded. The tool counts them,
  including files linked through an old redirect title. Pick the most informative
  ones (the full match report and lineups first). Ask the maintainer when a game might
  be a higher tier.
- **Upload the Maccabi item, not the page.** Crop the scan to the article about the
  game: its headline, its columns, its photo and caption, and nothing else on the page.
  That is how the uploaders to follow (`אורן המתעפץ`, `Kosh`) built the ~4,600 files
  they uploaded across all three sports. Their median file is 0.5–0.7 megapixels, and
  old papers usually come out 350–850 px wide. Measured 2026-10 on every file that
  carries the three tagging templates. The shapes they use:
  - **A full report:** the headline plus every column of the article. When the columns
    wrap around other stories, blank those stories and leave every column where it
    is (see "Keep the page's layout" below). One article means one headline. A piece
    with its own headline (and often its own byline or frame) that sits in a different
    area of the page is a separate article
    and becomes its own image: an interview box, a columnist's frame, reactions. When
    it sits right beside the report in one block (e.g. an interview under the
    report's banner), keep the block as one image.
    A box score, a side table or a photo caption has no headline of its own, so it
    stays with the report. The group or league table stays too (a volleyball or basketball league table
    is a file of its own: "League tables"), but a short item on
    another game in the group (e.g. Real–Bosna next to a Maccabi report) is blanked:
    keep the table, drop the other game.
    A small box sitting inside the article, with the article's own text around it (a
    teaser for another story, a small result box), stays. A whole other story inside
    the box (one with its own headline that the columns wrap around) is blanked where
    it sits. The hole that leaves
    is accepted, and it is never a reason to move a piece.
    Bullets and sub-headlines under the article's own headline (same frame or byline)
    are part of it and stay. A list stops before the next bullet on another sport.
    A wide headline over the article and unrelated items: keep the headline and the
    article, blank the rest, even when that leaves a large white area. An L-shaped
    article with a blanked corner is fine.
    An article on another game that names Maccabi only in its results line is kept
    whole. A few Maccabi lines inside another sport's box: that item only. A
    multi-sport schedule box: the box title and the Maccabi sport's paragraph only.
    **A frame shared with a foreign item** (one red frame around the report and an
    NBA item beside it): cut around the article along the gutter between them, so the
    frame stays open on the side where it runs on. Never keep the whole frame with the
    foreign item blanked; that file comes out mostly white.
  - **A round-up or preview column** (all of the round's games in one item): the whole
    item, every game in it, from its headline to its end, with its photo (even one of
    another team), table and team-of-the-round box. Blank only what has its own
    headline or belongs to another sport or to the women's league. The maintainer chose
    this on 2026-11-13 over cutting down to the Maccabi paragraph, after seeing five
    round-ups cut both ways. When the headline sits far above, ask the maintainer
    whether to take that tall clip. Oren often marks the Maccabi lines with a yellow
    highlighter.
  - **A Maccabi mention inside an article about something else** (a columnist's notes
    on a national-team game, split into sub-items by `● ■ ●`, one of which names a
    Maccabi team in a sentence or two): keep the block it sits in whole, photo included,
    and mark the Maccabi lines with the highlighter (next bullet). Don't carve the
    sub-item out of the column by blanking everything around it. A sub-item that wraps
    around a photo then comes out as three scraps with a large white hole in the middle
    of the text. The maintainer rejected exactly that on 2026-12-10 (`חדשות הספורט
    16-03-1961 אחר קבוצת הילדים מכבי שמעון אוספת כדורים במשחק הנבחרת`, replaced by the
    highlighted block). A blank is for a whole other story with its own headline, never
    for the rest of the article that holds the Maccabi lines.
  - **A short Maccabi item inside a round-up** (fewer than 3 sentences on Maccabi, too
    short to find at a glance in the clip): mark the Maccabi text with the highlighter,
    through the spec's `highlight` key. That is what Oren did by hand in Photoshop:
    brush `#ffdd00` at 20% opacity (Davar 08-04-1955, `לקראת משחק כדורסל מכבי חיפה
    (09.04.1955)`, the reference file). The tool's marker matches it: 25% multiplied,
    which comes to the same RGB(253, 246, 195) on a greyer scan and keeps the ink black.
    Approved by Oren 2026-11-16 on `ידיעות אחרונות 28-04-1963 סיקור משחק כדורסל כפר
    מנחם (26.04.1963)`.
    - **What to mark:** the Maccabi text only, from the first Maccabi word to the end of
      its sentence. Start at the sentence that names the club ("מכבי תל-אביב …"), not at
      a later "התל-אביבים", so a reader sees the name in yellow. Leave the next item
      unmarked even when it shares the line ("27:101. | בני משמר העמק").
    - **One stroke per text line**, with a thin white gap between lines. A single box
      over the paragraph reads as a patch, not a marker.
    - **Building the strokes:** `uv run python -m maccabipediabot.maintenance.papers.newspaper_lines scan.jpg x0 y0 x1 y1`
      on the column prints each line's ink box, a ready `stroke`, and its words as x
      ranges. Copy the strokes of the marked lines. Hebrew runs right to left, so on the
      first line, set the stroke's right end (x1) in the gap just right of the first
      Maccabi word. On the last line, set its left end (x0) in the gap after the last
      Maccabi word (the full stop included).
    - **Check it** in the `.preview.jpg` zoomed in: the stroke starts and stops between
      words, and every marked line has its own band.
    - **Adding a marker to a file already on the wiki:** use the wiki file as `--orig`
      with one piece covering all of it, plus the `highlight` key, and `--replace` it.
      That keeps 100% of the "scan", so give `--whole-page-because` (the file is already
      the cropped item; only the marker is added) and a `--comment` saying a marker was
      added, since the default comment says it was re-cropped.
  - **A table:** the table and its header only (`טבלת ליגה`).
  - **A photo:** the photo with its caption, classified `רגע ממשחק` (see "`סיווג`"). A
    game photo that stands apart from the article (another spot on the page, or another
    library clip) is its own file, even when the article went up from the same paper and
    day (Maariv 8.11.1976, uploaded that way by `אורן המתעפץ`). A photo that sits inside
    the article's block and was cropped with it stays in the report's file, which is
    `סיקור משחק`.
  - **The only time a whole page is right:** a page or spread that is entirely the
    game's coverage under one frame or banner (and even then a separately headlined
    piece inside it can still go up on its own when the cap allows), of any era: a
    title win, a derby, a 1969 Asia Cup report, a jubilee spread. Even then, crop off ads and other sections. Never upload a page where
    Maccabi is one item among others. The reader has to hunt for it, and the file is
    10–20 times larger than it needs to be.
  - **A big article is still an article crop.** When the crop is only the Maccabi article
    itself (headline, body, its own box score, photo and sidebars) and that still fills more
    than half the page, upload it as cropped with `--whole-page-because` naming the
    article. Its size is not a question for the maintainer: on 2026-12-24 he
    asked twice why such crops were brought to him at all. On its size, ask him only
    when the crop would have to take in another article; the other cases in SKILL.md
    step 5 (another override flag, a replaced clip, a higher tier) still go to him.
  Crop from the archive's highest-resolution render (`pdftoppm -r 200`), and don't
  shrink the crop to match the widths above. Those come from smaller sources, and
  small print has to stay readable. A 200-dpi article crop is around 1,000–1,400 px
  wide and under 1 MB, far below a full spread's 3,850 px. Find the
  article with the text layer (`pdftotext -bbox`, see `.claude/newspaper_archives.md`),
  then open the crop and read it before uploading.
  **Keep the page's layout.** Every kept item stays where it was on the page: the
  columns, the photo, the table, the box score, the ratings line that runs on into the
  next column. Build the crop as one box around the article and remove the rest by
  blanking it. Never move a piece to a new spot on the canvas to close a gap or make the
  clip more compact. That holds even inside one column: a paragraph stays at its own
  height under the headline, with a blanked item above it. The
  maintainer asked for this on 2026-11-11, after a Yedioth round-up came out with the
  photo moved beside the text and the ratings tail moved under its column ("we keep the
  original place of the items, just cut out stuff"). One case uses more than one piece:
  slices of a tilted block follow the drifting rule, each pasted at its own offset, so
  the layout still holds. An article that runs onto another page (`(סוף בעמוד אחרון)`,
  `(המשך מעמוד ראשון)`) is two files, with or without a headline on the continuation,
  and even when both pages are in one scan: the first part is the report, and the
  continuation gets a description (`המשך מעמוד ראשון`). Stacked, the two parts read as
  two clips glued together (maintainer, 2026-11-13, Hadashot HaSport 8.11.1976). Both
  files count against the game's cap.
  **Cut along the page's own separators.** A newspaper page is divided into areas by
  solid rules, dotted or dashed rules, photo frames, boxes and the white gutters
  between columns. Find those first, then build the crop from whole areas: the
  article's areas are kept, and every other area is dropped or blanked. Each kept edge
  should run along a separator or through empty gutter. Each blank edge should run
  along the rule that bounds the neighbouring story. A coordinate picked by eye in
  the middle of a text block is how a crop clips a headline's descenders or leaves a
  dash of the next story's rule at the bottom. The tool (`newspaper_crop.py`) checks
  every edge and says why. The thresholds live in the code, not here:
  - **cuts_ink:** a letter or photo continues on both sides of the cut. It is tested
    before trusting a nearby rule, since a cut 20 px above a rule still slices the line
    above it. One cut letter on a long edge counts. A rule running along or across the
    cut does not.
  - **off_rule:** a blank edge in plain gutter can hide whole lines of the article
    without cutting a letter. Zoom in, then name that edge in `--blanks-read`.
  - Every waived check (`--accept-edge`, `--blanks-read`, `--whole-page-because`) is
    printed in the run (`waived:`) and drawn in orange on the before/after; the upload
    summary carries none of it, the maintainer's call on 2026-12-10. A new file has no
    upload summary at all: a fixed `העלאת עיתון: <סיווג>` only repeated the classification
    in the name, and showed in the file history's note column (removed 2026-12-18). A new
    version (`--replace`) keeps a short line saying what changed. Waive only
    a real rule, frame line or seam. A blank whose edge sits on an ad's black frame
    leaves the frame as a bar, so run the blank past it. A waiver also hides a real
    cut: an edge waived as "on the frame" sat 30 px above it and cut the last line
    (2026-10). Zoom in on every waived edge at full size, or move it until no waiver
    is needed.
  Then confirm by eye. Separators don't bound everything, because an article can wrap
  around another story, so the reading order still decides which areas belong to it.
  **Find all of the game's coverage before you crop.** One game is often spread over
  several areas, and each separate article becomes its own file (counted against the
  per-game cap above):
  - a continuation note at the end of a column: `(המשך בעמוד N)`, `(סוף בעמוד אחרון)`;
  - the facing page of a spread, which often holds a second piece on the same game,
    such as an analysis, player ratings or reactions under a different headline;
  - a second headline set apart by its own rules or frame (quotes, reactions) is a
    separate area, so crop it as its own image and don't hang it under the main
    report; one that runs under the report's banner in the same block stays with it;
  - every other story on the same page or spread: read them all, because a story
    written from the opponent's side (their hotel, their ticket sales) is still about
    this game; whether such a story goes up is a ruling in `.claude/data_rulings.md` (it
    depends on the opponent and the paper's age); check boxes right under your crop and
    items outside a frame;
  - a column that ends mid-word with no continuation note is unfinished: record it;
  - the rest of the issue: run the text-layer search over the day's pages
    (`search_newspaper_archive --date … --terms <opponent>`).
  Write down every piece you found, including the ones you won't upload and the ones
  the archive doesn't have (a continuation page that was never scanned). That way the
  next person knows the coverage is incomplete, not missing. Then count the files
  against the cap, the existing ones included (the game page's backlinks in ns=6).
  When there are more pieces than the cap allows, pick the most informative ones and
  ask the maintainer.
  **Review the whole edge (היקף) of every crop before it goes up.** A crop looks right
  at thumbnail size and still cuts text, so do it zoomed in, on the original scan:
  walk all four sides of every kept rectangle, and every side of every area you
  blanked out. At each side, ask two questions:
  1. Is any letter of the article cut, or did it end up outside the crop or inside a
     blank? Typical misses are the last line of a column, a box score's final row,
     and the end of a sidebar.
  2. Does the article continue past this edge? Look across it: a column may run on
     below the cut, a section such as `נקמה` may follow under its own subhead, or a
     second piece on the same game (reactions, quotes) may sit right underneath. If
     it does, extend the crop to take it in, where it stands.
  Before trusting a blank, read the text it covers. Twice a blanked block turned out
  to be part of the article, not a neighbouring story. The edge review found
  something on 8 of the first 12 crops (2026-10). Check the bottom edge: the crop ends
  at the article's own end, which is the dashed rule or the `(סוף בעמוד …)` continuation
  note, and not at the first line that looks like a stopping point. Check the side
  edges too: old scans are often tilted, so a column rule can drift 15 px or more
  down the page. A straight cut then shows slivers of the next column at one end and
  clips this article's letters at the other. Follow the rule, or cut the block into
  slices. A scan that came in sideways or upside down (a Hadashot HaSport issue
  scanned as a sideways spread) is turned upright first (`convert -rotate 90`, `-90` or `180`, whichever makes the text read straight) and
  cropped from that; the file always goes up upright. A file name's page number can
  be wrong too (`עמ2` holding page 11): trust the page itself. A scan can also be sheared rather than rotated: the vertical rules lean
  while the horizontal ones stay level, so rotating doesn't fix it. Straighten the
  scan first (shear it back until the frame is square), then crop. A column that
  ends mid-sentence usually goes on at the top of the next column to its left; read
  that join before calling text missing or continued elsewhere. An article that runs onto a second
  page is two files (see "Keep the page's layout"), never two whole pages.
- **Existing scan:** add `סיווג` and `שיוך משחק` inside the template, and keep the
  rest of the page unchanged.
- **`סיווג`:** the template accepts `טבלת ליגה`, `טבלת גביע`, `לקראת משחק`,
  `סיקור משחק`, `רגע ממשחק`, `סיקור מחזור`, `הגרלת גביע`, `אחר`. Classify each file by
  what that file shows, not by the piece it ran next to:
  - A match report (article text, after the game): `סיקור משחק`.
  - A preview (anything before the game, a photo included): `לקראת משחק`.
  - **A game photo** (one or more photos with their captions, no article text, after the
    game): **`רגע ממשחק`**, even when the report from the same paper and day went up as
    `סיקור משחק`. The tool accepts either, so this is on you. In the basketball 1976/77
    bulk upload (2026-11), 108 photos went up as `סיקור משחק` with descriptions starting
    `תמונה - …`. The step 4 example command was reused with only `--description` changed.
    A description starting with `תמונה` is the sign the classification is wrong.
- **A piece about no single game** (the cup postponed, renewed or cancelled; a FIBA
  ruling) is `אחר`, tied to the game it is closest to, with a description saying what it
  is: `ידיעות אחרונות 04-09-1968 אחר כדורסל הפועל ניר דוד (12.07.1968) ביטול משחקי גביע
  המדינה.jpg`; Maariv's 1976 FIBA rulings are tied to the games they decide the same way.
  Don't upload it with no `שיוך משחק`: the template files it under
  the tracking category `עיתוני כדורסל ללא שיוך למשחק`, which is empty and should stay
  that way. It counts toward that game's cap.
- **A piece with no game page at all** (a youth or children's team title, a club piece
  that no senior game is near) goes up with `--no-game-because "<why>" --about "<page it
  is about>" --description "<what it is>" --classification אחר`, and no `--opponent` or
  `--game-date`. Name: `חדשות הספורט 26-06-1961 אחר קבוצת הילדים מכבי שמעון זוכה
  בתואר המשולש.jpg`. The page is the tagging template with `|ללא משחק=כן` and no
  `שיוך משחק`, then `נושא: [[<about>]]`. The template still adds every browse category
  (date, year, paper, `/שונות`; the date page's press gallery reads them), and `ללא
  משחק=כן` skips only its two "no game link" tracking categories, which are lists of
  clips to fix. No category is typed by hand (the maintainer's call, 2026-12-10). Only
  `תבנית:תיוג עיתונים` (football) has the parameter so far; the tool refuses the mode
  in basketball and volleyball until their templates get it. It has no cap and
  no game-date checks; every crop check still runs. Never tie such a piece to an
  unrelated senior game. Which bullet applies: a piece about the senior team's games (a
  cup cancelled, a ruling) has a nearest game, so it is the bullet above; a piece about a
  team that has no game pages (youth, children) is this one. So is a piece about one senior
  game that was fixed but never played, when the text of the `--about` page tells its story
  and links the clip (the Netanya league game of 21.2.1948; the maintainer, 2026-12-23). A better version of such a
  file: the same params plus `--replace "<file>"`. The tool checks that the file already
  has `ללא משחק=כן`, links the same `--about` page and is the same paper, date and
  `סיווג`; its page text stays.
- **New scan:**
  `<paper> <publication DD-MM-YYYY> <סיווג> [<sport> ]<opponent> (<game DD.MM.YYYY>).jpg`.
  - **Basketball and volleyball** say the sport (`כדורסל`, `כדורעף`):
    `ידיעות אחרונות 30-04-2004 לקראת משחק כדורסל סקיפר בולוניה (01.05.2004).jpg`.
  - **Football** has no sport word, no competition and no venue mark (ב/ח/נ). This was
    the maintainer's decision on 2026-10-10:
    `חדשות הספורט 05-03-1958 סיקור משחק IFK גטבורג (04.03.1958).jpg`.
    Older football files with `ליגה`/`גביע` and `(ב)` are not renamed for that.
  Don't copy the minority forms: game date first with the publication date in brackets
  (`דבר 13-09-1978 אנדרלכט (14-09-1978).jpg`), or the date before the paper
  (`05-10-2000 ידיעות אחרונות …`). Write the opponent without quote marks
  (`צסקא מוסקבה`). **Several pieces from the same paper and day: no numbers.** The
  main report keeps the plain name. Each other piece gets a short Hebrew description
  after the game-date brackets, saying what it is. This is the most common of Oren's
  forms since 2024 (105 files; 54 used numbers, which we no longer do):
  `מעריב 08-03-1959 רגע ממשחק ליגה ביתר תל אביב (07.03.1959) לוי מנסה להדוף כדור מפלשל.jpg`,
  `... (29.10.1998) תגובות קטש וג'אקוביץ'.jpg`. Don't use `(2)`, `(3)` or
  `עיתון2`. They show up in old or modern multi-part uploads, but they tell the
  reader nothing. The `עמוד N` suffix belongs to the 2026-09 bot
  uploads of whole pages (the 2004 Final Four, 1967–1998 European basketball, the 1958
  IFK Göteborg friendly). Don't copy it: the page number tells the reader of a crop
  nothing. A rename leaves no redirect. The tool purges every page that still points at
  the old name (season and date pages heal that way) and prints `FIX BY HAND` for a page
  that types the old name into its own text, such as a quote box or a season summary;
  edit those to the new name.
  The `<סיווג>` in the name is one of the template's values listed above (a reactions
  piece is still `סיקור משחק`; there is no `תגובות`. The word goes in the description
  instead). Spell the opponent exactly as the
  game page title does, including an ASCII apostrophe (`רג'יו`, not the Hebrew
  geresh `׳`).
  The `תאריך פרסום` param always takes `DD-MM-YYYY`, whatever the file name uses.
  The `upload_newspaper` tool checks the name and uploads (a requests multipart post).
  Don't upload by hand or through MCP `upload_file`. Don't use
  `football/papers/upload_games_papers_bot.py` either: it calls
  `FilePage.upload()` (broken, see CLAUDE.md), it finds the game through
  maccabistats (so it can't see a game page created a minute ago), and it writes
  no `סיווג`.
- `שיוך משחק` must be the exact title of the game page. The tool writes it from the
  game page it found (never a redirect) and after `--apply` checks the categories: for
  football, the per-game `עיתונות למשחק מה-<day> ב<month> <year>`. A wrong title lands
  the file in a tracking category:
  football `קטעי עיתונות עם שיוך לא תקין למשחק` (and an empty param
  `קטעי עיתונות ללא שיוך למשחק`); basketball/volleyball
  `עיתוני <sport> עם שיוך לא תקין למשחק` (and an empty param
  `עיתוני <sport> ללא שיוך למשחק`). These only catch a title that doesn't exist, and a
  link to a redirect (the old spaced title) passes them silently. That is why the tool
  refuses a redirect as the game page.

## League tables

The standings printed after a game, one file per game (`--classification "טבלת ליגה"`).
- **Name:** one form in every sport, which the tool builds from the game page's `מפעל`, `שלב במפעל`
  and `עונה` (the maintainer, 2026-12-27): `טבלת <מפעל> לאחר <שלב> עונת <YYYY-YY> (<ענף>).jpg`, such as
  `טבלת הליגה הלאומית לאחר מחזור 26 עונת 1967-68 (כדורסל).jpg` or
  `טבלת גביע הטוטו לאחר שלב הבתים - מחזור 6 עונת 2004-05 (כדורגל).jpg`. The game page builds the same
  name, finds the file by it and shows it apart from the newspaper gallery, so nothing is written on
  the page and a table is outside the cap.
  - It must be `.jpg`, in small letters: the page looks for no other ending.
  - Correcting a game's competition, stage or season cuts it off from its table: rename the file too.
  - A file named in the page's own field (`|טבלת ליגה=`, basketball `|טבלת משחק=`) comes first while
    that file exists.
  - A game page with no stage has no table name, and the tool refuses it.
  - The press galleries leave out every name with the word `טבלת` in it, so the tool refuses it in a description.
  - Two games with one competition, stage and season would share a table: the stage of one of them is wrong.
  `קטגוריה:משחקי כדורעף ללא טבלה לאחר משחק` lists the volleyball games still missing one.
- **Where:** in the paper 1–7 days after the game, beside the round's report (volleyball:
  the small box headed `הטבלה`). The table has its own header, so it is its own file, not
  part of the report's or round-up's clip. Check that its games-played column matches the
  game's round.
- **The season's final table** may be printed long after the game (a table of last season, a
  summary issue): `--final-table-because "<every club played all its games>"` lifts the 7 days
  (only on Maccabi's last game of those rounds), and with `--replace` puts it over an earlier, incomplete table from another issue, never
  over a later one. The tool then writes the new paper and date on the file page (the maintainer, 2026-12-26).
- **Cut:** inside the table's frame, from its header to just under the last row. Leave out
  the frame line, any photo, and a team-of-the-round box below it.
- **Check first:** the tool refuses a name that is already taken. For a better crop, use
  `--replace`.
- **Not here:** any other cup's table (`טבלת גביע`) stays with its report; the tool refuses it as a table file.
- **Standings written into an article's text** (places and points in a sentence, with no box to cut out) are not
  a table file. The article goes up under its own classification, and its file page gets `|טבלה בכתבה=כן`, which adds
  a line there and the category `קטגוריה:כתבות עם טבלת ליגה (<ענף>)` (all three tagging templates; the maintainer,
  2026-12-28). A table with its own box and header is still its own file. The mark also fits a clip
  already on the wiki that holds the season's final table, when no table file exists for that game.
  The upload tool does not write the mark: add it to the file page after the upload. `--replace` keeps it.

## Volleyball

Measured 2026-10-17 on all 1,082 files that carry `{{תיוג עיתוני כדורעף}}`: 1,001 are
the main volleyball uploader's (2024 and 2026), 80 are another user's 2000s Yedioth and Israel Hayom
files (date first, opponent written `מכבי תל אביב נגד …`; don't copy that form).
- **Name:** the shape above with the sport word, as the tool builds it:
  `מעריב 12-11-1989 סיקור משחק כדורעף אריס סלוניקי (11.11.1989).jpg`. 705 of the 733
  files in the standard shape carry `כדורעף`. A photo or second piece gets a Hebrew
  description, e.g. `... (23.09.1989) חסימה של מכבי.jpg`.
- **Game page:** `כדורעף:DD-MM-YYYY <home> נגד <away> - <competition>`; the tool finds it
  from `--sport כדורעף --game-date`. Opponent spelling comes from that title.
- **Size:** median 0.45 MP, a bit smaller than football and basketball, because many are
  short Yedioth items of a few lines (`467x105`). Crops from a 200-dpi render will be larger.
  That is fine.
- **Mix:** `סיקור משחק` 697, `טבלת ליגה` 235, `לקראת משחק` 97, `רגע ממשחק` 52. Per game:
  283 games have 1–3 files and 101 already have more than the regular cap of 3 (up to 9, on
  a 1989/90 game), so count first. League tables have their own section above.
- **Round-ups:** most volleyball coverage reports the whole playoff round or league round in
  one article, with a paragraph or a ratings box per game. Keep the whole article, every game
  in it (see "A round-up or preview column" above). This reverses the 2026-10-17 correction
  (Maariv 7.4.1991: headline plus the Maccabi paragraph only). On 2026-11-13 the maintainer
  saw five round-ups cut both ways and chose the whole article. The 1990-91 files cut the old
  way, the Maariv 7.4.1991 file among them, can be redone with `--replace`.
  Women's results tacked onto the end of a men's item go too ("נשים, ליגה לאומית: …"): blank
  them and keep the byline (Yedioth 12.4.1991).
- **Categories:** don't type any. The template adds date, paper and classification, and its
  per-game sub-template adds season, competition, opponent and win/loss from the
  `Volleyball_Games` row. 44 of the main uploader's files also carry a hand-typed
  `[[קטגוריה:עיתונות כדורעף עונת …]]`, which only repeats what the template adds.- **Source folder:** the pre-sorted volleyball press clips on the Drive are in
  `.claude/newspaper_archives.md` ("Volleyball press clips, sorted by game"). A game folder
  can miss a piece (the Yedioth 7.4.1991 report was in the archive, not the folder), so still
  search the archive for the game's dates.
- **National Library clips** (Maariv `mar…`, על המשמר `ahr…` and others) come as one article
  per PDF, not a page. The banner at the top names the paper and the page. Take the embedded
  image (`pdfimages -j`) and cut off that banner (~45 px). The tool treats a crop that keeps
  more than half of its scan as a whole page, and a clip is not a page. So pass
  `--whole-page-because`, saying what you kept:
  - The clip is the Maccabi article itself: keep all of it.
  - A clip with another item in it (another sport, the women's league) that still keeps
    over half the clip: name what was blanked.
  A clip stays as the library arranged it. An article and its photo that the library saved
  as two clips are two files (על המשמר 20.6.1976): the page they came from is not in the
  archive, so stacking them would invent a layout. A clip that mixes another item with a
  Maccabi photo keeps the photo and caption only (Maariv 8.11.1976).
  When a clip's PDF has a text layer, `pdfimages` returns only its photo; render it with
  `pdftoppm -r 200` instead.

## Limits enforced in code

They are listed here so a reader knows they exist. Change them in the code and its tests.
- Preview published 0–7 days before the game; report or photo 0–14 days after it;
  league table 1–7 days after it, a final table any time from the next day (`newspaper_names.py`).
- The magazine Pendel has no upper limit for a report or a photo: it printed games months and years
  later (the maintainer, 2027-01-02). The tool can't tell which game a late photo shows, so the
  caption has to, or another source you name to the reviewer.
- Cap by `--tier`: regular 3, iconic 6, legendary 9, old-international 10 Israeli newspaper files per game, counting files linked through
  redirects too. League tables don't count, in any sport. The opponent's press (`FOREIGN_PAPERS`) has its own cap of 6.
- Tables: `טבלת ליגה` only; `טבלת גביע` is refused, and so is renaming a football table.
- Whole page: the crop keeps more than 50% of one page (a landscape scan counts as a
  two-page spread), or a finished `--image` is over 4 MP. Either needs
  `--whole-page-because`.
- File name: at most 240 bytes. No quote marks, slashes, `~`, tabs or invisible
  direction marks. A slash in a team name becomes `-`.
