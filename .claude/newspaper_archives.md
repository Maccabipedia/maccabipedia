# Newspaper Archives (Google Drive scans)

Scanned newspapers, almost all Israeli, on the MaccabiPedia shared Google Drive, used to verify
game dates, scores and venues against primary press coverage. The folder is
`מכביפדיה_ראשי/ארכיונים/ארכיון עיתונים/` on the Drive; point
`MACCABIPEDIA_NEWSPAPER_ARCHIVE` at your local mount of it for the search script.

## Saving a downloaded page: `save_newspaper`, always

A newspaper page or issue that you fetched, or that a maintainer downloaded, goes into this
archive with one command, **before** you read or crop it. Never pick a folder or a name
yourself, never leave it in a temp folder, and never put it in the general uploads folder.

`uv run python -m maccabipediabot.maintenance.papers.save_newspaper <file> [<file> ...] --paper "דבר" --publish-date 27-11-1933 [--page N ...] [--apply]`

- Dry run by default. `--apply` copies, compares the copy with the original, waits for the Drive
  (usually under half a minute) and prints the Drive link. The path goes to stdout: work from it.
- A maintainer's hand downloads are in the Windows `Downloads` folder; the tool copies and leaves
  the download there.
- **Read the paper, the date and the page number off the page.** The National Library names every
  paper of a day alike: `19331120_01.pdf` was Doar HaYom, Haaretz and the Palestine Post.
  timarit.is counts from 0, so `i1p7` is printed page 8.
- National Library codes for the papers of the 1930s, as used in its issue links: `dav` דבר, `dhy`
  דאר היום, `haretz` הארץ, `hbkr` הבקר, `yarden` הירדן, `plb` The Palestine Bulletin, `pls` The
  Palestine Post. Plain `pdftotext` on its PDFs gives Hebrew in normal order; `pdftotext -bbox`
  gives each word reversed. The OCR is poor, so a miss proves nothing: look at the sports column on
  the image.
- `--page` for a single page, one number per file; none for a full issue. A page with no
  number to read takes `--no-page-number` (filed as `_p0`); a one-page file that is the whole
  issue takes `--whole-issue`. `--section sport` when a section numbers its own pages.
- "Already there" is a success: use the path it prints. A refusal is a finding, not something to
  route around. A different file under the same name has to be compared by eye.
- A new paper is one line in `PAPERS` (`newspaper_names.py`), which `upload_newspaper` reads too:
  its name, and for a foreign paper its country and `archive_name=ISO`.

File names follow what each folder already has, and the papers differ. Yedioth and the foreign
press start with the year (`YYYY-MM-DD`). The sports papers are `MM-DD-YYYY`. The other dailies
are `MM-DD-YYYY_<paper>`, the most common form among them, so a paper with no folder yet gets it.
A single page adds `_p<N>`, as Yedioth and the foreign press do.

## What's there

| Folder | Coverage | Form | Text layer |
|---|---|---|---|
| `ארכיון ידיעות אחרונות/עמודים בודדים/<year>/` | 1939–4.2.2021 (last file `2021-02-04_p25.pdf`), near-daily | **Single pre-selected pages** (`YYYY-MM-DD_p<N>.pdf`, usually the sports pages) | Yes (pdftotext works, bidi-mangled) |
| `ארכיון ידיעות אחרונות/עיתונים מלאים/<year>/` | 1940–2019 | **Full issues** (`YYYY-MM-DD.pdf`, ~9 pages) | Yes — search this when the single-page folder lacks the day |
| `ארכיון חדשות הספורט/<year>/` | 10-1954–1984, near-daily (1954 starts 10-10) | **Full issues** (`MM-DD-YYYY.pdf`, 4–6 pages, daily sports paper) | **No** — image-only scans |
| `ארכיון ספורט הבקר/<year>/` | 1936, 1939–1946 (**no 1937–38**) | **Full weekly issues** (`MM-DD-YYYY.pdf`, Sunday) | **No** — image-only; search with OCR (see "How to search") |
| `ארכיון אספקלריה של הספורט/<year>/` | 1947–8.2.1948 | **Full weekly issues** (`MM-DD-YYYY.pdf`, Sunday, 4 pages on 2 sheets: sheet 1 = pages 4+1, sheet 2 = 2+3) | **No** — image-only, 400 dpi. Football reports with line-ups and goal minutes; second-half minutes restart at 1, so add 45 |
| `ארכיון ספורט ישראל/<year>/` | 1949–1950 | issues | unverified |
| `ארכיון מעריב/` | 1994 only | issues | unverified |
| `מגזין גול/` | 3 files, undated | magazine | unverified |
| `ארכיון הארץ/<year>/`, `ארכיון דאר היום/<year>/` | 1920s and 1930s, selected days | **Full issues** (`MM-DD-YYYY_<paper>.pdf`) | Yes (checked on one 1933 issue of each) |
| `ארכיון The Palestine Post/<year>/` | single issues, from 1933 (its predecessor, `ארכיון The Palestine Bulletin/`: 1930–31) | **Full issues** (`MM-DD-YYYY_The Palestine Post.pdf`) | Yes (checked on one 1933 issue of each) |
| `ארכיון הירדן/<year>/` | single issues, 1934 | **Full issues** (`MM-DD-YYYY_הירדן.pdf`) | Yes, but noisy Hebrew OCR |
| `ארכיון The Jerusalem Post/<year>/` | the same paper under its name from April 1950: ~2,300 issues 1950–1999 that name Maccabi Tel Aviv, from archive.org | **Full issues** (`MM-DD-YYYY_The Jerusalem Post.pdf`) | Yes (archive.org OCR, good for English) |
| `ארכיון שבוע ספורט/`, `ארכיון Israel Nachrichten/` | 1985–1988; 1974–1975, from archive.org | **Full issues** (`MM-DD-YYYY_<paper>.pdf`) | Yes, Hebrew OCR noisy |
| `ארכיון דבר/<year>/` | 1925–1929 and selected days of the 1930s; near-daily only 1.8.1928–31.7.1929 | **Full issues** (`MM-DD-YYYY_דבר.pdf`) | Yes, but noisy Hebrew OCR: check every hit and every miss on the image |
| `ארכיון סייר …/<paper>/<year>/` (named after a collector) | a few single issues: Davar 1967, Zmanim 1954 | full issues (`YYYY-MM-DD.pdf`), from a private collection; `מקור.txt` names where they came from | Yes |
| `ארכיון עיתונות זרה/<country>/<paper>/<year>/` | pages on Maccabi games from the opponent's country (the countries are `country` in `PAPERS`, `newspaper_names.py`), plus full issues from archive.org 1950–1999 that name Maccabi Tel Aviv (MARCA, La Stampa, Il Piccolo, The Times, The Jewish Chronicle, ...). A paper from abroad that is not the opponent's press (`opponent_press=False`, e.g. a Jewish weekly) is filed here too but takes the regular cap on the wiki | **Single pages**, rarely an issue with no `_p` (`YYYY-MM-DD_p<N>`, printed page number; `.pdf`, `.jpg` or `.jp2` as downloaded). Every foreign page we download goes here in full, not only the crop | PDFs yes, images no. The search script does not cover this folder |

Full issue vs single page matters: in Yedioth only the pages someone chose to scan
exist, so a story may live on a page that is simply not in the archive. Hadashot
HaSport has every page of every issue, but it is a football-first paper: basketball
coverage is thin and not guaranteed. In the 1962–1964 issues read so far it showed
up sometimes as a front-page box, sometimes as a page-3 sidebar or a photo caption,
and some issues had none at all — so check every page, not just the front.

### Volleyball press clips, sorted by game

`מכביפדיה_ראשי/כדורעף/משחקים מהעיתונות/עונת YYYY-YY/<competition>/<stage - opponent - DD.MM.YYYY[ - בית|חוץ|נייטרלי]>/`
(2026-10: 33 seasons, 1975-76 to 2009-10, ~940 game folders, 2,510 PDFs). About 210 game
folders have no venue suffix. A few other folders hold tables (`טבלאות`) or notes, not a
game. Each game folder holds the PDFs already picked out for that game. The file name gives
the publication date, in one of several shapes:
- `<headline>_ידיעות אחרונות_<YYYY-MM-DD>.pdf` (~980), `YDT_<YYYY>_<MM>_<DD>_Page_<N>.pdf`,
  `ידיעות אחרונות_<YYYY-MM-DD>_ספורט_<N>.pdf`: Yedioth whole pages, so crop them.
- National Library clips, `<code><YYYYMMDD>-….pdf`: `mar` (Maariv, 475), `ahr`, `dav` and
  others. Each is one article, not a page (`upload-newspaper` rules, "Volleyball"). The
  banner at the top names the paper, page and date (`ahr` is על המשמר); take `--paper`
  from it.
- `חדשות הספורט עמ<N> <MM>-<DD>-<YYYY>.pdf` (~150) and the bare `עמ<N> <MM>-<DD>-<YYYY>.pdf`:
  **month first**. `03-11-1982` is 11 March, not 3 November. A few are day first
  (`05-10-1975` for a game on 3.10.1975), so check every date against the folder's game date.
  The bare `עמ` files don't name their paper; read the masthead before setting `--paper`.

The `.txt` notes record what someone found, most of them `בעיה בארכיון …` (wrong time, the
game is inside an article, missing on the page). Read them before trusting the folder. A
folder with no PDF means nothing was found, not that nothing was printed.

A maintainer may also share folders directly. A "Shared with me" folder does not reach the
local Drive sync, so ask the Drive owner to add a shortcut to it under My Drive first.

## How to search

1. **Text-layer search first (both Yedioth folders):**
   `uv run python -m maccabipediabot.maintenance.papers.search_newspaper_archive --date 1963-11-19 --before 2 --after 4 --terms ברנר 79:64 --sources yedioth yedioth-full`
   It prints HIT / no hit per file, flags `NO TEXT LAYER` (image-only) and `EXTRACTION FAILED`
   (pdftotext error, e.g. a Drive file not yet synced) explicitly, and exits 1 when nothing hit.
   Search the opponent name and the exact score (`79:64` and `64:79` — both orders appear,
   and the text layer often inserts a space: `64 :79`; try the opponent name alone when a score misses).
2. **A text miss is not proof of absence.** Digits and Hebrew are often garbled by
   the embedded OCR. For the pages that matter, render and read the image:
   `pdftoppm -r 200 -png <pdf> <out-prefix>` then open the PNG with the Read tool;
   zoom with `convert <png> -crop WxH+X+Y -resize 200% <crop.png>`.
3. **Hadashot HaSport is visual-only.** pdftotext returns nothing (not "no hits" —
   nothing), so every page must be rendered. Check the front page first, then page 3.
   For one known date, reading by eye is faster. To search across weeks or months, OCR
   the issues in bulk (next section).
4. **Sport HaBoker (1936–46) is image-only too, but OCR works for finding a term across
   years.** A weekly paper is too much to read by eye when you don't know the date. Render
   each page (`pdftoppm -r 200 -gray`), run `tesseract <png> - -l heb`, and regex-match
   the text, allowing for OCR noise (e.g. `מל.?צ.?ט|מלציט|מלצט` for מלצ'ט). Set
   `OMP_THREAD_LIMIT=1` and run one process per year in parallel, because a single
   multi-threaded run over the whole archive is far slower. Then read every hit's page
   by eye: OCR finds the page, but names and digits must come from the image. For
   example, this found every Melchett Cup report (the 1939 and 1940 first-team editions,
   and the youth cup from 1942).
5. **Yedioth's 1990s text layer replaces some spaces with junk characters** (`בת ים`
   extracts as `בת‪Î‬ים`), so a search for the literal phrase misses. Match the two
   words with a gap instead: `בת.{0,8}ים`.
6. **Yedioth of the 2000s prints a full basketball box the day after a game**: 2-point,
   3-point and free-throw shots, rebounds, assists, minutes and points per player, `*` for a
   starter, a total row, and the running score after each quarter in brackets by each team.
   Shots are printed in either order, so the larger number is the attempts. Check each row
   (points = 2a + 3b + c) and each column against the total row. On a double-page file the
   printed page can be the file's number plus one.
7. **Yedioth of the 2000s prints a football line-up the same way**: a box beside the report, or a
   paragraph of ratings at its end (`ביטון 5 (תמיר כהן, 73)`), with the minute next to each player
   who went off and came on, the referee, the cards and the crowd. The text layer mixes the box's
   columns, so read the minutes off the page image. The paragraph sometimes leaves a change out.

## Bulk OCR of Hadashot HaSport, to search across months

Use this when you know roughly *what* happened but not the date: a youth title, a
friendly, a player's first game. Reading issue by issue across a season is slow, and an
eye that tires misses a short item. The 1960/61 Maccabi Shimon children's treble was
missed that way and then found by OCR: Hadashot HaSport, 26.6.1961, page 4.

1. **Render each page at 150 dpi grey:** `pdftoppm -r 150 -gray -png <issue.pdf> <out-prefix>`.
   150 is enough for tesseract on these scans, and the files stay small.
2. **OCR each page:** `OMP_THREAD_LIMIT=1 tesseract <page.png> <page> -l heb` writes
   `<page>.txt`. Keep the thread limit: one thread per process, and many processes side by
   side (one per month or year), is far faster than one multi-threaded run.
3. **Run it in the background** with a script that loops over the issues, and keep its
   output in the scratchpad. One 4-page issue took under a minute on one core; budget up
   to ~3 minutes an issue on a busy machine, so a season is hours. The scratchpad is
   cleared after the session, so OCR only the months you need. Grep the `.txt` files
   again for every new term in the same session; do not OCR the same months twice.
   `ארכיון חדשות הספורט/1961_text_extracted/` (January 1961) is an old run made without
   `-l heb`, and its text is Latin junk. A grep there finds nothing even when the item is
   on the page, so re-OCR those issues instead of trusting it.
4. **Grep the text, allowing for OCR noise.** Names come out with one letter wrong:
   on the 26.6.1961 page, tesseract read מכבי ת"א -- שמעון as `בבי ת'א -- שסעון`, so a
   plain `grep שמעון` misses the very item you want. Search with a gap for the doubtful
   letter (`ש.עון`), and search the words around the event as well (`ילדים`, `משולש`, `מגן`).
5. **Confirm every hit by eye on the page image.** OCR finds the page. The names, the
   score and the date must come from the image, because they are exactly what the OCR
   gets wrong.

## Reading the papers to date a game

- Look in the issue **after** the game, not on the game day. "אמש" = the day before
  the publication date; "שלשום" = two days before.
- No paper on Shabbat: a **Friday-night game ("ליל שבת") is reported on Sunday**; a
  Saturday-night game ("מוצאי שבת") first appears on **Monday**. If Sunday's issue
  is silent and Monday's has the box score, the game was Saturday night.
- Games were postponed all the time (snow, a European tour, cup clashes). The wiki
  often carries the *originally scheduled* date; the press carries the *played*
  date. Look for "משחקי השלמה" / "משחק השארית" (makeup games) and "נדחה"
  (postponed) — most doc-vs-wiki date gaps of 1–3 weeks are exactly this.
- Round roundups ("משחקי המחזור ה-13") list every game played that weekend. A game
  missing from its round's roundup is strong evidence it was not played that day.
- Scores are printed opponent-first as often as Maccabi-first, and the halftime
  score usually sits in parentheses next to the final: `(30:54) 81:129`.
- Football lineup boxes (Davar, 1970s) end the match report: `מכבי ת"א: GK;
  defenders; midfielders; forwards`, semicolons between lines, surnames only, and
  a substitute in parentheses right after the player he replaced —
  `ג. מכנס (סלימן)` = מכנס off, סלימן on. No substitution minutes are printed. Match
  each surname against the season's Cargo squad before writing it, and never add
  a first name the squad does not confirm. Guest players (e.g. Beitar loanees in a
  friendly) will not be in the squad — search `Games_Events` wiki-wide for them.
  Hadashot HaSport in the 1950s prints the same format. In the one game read there
  (IFK Göteborg, 4.3.1958), a parenthesized name was **whoever played that position
  by the end**, which can be a teammate who moved over rather than a substitute.
  So the parentheses alone do not give the substitutions: work them out from the
  names that appear only in parentheses.
- Scans come out small and blurry on the wiki. Crop the lineup box and upscale it
  4–6x (PIL, LANCZOS) before reading. Foreign names still come out garbled, so
  record them as printed and flag the unclear ones.
- A hyphen (`־`) at the **end of a line** in a narrow column is a line break, not part
  of the name: `פדה־` / `ארסט` on the next line is one player, פדהארסט; `סמו־` / `לר`
  is סמולר. Join the two parts. But a real double-barrelled name (`בן־ארי`,
  `בן־מרדכי`) uses the same hyphen, so a hyphen at a line end can be either. When
  a scorer list does not add up, try joining the parts and summing again; when it
  is still unclear, keep the hyphen as printed and check the name against the
  season's squad.

## Known data problems

- `ארכיון חדשות הספורט/1964/` contains files misdated as 1964 that are duplicates
  of 1961 issues. Always confirm the masthead date on the rendered page.
- Yedioth has gaps (e.g. no 12.4.1962 page); when one archive has a hole, check the
  other — Hadashot HaSport had the 12.4.1962 issue Yedioth lacked.
- The Yedioth text layer merges adjacent columns, so a hit's context lines may
  belong to a different article. Confirm on the image before trusting a snippet.
- The 2004 Yedioth single pages are really two-page spreads, and the two page
  numbers of a spread are often byte-identical files (`2004-05-02_p68.pdf` =
  `_p69.pdf`). Hash the files before cropping, or the same article goes up twice.
  These scans are the raw material, not the upload: crop the Maccabi article out of
  the page or spread first (the `upload-newspaper` skill). When uploading several
  crops from one day to one game, give each other piece a short Hebrew description after the game date (the `upload-newspaper` skill, never `(2)`); a
  shared name overwrites silently when the upload sends `ignorewarnings`.

## Where this was used

The basketball doc-vs-wiki audit (2026-09): 115 score/date discrepancies between a
typed historical results list and the wiki were each settled against these scans.
The wiki was right ~4:1 overall, but the hardest cases were rescheduled games where
the press date beat both sources' assumptions.

The missing IFK Göteborg friendly of 4.3.1958 (Trello #534, 2026-09-22): ifkdb.se had
only the score and IFK's scorer. The Hadashot HaSport issue of the next day had
everything else: the front-page report, then on page 4 both lineups with substitutes,
venue, crowd, referee, linesmen, goal minutes and two saved penalties. The Yedioth text-layer search
missed it completely, because that week's scanned single pages were other pages. For a
game against a foreign touring team, go straight to Hadashot HaSport the day after,
front page first.
