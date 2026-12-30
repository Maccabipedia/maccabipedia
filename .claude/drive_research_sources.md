# Research Sources on the Shared Google Drive

The research folders on the MaccabiPedia shared Drive: books, archives, interviews,
programmes, memorabilia and early tables. The newspaper scans have their own file
(`.claude/newspaper_archives.md`). All paths are relative to the Drive folder
`מכביפדיה_ראשי/`. How to reach them is under "Access" below.

Each entry below was checked by opening sample files, not by reading folder names. Before
you trust any of it, run the tips at the top of `.claude/maccabipedia_research_sources.md`.

## Access: the local sync, and two MCP servers for Google Docs

Google Drive for Desktop keeps the whole Drive as a local folder. Files are read, written and linked
there. The one thing the folder does not hold is the text of a Google Doc or Sheet: that comes from two
MCP servers, `mp-docs` (reads and edits Google Docs) and `mp-drive` (finds and reads files). Both run as the
MaccabiPedia account and see only MaccabiPedia's Drive. Google Sheets has no server of its own.

Never use the claude.ai Google connectors (`mcp__claude_ai_Google_*`). They run as a personal account and
see its private files. If they are blocked in your session, that is on purpose: do not look for a way around it.

- **Where it is:** `$MACCABIPEDIA_GOOGLE_DRIVE_ROOT`, the folder that holds `מכביפדיה_ראשי`. The variables
  go in the `env` block of `.claude/settings.local.json`; the `upload-to-drive` skill lists the ones it
  needs. The newspaper tools take their own, `MACCABIPEDIA_NEWSPAPER_ARCHIVE`.
- **Reading:** open the file at its local path, like any other file. A `.gdoc` or `.gsheet` holds
  only a `doc_id`. Read a doc with `mcp__mp-docs__read_doc`, and a sheet with `mcp__mp-drive__read_file_content`
  (tried on a sheet with one table; with several tabs, check that all of them came back).
  `mcp__mp-drive__search_files` finds a doc by its words, and `get_file_metadata` gives its details.
  - The servers are set up per machine, outside this repo, and their client id and secret never go in the repo.
    No such tools in your session? A session opened before the setup has to be reopened.
  - Still no tools, or the read fails? Use a text copy, or ask the owner to export the doc, and give them the
    link. Until then the source is NOT CHECKED, in those words.
- **Writing:** copying a file into the folder uploads it, so where it goes matters:
  - an upload someone asked for ("put it on the Drive") → the `upload-to-drive` skill;
  - a downloaded newspaper page → `save_newspaper` (`.claude/newspaper_archives.md`);
  - a game video → the `upload-game-video` skill;
  - files for a Trello card → its `trello_tasks` folder (`.claude/trello_board_structure.md`);
  - a change to an existing Google Doc → `mcp__mp-docs__update_doc`, only when the owner asked for that change.
    Not yet tried on a real doc: read the doc first, make one small edit, and read it again;
  - a change to an existing Google Sheet → a session cannot make it: give the owner the text and the link.

  Nothing is written through `mp-drive`.

  Any other write to the Drive needs the owner's yes. Nothing on the Drive is moved, renamed, overwritten or
  deleted without it.
- **Linking:** `uv run python -m maccabipediabot.maintenance.papers.drive_link <path> [<path> ...]` prints the
  Drive link of each local file or folder, `.gdoc` and `.gsheet` included. For a file, a link also proves
  the upload finished.

## Clippings and folders not covered

**Press clippings already picked out for Maccabi (`כתבות מסוננות של …/`).** For a football
game hunt, start here. The folder holds only some seasons, 1906 to the 2020s, so
`ls` it first, and a season that is missing was simply never worked on.
- **How it is laid out:**
  - Games: `<season>/<competition>/<stage - opponent (ב/ח/נ) - DD.MM.YYYY>/`. Friendlies
    leave out the stage: `משחקי ידידות/<opponent (ב/ח/נ)> - DD.MM.YYYY/`; a tour sits one level deeper (`משחקי ידידות/המסע לטורקיה/`).
  - `כתבות מסביב/` holds articles that belong to no single game.
- **Inside a game folder:**
  - One subfolder per article, `<paper> DD.MM.YYYY/`, holding the clip as `.png` pages
    plus `כתבה.pdf`.
  - Most article folders also have a `קישור.txt` with a JPress link. The links point to
    HaBoker, Haaretz, Al HaMishmar, Davar, Herut and Maariv.
  - **`חדש.txt` is not a source.** It is a drafted wiki page, mostly
    `{{קטלוג משחקים}}` or `{{עונה}}` wikitext, that someone wrote from the clips.
- **Notes at the top:** the `.txt` files there record which newspaper date ranges were
  already scanned.
- **List a whole season folder before you say a game is missing.** Use plain `ls` per
  competition, never `find | head`, which cuts the list short. Match by opponent, not by
  date: the folder date is the day the game was played, and that can differ from the date
  in your lead.
  - Example: a lead said 19.10.1951 for the American All-Stars friendly. Its folder is
    `1951-52/משחקי ידידות/אולסטאר ארהב (ב) - 20.10.1951/`, because Davar of 21.10 says
    the game was played the day before.
  - A game with no folder was never clipped. That proves nothing: search the papers
    themselves.
- **Look-back articles sit with the game they recall.** `1936/.../המסע לאמריקה/כתבות מסביב/`
  holds 1956 pieces looking back on the 1936 tour. The date on a clip is not the game date.

**Private people's social posts (`קישורים פרטיים למחקר.csv`, search for the name under `roee/`).**
Leads only. The links and names never go on the wiki or in this repo; the rules are at the top of the
`add-source` skill.

**Not covered here yet, but worth a look:**
- **The per-sport folders:**
  - `כדורסל/`: press per game, results, team photos, posters, tickets, programmes.
  - `כדורעף/`: `משחקים מהעיתונות` (see the newspaper doc), scans, the players sheet.
  - `כדוריד/`: a players CSV.
- **Also:** `תמונות/`, `הנצחה/`, `וידאו/`, and `אחר/סריקות קלסרים מהאגודה`.

**Books, compiled lists and our own writing are secondary sources.** Use them for leads: a
date, an opponent, a score. Round names and any field you are unsure of come from the press
of the time (`.claude/adding_a_game.md` §3b). When the press for that date was searched and gives nothing, a printed
book may fill a field, with its page shown on the wiki page ("Citing a book" below); a list may not. For league tables, the rule on which source
wins is in `.claude/season_page_tables.md`.

**Uploading and quoting.** Do not upload a scan from any of these folders to the wiki
until a maintainer has confirmed its rights, except where a row below says it is free. Never
quote a forum username or post on the wiki, in a PR or in a summary: those are private
people.

## Searching it: what works on which format

- **Image scans (`.jpg`, `.png`) have no text.** Search the file names first: many folders
  name each file by date, game or subject. Then read the images by eye. When you need to
  search a whole folder for a term, OCR it the way the newspaper doc does (`tesseract
  <img> - -l heb`, `OMP_THREAD_LIMIT=1`), and read every hit on the image itself.
  - **OCR works well on the printed books:** a folder of a few dozen pages takes minutes,
    with one process per book side by side, and result lists come out almost clean.
  - **Some book scans are two-page spreads.** On those the OCR cuts the columns in half,
    so a hit there means: open the image and read it.
- **File names spell things more than one way.**
  - `"` is dropped (`ארהב 1936`, never `ארה"ב`).
  - `'` is sometimes kept and sometimes dropped (`צ'לסי 2015.jpg` in one folder, `צלסי חוץ 15-16` in another).
  - So grep with the mark optional: `ארה"?ב`, `צ'?לסי`.
- **Grepping captions for a year:** grep only the text after the `do<NNNNNN>` id. Otherwise
  `51` also matches ids like `do000751`.
- **PDFs:** run `pdftotext -l 5 <pdf> -` before anything else. Empty output means an
  image-only scan. Text that comes out as Latin junk (`Yrlti'glrt Ul]`) means the OCR ran
  without Hebrew, so treat that file as image-only too.
- **`.gdoc` / `.gsheet` are only links.** The local file holds a `doc_id`, not the text.
  Read the text through the MCP servers ("Access" above). A few have a text copy of the same
  name beside them (the volleyball 1932–56 project a PDF, the handball players sheet a CSV), which `grep` can search.
- **Thumbs.db and desktop.ini** are Windows litter, not data.

## Books — `ספרים/`

Club books, albums and biographies. Most are page-by-page `.jpg` scans, one folder per
book, some split into `מקור` (raw scan) and `ערוך` (cropped). The PDFs vary; each one's
text layer is listed below.

| Book (folder or file) | Covers | Form | Text |
|---|---|---|---|
| `50 שנה אלופים` | the club's first 50 years, 1906 to the 1950s, football first. Pages 10–12 (chapter `בהופעות על-פני כדור העולם`) list the 1936 US and 1939 Australia tour results with scorers; the 1936 games in France on the way to the US are missing | jpg pages | no (OCR works) |
| `אלבום היובל למכבי יפו תל-אביב` | jubilee album, printed 1957 | jpg | no |
| `מאה שנים ראשונות` | club centenary book, 1906–2006, football. `<N>.jpg` is printed page N. Pages 58–62 tell the 1929–39 cup runs with scores, few dates; page 264 lists friendlies against foreign teams | jpg | no |
| `מכבי תל אביב - אלופים!` (with the author's name) | club history, football; carries the same tour-results lists as `50 שנה אלופים` | jpg (`מקור`/`ערוך`) | no |
| `מועדון האלופים - אלבום הניצחון` | football season review, 1966–68 | jpg | no |
| `חוברת מכבי תל אביב אלוף אסיה 1969` (+ a `.rar` of the same) | the 1969 Asian club title, football | jpg | no |
| `הדאבל - סיפור הזכייה 1976 77` | the 1976/77 football double | jpg | no |
| `תכניה לקראת עונת 1988-89` | club pre-season magazine, all departments (football and basketball) | jpg | no |
| `אירופה של מכבי תל אביב` | the 1977 European basketball title | jpg | no |
| `החולצה מספר תשע - שייע גלזר`, `הקפטן של הכדורגל הישראלי - אלי פוקס` | biographies of two football players | jpg | no |
| `חיי סביב הכדור - ג'רי בית הלוי` | football player and coach memoir | PDF (phone scan) | no |
| `הכתר הראשון.pdf` | the 1964/65 league season told round by round (Hakoah's first title), with the final table and the season's best XI; football | PDF | no |
| `חוברות סיכום עונה בכדורגל 1955-1965 (מוזיאון הפועל פתח תקווה)/` | nine football season booklets, one per season: 1955 (the 1954/55 league) and 1956/57 to 1964/65 (the museum has none for 1955/56 or 1962/63). Texts on every top-league game with scorers, minutes, crowds and missed penalties for 1958/59 to 1963/64; the earlier ones tell the season as a story, with every score but only some scorers and minutes, and 1964/65 is short; squads with appearances for 1958/59, 1959/60, 1961/62, 1963/64 and 1964/65; friendlies. See "The season booklets" below | PDF | no (OCR is poor: read the pages) |
| `ליגת ההתאחדות לכדורגל בתקופת המנדט הבריטי-1930-1948.pdf` | every Mandate-era league, 1930–48, results and tables. Printed page = PDF page. See "The two Mandate-era football books" below | PDF | **yes** |
| `עומדים בשער ... 1917-1948` | academic history of Mandate-era football | PDF | **yes** |
| `פרויקט תיעוד ענף הכדורעף - השנים שטרם המיסוד 1932-1956` (+ `.gdoc`) | volleyball before the league, 1932–56 | PDF | **yes** |
| `עלייתם ונפילתם של כתבי העת הספורטיביים בישראל.pdf` | essay on Israel's sports magazines, which helps tell which paper covered which years | PDF | **yes** |
| `קשור למכבי בעקיפין/` | general Israeli football and basketball books that mention Maccabi: `100_שנות_כדורגל` and `ספר_הכדורסל_הישראלי` (PDF, no text, scanned images; both print a final league table for every season: football 1948/49–2005/06, basketball 1953/54–2017/18, with some misprints; modern books, so use them to check numbers, and no pictures from them without the owner's yes), Hapoel Ramat Gan's league games, the 1910–28 beginnings of Hebrew football, a second copy of the Mandate league book (PDF, text), two illustrated histories of Israeli sport for 1916–48 and 1948–58, a hall of fame of 50 basketball players, and a study of club ownership (jpg) | mixed | mixed |

**Citing a book on a game page:** put `<title> (ספר), עמ' 162` in a `כתבה` slot, through `wiki_apply`
(kind `book-reference`, and `source_book` on the rows it supports). In the Mandate league book the
printed page number is also the PDF's page number, and its title there is
`ליגת ההתאחדות לכדורגל בתקופת המנדט הבריטי 1930-1948`.

The PDFs marked **yes** above (and the Mandate league book and the 1910–28 article in `קשור למכבי בעקיפין/`) carry text, so `pdftotext <pdf> - | grep`
searches them. The bidi output scrambles some letters (`מ‪ð‬דט` for מנדט), so search with a
gap: `מ.{0,3}דט`.

### The season booklets, 1955–1965

From the Hapoel Petah Tikva museum's site (its entry in `maccabipedia_research_sources.md`). Several were
written by Hadashot HaSport reporters (Israel Paz, Yehiel Arazi), and their text is often close to that
paper's report, so **count a booklet and Hadashot HaSport as one source when they agree**, though they do differ at times. Every league score of
Maccabi in them agrees with the wiki.
- **What they are good for:** a minute the wiki has as 0, a missed penalty or a red card it lacks, and telling
  a free kick (`בעיטת עונשין`) from a penalty (`בעיטת 11`): the wiki had three of these wrong.
  Look the event up in the papers of the next day, Yedioth included (`עמודים בודדים` and `עיתונים מלאים`): its match
  report often decides where Maariv and Hadashot HaSport disagree.
- **Where they are weak:** goal minutes and crowds. Checked against the clips on the game pages, the wiki was
  right more often than the booklet. The 1956/57 booklet's dates run a day late.
- **Citing:** the title is the cover's, e.g. `ההכרעה הגורלית (ספר), עמ' 29`, with the printed page number, which
  is not the PDF's. `upload_newspaper` takes newspapers only, so no page of a booklet goes up as a clip.
- **Titles:** 1955 `2 נקודות יקרות`, 1956/57 `הפועל תל-אביב - אלוף ישראל`, 1957/58 `המאבק הגדול על 44 הנקודות`, 1958/59
  `הקרב על כתר האליפות - 1959`, 1959/60 `הנקודה הגורלית`, 1960/61 `הכתר הרביעי`, 1961/62 `ההכרעה הגורלית`,
  1963/64 `אלוף חדש`, 1964/65 `השבת הגורלית`.
- **Missing pages:** the museum did not scan every page, so "not in the booklet" can mean "not scanned". Only 1961/62
  is whole. Printed pages missing: 1955 21-23; 1956/57 23-32 (the international season); 1957/58 23-24; 1958/59 42-48
  (second division); 1959/60 47-58, 64-65; 1960/61 48-59, 62-63; 1963/64 77-93; 1964/65 single pages throughout. The bottom
  of PDF page 32 of 1959/60 is broken in the museum's own file.
- **Round numbers:** in 1963/64 the booklet counts the league's rounds and the wiki counts Maccabi's games.

### The two Mandate-era football books

Read before taking a date or a table from either (measured on Maccabi's 1930s games, 2026-12).

- **The league book** (`ליגת ההתאחדות ... 1930-1948.pdf`) covers the league only; the cup comes up in
  passing. It cites the paper for most claims, so follow the footnote. It has its own misprints: the
  Tel Aviv derby it dates 13.1.1939 was on 14.1.1939 in three papers. The Drive's
  `תוצאות ליגה 1932-1940.pdf` is a draft of it, so the two count as one source.
- **`100_שנות_כדורגל`** has cup results, league tables and quotes from the press. Printed page = PDF
  page + 6. Its scores held up; its dates often did not (it puts the 1933 cup semi-final a week late
  and the 10.12.1938 derby on the 9th), so take a date from the paper. The league book started from
  it and corrected it, so the two are not fully independent.
- **The wiki's pages for these years were imported from the league book in 2026-04**, next to older
  pages made by hand under the newspaper's date. Before you call a game missing or wrong, look for a
  twin page within about ten days, and compare the season's games with the league table.
- **Games that were decided off the pitch:** a season's table can count more games than were played.
  For 1933/34 the table Doar HaYom printed has 14 games per team, but the book found no report of the
  last five and thinks the association set their results. The book's own table leaves them out (13
  for Maccabi, as on the wiki).
- **The league book's `הכח מכבי ת"א`** (1–4 v מכבי ר"ג, late 1939) is a misprint for Hakoah Maccabi
  Petah Tikva. It is not a Maccabi Tel Aviv game.
- **A match poster is a lead for the referee, not proof.** It names who was appointed: of six posters
  checked against a recorded referee, two were wrong (19.12.1931, 18.11.1933). Date, ground and
  kick-off time are what was announced.
- **"באצטדיון"** with no name, in Sport HaBoker of 1939–40, is `אצטדיון המכביה` (checked against a
  match poster for one of the games).

## Archives — `ארכיונים/`

| Folder | What it is | Years / sports | Form | Text | How to search |
|---|---|---|---|---|---|
| `ארכיון_ההתאחדות/תמונות` | the Israel Football Association photo archive: every club and the national team, not only Maccabi | all eras, football | `do<NNNNNN>.jpg`, no caption, no metadata | no | by eye only; nothing in the file says who is in a photo |
| `ארכיון_ההתאחדות/תמונות מסוננות` | the Maccabi photos picked out of it (a full set from the 1936 US tour, grep `ארהב 1936`), plus three themed subfolders (a cup final against Maccabi Haifa, Maccabi players in the 1975/76 youth national team, a former coach's collection) | 1920s–1990s, football | `do<NNNNNN> <Hebrew caption>.jpg` | caption in the file name | `ls \| grep` the caption; start here |
| `ארכיון_ההתאחדות/פוסטרים` | national-team match posters | 1990s–2000s, football | jpg | no | by eye |
| `מגזין פנדל/` | Pendel, the youth sports magazine, issue by issue (`<NNN>.pdf` = issue number, in folders of 20; issue 210 is dated 1.11.1980, issue 100 is from 1976) | 1970s–1980, football + basketball | PDF, whole issue | junk (OCR without Hebrew) | render pages and read or OCR them; the issue number dates it roughly. Many issue numbers are missing |
| `פורומים/השחקן ה-12/` | full dump of the 12p fan forum, 2004 onward: two SQLite DBs + raw HTML `.7z` | 2004 to the dump date (in the README), all sports | SQLite | yes | `sqlite3` queries; schema and examples in the `README.md` next to the DB |
| `שם המשחק/<year>/<month>/` | Maccabi articles clipped from the monthly sports magazine Shem HaMischak: interviews, "לא נשכח" history pieces | 1996–2005, mostly basketball, some football | jpg, one file per page | no | file names say month and subject (`שם המשחק 1996 ספטמבר - ראיון עם ...`), so `find -name` first |
| `ארכיונים ציבוריים - איסוף <date>/` | picks from public archives: the Tel Aviv-Jaffa city archive, the Krinitzi house in Ramat Gan, PikiWiki on Wikimedia Commons, and the Wingate Institute catalogue (list only, no images) | 1920s–1980s, football grounds, the club's letters, stadiums | jpg + `מקורות.csv` per archive, a `.tsv` catalogue | csv/tsv yes | read `README - קרא אותי.txt` and each `מקורות.csv`: they give the item link, date, photographer and **terms of use**. Only the PikiWiki images are free to upload |

## Top-level folders

| Folder | What it is | Years / sports | Form | Text | How to search |
|---|---|---|---|---|---|
| `פנזין/ראיונות/` | recorded interviews with former players and players' families, each with a typed transcript | 1960s–2000s memories, football | `.aac` audio + `.gdoc` transcript (the local file is only a link) | transcript yes | read the transcript with `mp-docs` ("Access" above). Its key marks the interviewer's questions in bold and editor notes underlined. A player's memory is a lead, not proof |
| `תוכניות/<season>/<sport>/<competition>/<opponent (ב/ח) date>/` | match-day programmes, scanned page by page, with `מקור`/`ערוך` | 1995/96–2015/16 and 2022/23; mostly basketball (Euroleague), football 2010–14, volleyball 2009–12 and 2022/23 | jpg | no | browse by season and game folder. A personal subfolder holds a few older programmes (a 1978 game, Bnei Yehuda 2008–11, Chelsea away 2015) |
| `אוספים/` | memorabilia photographed or scanned: `כרזות משחק` (match posters, football 1927–2006, named `כרזת משחק DD ב<month> YYYY.jpg`, so grep the year (a few names have typos, so `ls` the folder when a year finds nothing); basketball unnamed), `מדים` (kits per season and sport, cut-outs named `מדים_עונת_<season>_...`), `צעיפים` (scarves), `דגלוני משחק` (pennants), `מטבעות`, `קלפים ומדבקות`, `תוכניות` (Derby County 1966, Hajduk Split 2016, more), `תפאורות` and `ארגונים` (tifos and fan-group photos: Ultras, 12p, Fanatics, Sub11, mid-2000s on) | 1927–today, all sports | jpg/png, some raw `.cr2` and `.psd` | no | file names carry date, season or opponent for posters, kits and tifos; the fan-group folders are numbered photos, so browse by eye |
| `היסטורי/רשימות משחקים וטבלאות 1920-1940/` | `רשימת משחקי כדורגל בארץ ישראל 1920-1929.xlsx`: every Eretz Israel game of 1920–1929, Maccabi TA's and everyone else's (date, competition, home, away, ground, referee, score, notes such as scorers and minutes, the source it came from), one tab per season; the `הגביע הנודד 1929` tab is Jerusalem's, its `מכבי א'/ב'` are Hashmonai's teams, not ours. Plus `תוצאות ליגה 1930-1931.pdf`, `תוצאות ליגה 1932-1940.pdf` (every league game: date, host, ground, referee, scorers) and `טבלאות ליגה 1930-1940.pdf`. It is a compilation, so it beats no source but loses to the paper it cites; for 1924–29 it agreed with the press on score and date in almost every official game checked | 1920–1940, football | xlsx + PDF | yes: `טקסט/` beside it holds one CSV per xlsx tab and a `.txt` per PDF | `grep -r` the `טקסט/` folder |
| `היסטורי/קבוצות נוער מרכזיות במכבי תל.gdoc` | notes on the club's main youth teams | football | gdoc | yes | `mp-docs` |
| `פנזין/` | MaccabiPedia's own printed fanzine "לספר אני הגעתי": each issue's final PDF at the top, drafts, edited texts, images and an English version in `גיליון N/` | 2022 on, all sports | PDF (no text) + gdoc texts | gdoc yes | the gdoc texts in each issue's folders (read them with `mp-docs`) hold the articles and interview transcripts. The press clips in `גיליון 1/תמונות` are copies of papers from the archive |
| `כתיבה/` | MaccabiPedia's own writing projects: drafts for a "120 moments" book (one gdoc per moment, plus tracking sheets), a 1938–39 title piece, a 1986/87 season summary, posts | — | gdoc / gsheet | yes | `mp-docs`; the sheets with `mp-drive`. It is secondary: our own writing, so check each fact against a primary source before reusing it |
