# Research Sources on the Shared Google Drive

The research folders on the MaccabiPedia shared Drive: books, archives, interviews,
programmes, memorabilia and early tables. The newspaper scans have their own file
(`.claude/newspaper_archives.md`). All paths are relative to the Drive folder
`מכביפדיה_ראשי/`. Reach them through your local Drive sync.

Each entry below was checked by opening sample files, not by reading folder names. Before
you trust any of it, run the tips at the top of `.claude/maccabipedia_research_sources.md`.

**Not covered here yet, but worth a look:**
- **Press clippings already picked out for Maccabi.** The folder `כתבות מסוננות של …` holds
  one folder per season, 1906 to the 2020s, with `.txt` notes saying which date range was
  scanned. For a game hunt, start here.
- **The per-sport folders:**
  - `כדורסל/`: press per game, results, team photos, posters, tickets, programmes.
  - `כדורעף/`: `משחקים מהעיתונות` (see the newspaper doc), scans, the players sheet.
  - `כדוריד/`: a players CSV.
- **Also:** `תמונות/`, `הנצחה/`, `וידאו/`, and `אחר/סריקות קלסרים מהאגודה`.

**Books, compiled lists and our own writing are secondary sources.** Use them for leads: a
date, an opponent, a score. Round names and any field you are unsure of come from the press
of the time (`.claude/adding_a_game.md` §3b). For league tables, the rule on which source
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
- **PDFs:** run `pdftotext -l 5 <pdf> -` before anything else. Empty output means an
  image-only scan. Text that comes out as Latin junk (`Yrlti'glrt Ul]`) means the OCR ran
  without Hebrew, so treat that file as image-only too.
- **`.gdoc` / `.gsheet` are only links.** The local file holds a `doc_id`, not the text.
  Read the content through the Google Drive connector (`get_file_metadata` gives a snippet,
  `read_file_content` the whole doc) or open the doc in a browser.
- **Thumbs.db and desktop.ini** are Windows litter, not data.

## Books — `ספרים/`

Club books, albums and biographies. Most are page-by-page `.jpg` scans, one folder per
book, some split into `מקור` (raw scan) and `ערוך` (cropped). The PDFs vary; each one's
text layer is listed below.

| Book (folder or file) | Covers | Form | Text |
|---|---|---|---|
| `50 שנה אלופים` | the club's first 50 years, 1906 to the 1950s, football first | jpg pages | no |
| `אלבום היובל למכבי יפו תל-אביב` | jubilee album, printed 1957 | jpg | no |
| `מאה שנים ראשונות` | club centenary book, 1906–2006, football | jpg | no |
| `מכבי תל אביב - אלופים!` (with the author's name) | club history, football | jpg (`מקור`/`ערוך`) | no |
| `מועדון האלופים - אלבום הניצחון` | football season review, 1966–68 | jpg | no |
| `חוברת מכבי תל אביב אלוף אסיה 1969` (+ a `.rar` of the same) | the 1969 Asian club title, football | jpg | no |
| `הדאבל - סיפור הזכייה 1976 77` | the 1976/77 football double | jpg | no |
| `תכניה לקראת עונת 1988-89` | club pre-season magazine, all departments (football and basketball) | jpg | no |
| `אירופה של מכבי תל אביב` | the 1977 European basketball title | jpg | no |
| `החולצה מספר תשע - שייע גלזר`, `הקפטן של הכדורגל הישראלי - אלי פוקס` | biographies of two football players | jpg | no |
| `חיי סביב הכדור - ג'רי בית הלוי` | football player and coach memoir | PDF (phone scan) | no |
| `הכתר הראשון.pdf` | the 1964/65 league season told round by round (Hakoah's first title), with the final table and the season's best XI; football | PDF | no |
| `ליגת ההתאחדות לכדורגל בתקופת המנדט הבריטי-1930-1948.pdf` | every Mandate-era league, 1930–48, results and tables | PDF | **yes** |
| `עומדים בשער ... 1917-1948` | academic history of Mandate-era football | PDF | **yes** |
| `פרויקט תיעוד ענף הכדורעף - השנים שטרם המיסוד 1932-1956` (+ `.gdoc`) | volleyball before the league, 1932–56 | PDF | **yes** |
| `עלייתם ונפילתם של כתבי העת הספורטיביים בישראל.pdf` | essay on Israel's sports magazines, which helps tell which paper covered which years | PDF | **yes** |
| `קשור למכבי בעקיפין/` | general Israeli football and basketball books that mention Maccabi: `100_שנות_כדורגל` and `ספר_הכדורסל_הישראלי` (PDF, no text), Hapoel Ramat Gan's league games, the 1910–28 beginnings of Hebrew football, a second copy of the Mandate league book (PDF, text), two illustrated histories of Israeli sport for 1916–48 and 1948–58, a hall of fame of 50 basketball players, and a study of club ownership (jpg) | mixed | mixed |

The PDFs marked **yes** above (and the Mandate league book and the 1910–28 article in `קשור למכבי בעקיפין/`) carry text, so `pdftotext <pdf> - | grep`
searches them. The bidi output scrambles some letters (`מ‪ð‬דט` for מנדט), so search with a
gap: `מ.{0,3}דט`.

## Archives — `ארכיונים/`

| Folder | What it is | Years / sports | Form | Text | How to search |
|---|---|---|---|---|---|
| `ארכיון_ההתאחדות/תמונות` | the Israel Football Association photo archive: every club and the national team, not only Maccabi | all eras, football | `do<NNNNNN>.jpg`, no caption, no metadata | no | by eye only; nothing in the file says who is in a photo |
| `ארכיון_ההתאחדות/תמונות מסוננות` | the Maccabi photos picked out of it, plus three themed subfolders (a cup final against Maccabi Haifa, Maccabi players in the 1975/76 youth national team, a former coach's collection) | 1920s–1990s, football | `do<NNNNNN> <Hebrew caption>.jpg` | caption in the file name | `ls \| grep` the caption; start here |
| `ארכיון_ההתאחדות/פוסטרים` | national-team match posters | 1990s–2000s, football | jpg | no | by eye |
| `מגזין פנדל/` | Pendel, the youth sports magazine, issue by issue (`<NNN>.pdf` = issue number, in folders of 20; issue 210 is dated 1.11.1980, issue 100 is from 1976) | 1970s–1980, football + basketball | PDF, whole issue | junk (OCR without Hebrew) | render pages and read or OCR them; the issue number dates it roughly. Many issue numbers are missing |
| `פורומים/השחקן ה-12/` | full dump of the 12p fan forum, 2004 onward: two SQLite DBs + raw HTML `.7z` | 2004 to the dump date (in the README), all sports | SQLite | yes | `sqlite3` queries; schema and examples in the `README.md` next to the DB |
| `שם המשחק/<year>/<month>/` | Maccabi articles clipped from the monthly sports magazine Shem HaMischak: interviews, "לא נשכח" history pieces | 1996–2005, mostly basketball, some football | jpg, one file per page | no | file names say month and subject (`שם המשחק 1996 ספטמבר - ראיון עם ...`), so `find -name` first |
| `ארכיונים ציבוריים - איסוף <date>/` | picks from public archives: the Tel Aviv-Jaffa city archive, the Krinitzi house in Ramat Gan, PikiWiki on Wikimedia Commons, and the Wingate Institute catalogue (list only, no images) | 1920s–1980s, football grounds, the club's letters, stadiums | jpg + `מקורות.csv` per archive, a `.tsv` catalogue | csv/tsv yes | read `README - קרא אותי.txt` and each `מקורות.csv`: they give the item link, date, photographer and **terms of use**. Only the PikiWiki images are free to upload |

## Top-level folders

| Folder | What it is | Years / sports | Form | Text | How to search |
|---|---|---|---|---|---|
| `ראיונות/` | recorded interviews with former players and players' families, each with a typed transcript | 1960s–2000s memories, football | `.aac` audio + `.gdoc` transcript (the local file is only a link) | transcript yes | read the transcript through the Drive connector. Its key marks the interviewer's questions in bold and editor notes underlined. A player's memory is a lead, not proof |
| `תוכניות/<season>/<sport>/<competition>/<opponent (ב/ח) date>/` | match-day programmes, scanned page by page, with `מקור`/`ערוך` | 1995/96–2015/16 and 2022/23; mostly basketball (Euroleague), football 2010–14, volleyball 2009–12 and 2022/23 | jpg | no | browse by season and game folder. A personal subfolder holds a few older programmes (a 1978 game, Bnei Yehuda 2008–11, Chelsea away 2015) |
| `אוספים/` | memorabilia photographed or scanned: `כרזות משחק` (match posters, football 1927–2006 with the date in the file name, basketball unnamed), `מדים` (kits per season and sport, cut-outs named `מדים_עונת_<season>_...`), `צעיפים` (scarves), `דגלוני משחק` (pennants), `מטבעות`, `קלפים ומדבקות`, `תוכניות` (Derby County 1966, Hajduk Split 2016, more), `תפאורות` and `ארגונים` (tifos and fan-group photos: Ultras, 12p, Fanatics, Sub11, mid-2000s on) | 1927–today, all sports | jpg/png, some raw `.cr2` and `.psd` | no | file names carry date, season or opponent for posters, kits and tifos; the fan-group folders are numbered photos, so browse by eye |
| `היסטורי/טבלאות ליגה ישנות/` | early league tables and results: 1930–31, 1932/33–1940 (PDF), and `רשימת משחקים 2.xlsx`, a game-by-game list of Eretz Israel football 1920–1929 (date, competition, home, away, ground, referee, score, notes, source; one sheet per season, plus the 1929 Wandering Cup) | 1920–1940, football | PDF + xlsx | yes | `pdftotext`, or open the xlsx (`uv run --with openpyxl`) |
| `היסטורי/קבוצות נוער מרכזיות במכבי תל.gdoc` | notes on the club's main youth teams | football | gdoc | yes | Drive connector |
| `פנזין/` | MaccabiPedia's own printed fanzine "לספר אני הגעתי": each issue's final PDF at the top, drafts, edited texts, images and an English version in `גיליון N/` | 2022 on, all sports | PDF (no text) + gdoc texts | gdoc yes | the gdoc texts in each issue's folders hold the articles and interview transcripts. The press clips in `גיליון 1/תמונות` are copies of papers from the archive |
| `כתיבה/` | MaccabiPedia's own writing projects: drafts for a "120 moments" book (one gdoc per moment, plus tracking sheets), a 1938–39 title piece, a 1986/87 season summary, posts | — | gdoc / gsheet | yes | Drive connector. It is secondary: our own writing, so check each fact against a primary source before reusing it |
