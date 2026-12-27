# MaccabiPedia Structure & Knowledge Base

## 1. Namespaces and Page Prefixes

| Sport | Game Format | Player/Coach Pages | Opponent Pages | Season Pages |
|-------|-------------|-------------------|----------------|--------------|
| **Football** | `משחק:DD-MM-YYYY [Home] נגד [Away] - [Competition]` | `Name` (main namespace) | `Name` (main namespace) | `עונת YYYY/YY` (main namespace) |
| **Basketball** | `כדורסל:DD-MM-YYYY [Home] נגד [Away] - [Competition]` | `כדורסל:Name` | `כדורסל:Name` | `כדורסל:עונת YYYY/YY` |
| **Volleyball** | `כדורעף:DD-MM-YYYY [Home] נגד [Away] - [Competition]` | `כדורעף:Name` | `כדורעף:Name` | `כדורעף:עונת YYYY/YY` |

> **Note:** Football game pages use `משחק:` with **no** space after the colon — no live game page has one. The two spaced `_pageName`s Cargo still returns (`משחק: 11-11-1939 …`, `משחק: 07-02-1970 …`) are stale rows of redirects left by a 2023 move. Build titles with `common/page_names.build_football_game_page_name`. The 1954 Lazio friendly was created with the space on 2026-09-22 and moved; see `.claude/adding_a_game.md`. Football player pages, coaches, referees, and stadiums all live in the **main namespace** with no prefix — e.g. `שגיב יחזקאל`, not `שחקן:שגיב יחזקאל`.

> **Warning:** Some team names (e.g. `הפועל ירושלים`, `מכבי רחובות`) exist in **both** main namespace (as football pages) and `כדורעף:`/`כדורסל:` namespace. Always use the sport-specific prefix for volleyball/basketball operations.

Competition pages use the sport prefix (e.g. `כדורסל:ליגת העל`, `כדורעף:ליגת העל`).

## 2. Core Templates

| Sport | Template |
|-------|----------|
| Football | `קטלוג משחקים` |
| Basketball | `משחק כדורסל` (quarter points, optional overtime) |
| Volleyball | `משחק כדורעף` (set-by-set results) |

## 3. Page Purging
After uploading/updating a game, purge all related pages using a **batch purge** (collect a `set[str]`, one `purge(forcelinkupdate=True)` at the end).

**Football** (all pages in main namespace):
1. Opponent page — `Name`
2. Season page — `עונת YYYY/YY`
3. Competition page — `Name`
4. Stadium page — `Name`
5. Maccabi players — `Name` (no `שחקן:` prefix; confirmed `שחקן:Name` does not exist)
6. Maccabi coach + Opponent coach — `Name`
7. Referee — `Name`

**Volleyball** (all pages under `כדורעף:` prefix, confirmed via GH Actions logs + wiki API):
1. Opponent page — `כדורעף:Name`
2. Season page — `כדורעף:עונת YYYY/YY`
3. Competition page — `כדורעף:Name`
4. Stadium page — main namespace (stadium pages do **not** exist on the wiki yet; all purges are skipped)
5. Players, coaches, referees — `כדורעף:Name` (not purged yet; the uploader fills these fields from IVA DataProject but does not purge their pages)

Filter maccabistats sentinel values before purging: skip `"Cant found coach"`, `"Cant found referee"`, etc.
Only purge related pages if the game page was actually saved (not skipped).

**A brand-new game page must be purged before you check it.** Its save-time render
queries `Games_Events` by its own `_pageID` while that parse is still storing the rows,
so the cached HTML has the header, venue and `כתבה` links but **no lineups or events**.
`action=parse&page=` serves that cache. Purge the page, then parse. Seen on 2026-09-22
on the 1958 IFK Göteborg friendly. Before the first save, a parse of the *unsaved*
text shows `Error 1064 ... _PageID= AND Team=` — the page has no id yet. That error is
expected there and is not a template bug.

## 4. Date & Naming Conventions
- Date format: `DD-MM-YYYY` (dashes) in page titles.
- `בית חוץ` parameter: strictly `"בית"`, `"חוץ"`, or `"נייטרלי"`.
- Unknown time (`00:00`) → upload as empty string `''`.
- URLs: `https://www.maccabipedia.co.il/Page_Title_With_Underscores` — no `index.php?title=...`.

## 5. Querying Data (Cargo API)
Prefer Cargo over scraping wiki text.
- **Endpoint**: `https://www.maccabipedia.co.il/index.php?title=Special:CargoExport&format=json`
- **Main tables**: `Football_Games`, `Basketball_Games`, `Volleyball_Games`
- **Explore all tables**: `https://www.maccabipedia.co.il/Special:CargoTables`
- Find game page names by querying Cargo by date and extracting `_pageName`.
- **Two Cargo endpoints exist:**
  - `Special:CargoExport` — allows `_pageName` directly, returns flat JSON arrays
  - `action=cargoquery` (API) — rejects field aliases starting with `_`. Must alias: `_pageName=pageName`. The MCP server handles this automatically.
- **MCP server:** Use `mcp__maccabipedia__query_cargo` — it uses `action=cargoquery` and auto-aliases underscore fields so callers can just write `_pageName`.

### The `Team` integer in player-event tables

The per-player event tables store `Team` as an **Integer** (not a Hebrew string), written by each sport's `#cargo_store` template — the bot never writes the numeric value. Maccabi is `1` in all sports, but the opponent value differs:

| Sport | Table | Maccabi | Opponent |
|---|---|---|---|
| Football | `Games_Events` | `1` | `0` |
| Basketball | `Basketball_Player_Game_Events_Summary` | `1` | `0` |
| Volleyball | `Volleyball_Players_Game_Events` | `1` | **`2`** |

Why volleyball differs: the storing template `תבנית:משחק כדורעף/הזנת אירועי שחקנים` hardcodes `|Team={{#תנאי: {{{האם יריבה|}}} |2 |1}}`, while football's `תבנית:קטלוג משחקים/הזנת אירועי משחק לטבלת אירועי משחק` maps the wikitext tokens `מכבי→1` / `יריבה→0`. The encodings were authored independently and never unified.

All stats consumer templates filter Maccabi rows with `Team=1`, so the mismatch is latent — it only matters for queries that target **opponent** rows explicitly (football/basketball `Team=0`, volleyball `Team=2`). Note a player can have rows on both sides of the same table from stints at other clubs (e.g. ערן זהבי has opponent-row events from his הפועל ת"א years).

### Cargo name fields hold normalized values, not page titles

- `Football_Games.Opponent` (and similar name fields) pass through
  `תבנית:המרות/שם ללא גרש וגרשיים` — quotes/geresh are STRIPPED, so the value
  (`ביתר ירושלים`) is usually a **redirect** to the real page (`בית"ר ירושלים`).
  Resolve via `api.php?action=query&redirects=1` before treating values as titles.
- Title formats for linked entities: football referees `כדורגל:<שם> (שופט)`
  (from `Football_Games.Refs` — football-only field); volleyball halls
  `כדורעף:<אולם> (אולם)`, opponent centers `כדורעף:<שם> (מרכז)`; basketball has
  NO club page (`כדורסל:מכבי תל אביב` is missing on prod, redlinked there too).
- `api.php` accepts POST through the edge proxy (only the `Special:Export`
  form rejects POST) — use POST for batched title queries to avoid 414s.
- Profile templates pick photos with `{{#קיים: קובץ:X}}` — `#ifexist` on a
  `קובץ:` title checks the LOCAL description page only (never foreign repos),
  so a wiki copy needs the description pages imported even when binaries come
  from a ForeignAPIRepo. Each sport's profiles table records the chosen photo
  in `ProfilePicture` (e.g. `Eran Zahavi Profile.png`).

### Where Cargo declarations and stores live (template layout)

- Almost every `#cargo_declare` lives on a dedicated template under `תבנית:טבלאות מידע/<table name in Hebrew>` (exception: `תבנית:קטלוג כרטיסים` declares `Tickets_Catalog` inline and is transcluded like a content template) (e.g. `תבנית:טבלאות מידע/משחקי כדורגל` declares `Football_Games`). These are **never transcluded by content pages**. Enumerate them via `api.php?action=query&list=pageswithprop&pwppropname=CargoTableName` (64 tables as of June 2026).
- Only **2** templates use `#cargo_attach`, both basketball (`משחק כדורסל/שמירת משחק לקארגו`, `…/שמירת נתוני שחקנים/שמירת שחקן`). Enumerate via `pwppropname=CargoAttachedTable`.
- Everything else stores via `#cargo_store` directly inside the content templates (e.g. `תבנית:קטלוג משחקים` stores `Football_Games`, `Games_Events`, `Games_Referees`, `Games_Videos`, `Football_Games_Uniforms` inline). Consequence: Cargo's "recreate data" tooling (which re-parses only pages transcluding declaring/attached templates) rebuilds almost nothing on this wiki — rows exist because they're written at page-save time. The mapping tables (`Days_In_Week`, `מיפוי…`) are stored by parsing the declaring template page itself.
- Third source: **central data-entry pages** — the whole `Competitions` / `Basketball_Competitions` / `Volleyball_Competitions` catalog is stored from one page per sport (`הזנת מפעלי כדורגל/כדורסל/כדורעף`), not from the competition pages (those store only `Football_Competitions_Map`). The player/season stat queries INNER-join these catalogs (League/Trophy/International/Official flags), so a wiki copy missing the הזנת pages renders every aggregate as 0.

## 6. Redirects
Hebrew redirect syntax: `#הפניה [[Target_Page_Name]]`
- Basketball seasons: canonical = `כדורסל:עונת YYYY/YY`, redirect from `כדורסל:YYYY/YY`.

## 7. Game Media Files

**Tickets** (`File:` pages):
- Football: `כרטיס משחק 23 באוגוסט 2026.jpg` + `{{תיוג כרטיס משחק}}` — no parameter: the template reads the date **out of the file name**, so the name format is load-bearing (two-digit day; only .jpg/.jpeg/.png are stripped)
- Basketball: `כרטיס משחק כדורסל DD-MM-YYYY.jpg` + `{{תיוג כרטיס משחק כדורסל|משחק=PAGE_NAME}}`
- Volleyball: `כרטיס משחק כדורעף DD-MM-YYYY.jpg` + `{{תיוג כרטיס משחק כדורעף|משחק=PAGE_NAME}}`
- Upload path for all three: send the files (as files, not photos) in the tickets Telegram group (`maintenance/tickets/telegram_ticket_bot.py`, workflow `upload_tickets_from_telegram.yaml`, every 2 h). The bot works only in groups whitelisted in the `TELEGRAM_TICKETS_ALLOWED_CHAT_IDS` secret, where every member may upload; private chats are ignored. It renames to the convention above, so incoming names only need a sport + date.
- **A basketball home ticket with no printed date can be dated by its serial number.** On the club's yellow and blue tickets the upper number printed over the sponsors' strip (and the lower one on the right, under the league's logo) rises with the game date: 4337667 on 20-10-2016, 5408005 on 19-10-2017, 5671526 on 28-12-2017, 5740881 on 18-01-2018, 7100729 on 23-05-2019. The lower number on the left (6 digits, later 7) does not rise steadily, so ignore it. Find the wiki's dated tickets just below and just above, then look for the home game against that opponent between them. It is an inference: a ticket sold long before its game may carry a lower number, so check that the next home game against the same opponent does not fit too, and tell the owner the date is inferred. Tickets of 2015/16 checked so far carry no such numbers
- Per-season category auto-assigned: `קטגוריה:כרטיסי משחק כדורסל מעונת YYYY/YY`
- Each season with tickets has a dedicated page `כרטיסי משחק כדורסל YYYY/YY` containing just `{{כרטיסי עונה|ענף=כדורסל|עונה=YYYY/YY}}` — the template renders the tabbed visualization (league/cup/europe/other) by querying the per-season category. After uploading tickets for a new season, create this page if missing.

**Posters** (`File:` pages):
- Basketball: `{{תיוג כרזת כדורסל|משחק=PAGE_NAME}}`
- If no matching game page found in Cargo, upload with `{{תיוג כרזת כדורסל}}` (no `משחק=`) for tracking
- Filename convention: `כרזת משחק כדורסל DD-MM-YYYY.jpg`

**Newspapers** (`File:` pages, template `{{תיוג עיתונים}}`):
- File naming: `{שם_עיתון}_{תאריך_המשחק}_{שם_היריבה}_{מספר}_{(תאריך_פרסום)}`
- Football files in practice: `<עיתון> <DD-MM-YYYY publication> <סיווג> משחק <מפעל> <יריבה> (ב/ח/נ) (<DD.MM.YYYY match>).jpg`, e.g. `חרות 04-07-1954 סיקור משחק גביע מכבי נתניה (נ) (03.07.1954).jpg` (older files). New uploads go through the `upload-newspaper` skill and its tool, which builds `<עיתון> <date> <סיווג> <opponent> (<game date>).jpg` for football (no sport word, competition or venue) and the `{{תיוג עיתונים}}` text; see `.claude/skills/upload-newspaper/rules.md`. A clip with no game page (a youth or children's team, a club piece; `--no-game-because`) is `<עיתון> <date> אחר <description>.jpg` with `{{תיוג עיתונים|...|ללא משחק=כן}}` and no `שיוך משחק`, then `נושא: [[<article>]]`: the template keeps its browse categories and skips its two "no game link" tracking ones (football only so far).

**Check the thumbnail after every upload.** The game page embeds each clipping as a
338px thumbnail (`/images/thumb/.../338px-<name>`). Prod does not always generate it:
on 2026-09-22 the second of two clippings uploaded a minute apart had every size but
338px. The missing thumb answers **301 to `/Images/thumb/...`** (a wiki 404 page), so the
game page shows a broken image while the file page itself looks fine. Check each `src`
under `/images/thumb/` on the game page with `curl -w "%{http_code}"`. To fix a
missing size, request it: `api.php?action=query&prop=imageinfo&iiprop=url&iiurlwidth=338&titles=קובץ:<name>`
generates the file and the URL returns 200 right away.


**`|טבלת ליגה=<file>` on a game page is a standings scan, and a primary source.**
Most tables are not in the field: the page finds the file by its name (`upload-newspaper/rules.md`, "League
tables"), so look at the rendered page, not its text. `תבנית:קטלוג משחקים` takes the field, and 72 European group games carry a newspaper/UEFA
table "after matchday N" (search the parameter allowing a space before `=`) — for the last matchday, the final table. Checked in
September 2026 against en.wikipedia/RSSSF/wildstat: the scans won twice (1980/81
Intertoto goals, 1970/71 counting a walkover). Look here before trusting an online
database for an old table. Details: `.claude/season_page_tables.md`.

**Category sort keys (every `File:` upload):**
- A file sorts within its category by its **page title** unless given a sort key — `[[קטגוריה:X|sortkey]]`. Before deciding, **always check how existing similar uploads in the same category sort and match them** — staying consistent with the collection matters more than any general rule.
- The common default is a **year** key (e.g. a season's ending year), but not always — some collections sort by date, opponent, or another field. So don't assume: confirm against the siblings, then set the matching key or consciously accept the default title-order.
- Example: basketball season team photos (`כדורסל - תמונה קבוצתית YYYY-YY.jpg`, category `כדורסל/תמונות קבוצתיות`) use the season's **ending year** (`2010/11 → |2011`).

## 7b. Renaming (Moving) a Game Page

Renaming a game page (wrong home/away orientation, a title typo, or an opponent-name change) means updating **everything keyed to the old title** — and not all of it lives in Cargo. Applies to all sports (football `משחק:`, volleyball `כדורעף:`, basketball `כדורסל:`).

**Opponent names follow the club's name at the time, as the press of the time printed it, not the IFA register.** Example: Kiryat Shmona is `הפועל קרית שמונה` before the 2000 merger and `עירוני קריית שמונה` from 2000 (the club's, the press's and he.wikipedia's name), although the IFA registers the merged club as Hapoel. A source site that flips between names is not a rename: check the press before "standardising" on either.

**Title convention:** `<prefix>:DD-MM-YYYY <home> נגד <away> - <competition>` — the home team is listed first. Home game → Maccabi first + `בית חוץ=בית`; away → opponent first + `בית חוץ=חוץ`. A leg officially hosted by Maccabi but **relocated abroad** (e.g. the CEV ban on matches in Israel) is still `בית` per the official designation, even though the stadium is foreign.

When researching a neutral-venue game's designation: Yedioth box scores list the **winner** first, so their order is no evidence of which team was at home.

**Use the script, never a bare `page.move()`:** `maintenance/media_links/move_game_page.py` (`--moves` TSV, dry run unless `--apply`) does steps 1 and 3–5 below in the safe order, verifies Cargo (step 6) and refuses date changes unless told (step 7). It treats the old title **and every redirect to it** (spaced `משחק: X`, spelling redirects) as old names: it retags File pages tagged with any of them, rewrites `[[links]]` to them in every page that links them (sibling games, player and article prose, the redirects themselves so none becomes a double redirect, the page's own summary), and purges files first, then pages: files already tagged with the new title, football tickets of the date (found by file name), every page that links an old name whether edited or not (a season, date, referee or category page lists the game from Cargo, and its link table names the old title until purged), the opponent pages with their hub, and the pages the game links to. `purge_pages` resolves redirects (`redirects=True`), so a season linked as `2024/25` purges `עונת 2024/25`, not the redirect. The new title may be a one-revision redirect back to the old one (a page moved back after a wrong move). For an opponent rename, give the new opponent as a 4th TSV column: the script sets `שם יריבה`/`קבוצה1`/`קבוצה2` (only values equal to the old opponent, never `אצטדיון`) before the move, and refuses if the page's opponent is not the one in the old title. It does NOT do steps 0 and 2: run the full-text search for the old title yourself (a template parameter outside File pages that names the game as a plain string is no link, so the script cannot see it), and after an orientation swap set `בית חוץ` on the moved page yourself. Deciding the new title is also yours: evidence first (press, fixture lists, the home/away rules above). Between 2026-11-16 and 11-21, one-off scripts moved game pages in all three sports with bare `page.move()` and retagged no files; about 135 tags were left on redirects (85 football press, 3 football posters, 1 photo, the rest basketball/volleyball). Nobody saw it until 2026-12-09, because a file keeps its old categories until it is re-parsed. The re-parse most likely came with an unrelated edit to `תבנית:תיוג עיתונים` on 12-08 (a guess from the timing, not proven). **A move that leaves tags behind breaks weeks later, not on the day of the move.** After a move done by hand on the wiki, run `find_broken_media_links.py --out findings.json` (read-only, a few minutes): it lists any tag that names a redirect or a missing page, and `retag_moved_media.py --findings findings.json` fixes the ones its guard allows.

**Why a redirect does not save the files:** a link through a redirect works, but every media template finds its game with an exact-title Cargo lookup (`_pageTitle=` / `gamePage=`), which does not follow redirects. Where the game page shows the file from that lookup (football press, photos, programmes, scarves; basketball tickets; basketball/volleyball posters), the file disappears from the gallery. Elsewhere it loses only its derived categories. Basketball/volleyball press and media galleries read the date in the tag, so they break only when the date is wrong too.

**A tag that names a page that does not exist is usually a rename, not a typo.** A page moved without a redirect (unticking "leave a redirect" by hand, or a bot move with `noredirect`) leaves its files naming a title that is gone, and it looks exactly like a typo. On 2026-12-09 all six "missing" game titles were such renames (MaccabiBot in October and November, and moves by hand in 2025 and 2026), even `המפעיל` for `המעפיל` and `1931` for `1981`. Their logs had no deletion: the redirect was never made. So read the old title's move log (`list=logevents&letype=move&letitle=<old title>`) before calling a tag a typo or asking anyone. `find_broken_media_links.py` does this by itself: for a missing title it follows the move log to the page that exists now, and the guard then judges it like a redirect (an opponent or club rename still goes to a person, now with the target to check).

**Steps:**

0. **Enumerate every reference first (catch-all).** Run a full-text wiki search for the OLD page title across **all namespaces** (`Special:Search`, or MCP `search_pages(query=<old title>, namespace=None)`) — this is the backstop that doesn't depend on knowing the mechanisms. It surfaces file pages (`תיוג` params), sibling games (series-nav), season/list/prose pages, and anything else that names the page **as a string** — including references that the link table and `Special:WhatLinksHere` miss, because template params stored as plain strings (e.g. `משחק=`, `שיוך משחק=`, `משחק קודם בסדרה=`) aren't always wikilinks. Update every hit via the steps below, then **re-run the search after the move** to confirm nothing still points at the old title.
1. **Move** the page to the corrected title **with the redirect kept**, then null-edit the new page (Cargo keeps the old `_pageName` until a save), and only then retag (steps 3–4). Keep the redirect: YouTube descriptions and outside links use the old URL, and the volleyball uploader's exact-title `exists()` check skips a redirect instead of recreating the page (the volleyball duplicate pages were the no-redirect case). The football uploader runs with `overwrite_existing_pages=False` (`gamesbot.py`), so it skips an existing title, a redirect included, and the basketball one can overwrite a redirect with a fresh page. Either way a source that still produces the old name must be fixed too (for football, a `TeamNameChanger` in maccabistats, as done for Kiryat Shmona). Retagging before the move saves each file against a title that does not exist yet, so the file parses with a Cargo miss and nothing re-parses it later on this host. A file still naming the old title does not point at a vanished page: it silently drops off the gallery, and `#קיים` still says the page exists, so the `#קיים`-based categories never catch it.
2. **Content** — if orientation changed, set the game template's `בית חוץ` to match the new title (`בית`/`חוץ`). Result fields (Maccabi sets/score first) are unaffected.
3. **Attached media files — the easy-to-miss part (NOT all in Cargo).** Tickets / posters / programmes / newspaper-coverage are `File:` pages whose `{{תיוג …}}` template names the game in a game-page param. **The invariant across every media type: the link IS that param — edit it to the new title and the file's auto-derived categories (opponent / season / home-away / win-loss / stage) and any Cargo row re-derive.** Photos, programmes and scarves also write a category named `<game title>/תמונות`, `/תוכניית משחק`, `/צעיפים`, which the game page gallery reads; it follows the param edit like everything else. Template + param by type and sport (names differ — don't assume one form):
   - **ticket** — **football `{{תיוג כרטיס משחק}}` has no game param at all**: it takes the date from the file name (`כרטיס משחק <d בMonth Y>.jpg`), so only a move that changes the date affects it, and then the file must be renamed. Basketball/volleyball `{{תיוג כרטיס משחק <sport>|משחק=}}`; **basketball also writes a `Basketball_Game_Tickets` (gamePage) row**, which is how the game page shows it. Volleyball tickets are shown by file name.
   - **poster** — volleyball `{{תיוג כרזת משחק|ענף=כדורעף|משחק=}}`; **football `{{תיוג כרזת כדורגל|משחק=}}`, basketball `{{תיוג כרזת כדורסל|משחק=}}`** (per-sport wrappers, `משחק=` only). All write a `<Sport>_Game_Posters` row (`fileName`,`gamePage`).
   - **newspaper** — volleyball/basketball `{{תיוג עיתוני <sport>|…|שיוך משחק=}}`; **football the generic `{{תיוג עיתונים|…|שיוך משחק=}}`** (no sport suffix). Param is `שיוך משחק`, not `משחק`.

   **Finding the files:** posters & tickets are named by the **match date**, so an ns=6 search for the game's `DD-MM-YYYY` finds them (and `<Sport>_Game_Posters WHERE gamePage='<old title>'` for posters). **Newspaper files are named by the PUBLICATION date, which routinely differs from the match date — a match-date search MISSES them**, and newspapers are the most numerous media type. Find newspaper coverage by searching ns=6 for the **opponent / game-title string**, or via the per-game category (football `עיתונות למשחק מה-<day> ב<month> <year>` — Hebrew long date, no sport word, no dashes, e.g. `עיתונות למשחק מה-29 באוגוסט 1954`, confirmed 2026-09 on live file pages; other sports `עיתונות למשחק <sport> מה-<match-date>`). For each hit, edit its game-page param to the new title.
4. **Series navigation** — sibling game pages point here via `משחק קודם בסדרה` / `משחק הבא בסדרה` (basketball, volleyball) or `משחק1`/`משחק2`/`משחק3` (football). Update those to the new title (§7c).
5. **Purge** (`forcelinkupdate`): the renamed page, every updated `File:` page, and all aggregators that list it via Cargo — season, opponent, stadium, competition, referee pages (§3) — plus `עמוד ראשי` and `פורטל שחקנים`. The season/opponent/stadium/referee/adjacent-date backlinks are Cargo/template-generated; they follow the move **only after a purge** and are NOT hardcoded breakage.
6. **Verify** — `<Sport>_Games` Cargo shows exactly one row at the new title and none at the old one, with the correct `HomeAway`; attached files now name the new title. Do not use tracking categories as proof: they lag (a file is re-categorised only when re-parsed), and only some catch a redirect tag. Basketball/volleyball `עיתוני <sport> ללא שיוך תקין למשחק` does (a Cargo miss); `עיתוני <sport> עם שיוך לא תקין למשחק` does not (it uses `#קיים`, which is true for a redirect). Football `קטעי עיתונות עם שיוך לא תקין למשחק` does, but 300+ files with an empty game param hide the real ones. Posters and photos have no such category. `find_broken_media_links.py` reads the file text and is the check to trust.
7. **Date changes** — football tickets and posters, volleyball tickets and volleyball scarves are found by the date in their FILE NAME, so a move that changes the date also needs those files renamed (then null-edited). The script refuses a date change unless given `--allow-date-change`, and then reminds you of this step.

**Finding rename-worthy games:** duplicates → `<Sport>_Games GROUP BY Date,Opponent,Competition HAVING COUNT(*)>1`; orientation/typo → reconstruct the expected title from (`Date`,`Opponent`,`Competition`,`HomeAway`) and diff against `_pageName`.

## 7c. Series Links Between Games

Games of one tie or series (a two-legged cup or European tie, a replay, a basketball
best-of-5 playoff, a volleyball playoff series) link to each other through parameters of the
game template. The link is **display-only**: no Cargo column stores it, so it cannot be
queried. To list the pages that use it, take the template's `embeddedin` and read the page text.

| | Football `קטלוג משחקים` | Basketball `משחק כדורסל`, volleyball `משחק כדורעף` |
|---|---|---|
| Parameters | `משחק1`, `משחק2`, `משחק3`: the number is the game's place in the tie | `משחק קודם בסדרה`, `משחק הבא בסדרה` |
| Value | a full wikilink labelled with the score, shown as-is: `[[משחק:12-09-1953 מכבי ירושלים נגד מכבי תל אביב - גביע המדינה\|מכבי ירושלים 0 - 4 מכבי תל אביב]]` | the bare page title, no `[[ ]]`; the template builds the link |
| Each page names | every other game of the tie, never itself | only the game before it and the game after it |
| Bad entry (target page missing) | `קטגוריה:משחקים המפנים למשחק בסדרה ללא עמוד` | `קטגוריה:משחקי כדורסל עם הזנת משחק קודם בסדרה שגויה`, `… הבא בסדרה שגויה`, and the same two for `כדורעף` |

**Why two conventions.** Football ties are two games. There is one three-game tie, the 1961
State Cup against שמשון תל אביב, whose third game was a replay. Basketball series run up
to game 5 (`Leg` = `גמר - משחק 5`), and numbered slots would make every game list four
others. Both conventions stay, decided 2026-10-03: don't migrate football to previous/next.

**Rules:**
- **Link both ways.** Every game of a series names the others. A one-way link is the usual
  error, and no category catches it, because the checks test only that the target page exists.
- **Football `משחק:` is a title prefix in the main namespace, not a namespace** (unlike
  `כדורסל:`/`כדורעף:`). So `משחק: X` with a space is a *different* title, usually a redirect
  left by an old move. Old series values written that way still work through the redirect.
- **Football:** the check reads the title between `[[` and the first `|` or `]`. A bare title
  with no `[[ ]]` is flagged, since the template would show it as plain text, not a link. The
  check runs for friendlies too: it sits in the "official and unofficial" tracking block.
- **Basketball/volleyball:** the check runs only when the parameter is filled. Until
  2026-10-03 the volleyball template added both categories to every game with an empty
  parameter (about 1,300 false members). Basketball always had the guard.
- Each filled parameter costs one `#קיים`, an expensive parser function.
- Renaming a game means updating its siblings' series parameters (§7b step 4).

**State measured 2026-10-03:** football had 227 pages with 230 links (4 one-way, 0 missing).
Basketball had 10 linked pages out of 280 series games (games whose `Leg` holds `משחק N`).
Volleyball had 294 pages (2 links to missing pages, 4 one-way).
All were fixed on 2026-10-03. By 2026-10-17 every basketball series was linked (156 series), and
every official European basketball game had a stage label; only games not yet played lack one.

### Basketball stage labels (`שלב במפעל`) for series

The series links come from the stage label: a game is found as part of a series only when its
label reads `<round> - משחק N`. Rules settled 2026-10-10 to 2026-10-17:

| Games | Label |
|---|---|
| Regular-season rounds | `מחזור N`, and **only** these. Euroleague playoff games were labelled `מחזור 1…5` until 2026-10-10, which mixed them with the season's real rounds 1–5 |
| A group stage | `<stage> - מחזור N`, numbered by date within the stage: `טופ 16 - מחזור N`, the European Cup groups of 1967–1996 as in the table below (mostly the Israeli press name), `שלב ראשון` / `שלב שני - מחזור N` (1996–2001), `שלב הבתים - מחזור N` (Korać), `32 האחרונות - מחזור N` (EuroCup). The ending tells a group round (`מחזור`) from a game in a tie (`משחק`). Seasons with two group stages are why the round stays in the label (football's `שלב הבתים` alone would be ambiguous) |
| Euroleague playoffs, 2004/05 on, with or without groups | `הצלבה - משחק N` |
| Knockout series after a group stage, before the Euroleague era (1991/92, the 1996–2001 eighth-finals and quarter-finals, the 1993/94 Korać quarter-final) | the round: `שמינית גמר - משחק N`, `רבע גמר - משחק N`. Name the round, because in some seasons Maccabi played both |
| Euroleague play-in | `פליי-אין` (a single game, not a series) |
| Final Four | `חצי גמר`, `גמר`, `משחק על המקום השלישי` (no `פיינל פור -` prefix) |
| Knockout rounds before the groups and older ties | the round as linguasport names it: `סיבוב מוקדם`, `סיבוב ראשון`, `סיבוב שני`, `32 האחרונות`, `שמינית גמר`, `רבע גמר`, `חצי גמר`, `גמר`, `- משחק N`. Kept even where it isn't literal (a "1/8" round with 14 teams; Wikipedia calls it "Second round"): the owner's decision, 2026-10-16 |
| A deciding game after a tied two-legged tie | the next number, `<round> - משחק 3`; the page's summary says it was a decider |

**European Cup groups, 1967–1996: the name the Israeli press used.** Linguasport's names
(quarter-final group, semi-final group, "1/8") are not what readers here knew. The owner chose
the press name on 2026-11-07, after Oren relabelled 1976/77, from one Yedioth clipping per season:

| Seasons | Label |
|---|---|
| 1967/68, 1968/69, 1972/73–1975/76 | `רבע גמר - מחזור N` (the press also said "רבע הגמר"; 1967/68's press said "שלב חצי הגמר", still open) |
| 1976/77–1990/91, the final group | `בית הגמר - מחזור N` |
| 1978/79–1981/82, the first of two groups | `הבית המוקדם - מחזור N` |
| 1991/92, 1994/95, 1995/96 | `בית הגמר - מחזור N` |
| 1992/93 | `שמינית גמר - מחזור N`, unchanged and still open. The format was the same as the seasons around it (two groups of 8), but the headlines say "בית רבע-הגמר" and only the text says "בית-הגמר" |
| 1993/94 | not in this table: Maccabi played the Korać Cup that season (`שלב הבתים`, row above) |

Only 1967/68 and 1992/93 depart from the press, and only until the owner decides them; don't
relabel them on the rule above. The season pages already said "בית הגמר" in their Euroleague
table titles and achievements lists. To check another season, search the Yedioth single pages
(`.claude/newspaper_archives.md`). Their text layer stores each Hebrew word reversed and the words
of a line out of order: reverse each word, then look for `בית` next to `גמר` / `מוקדם` (or
`רבע` / `חצי` next to `גמר`) in either order, allowing a ה, a hyphen and a word between them
("בית רבע-הגמר").

**Proving the stage:** the Euroleague's official record names the phase of a game (checked for
2003/04–2023/24; `api-live.euroleague.net/v1/games?seasonCode=E2011&gameCode=179` gives
`phasetypename="Playoffs"`). The season code and game code come from the page's own Euroleague
link in `כתבה`. For older seasons, use linguasport's season page, which the game pages cite: it
lists each tie under its round heading (`1/8 FINAL`, `1/4 FINAL`).

**Finding unlabelled series:** a series shows up as three or more games against one opponent in
one competition within about 25 days. A round-robin group (`בית הגמר`) also matches that
pattern but is not a series. The threshold misses 2-game series: the 2004/05 quarter-final (best of
3, won 2–0) was only found through the Euroleague record.

**Home/away for a relocated game** follows the official designation, not where it was played.
Maccabi's 2023/24 and 2024/25 Euroleague home games in Belgrade are `בית`; Brno and CSKA's 1977
home games against Maccabi, played on Belgian courts (both clubs refused to play in Israel, so
Maccabi's home games became technical wins), are `חוץ`, with the Belgian hall in `אצטדיון`. `נייטרלי` is for a genuinely neutral venue (Final Four, cup final).

**Opponent names:** use the name the wiki already uses for that club, so one club has one name
across seasons. Check for it before naming an opponent (Spirou Charleroi was already
`שרלרואה`). Many established names are sponsor names, kept on purpose (`סקבוליני פזארו`,
`איניס וארזה`, `קחאסול סביליה`); don't rename those. The fixes were for names that hid which club
it was: the 1999/00 "Paf Wennington" games are `פורטיטודו בולוניה`, the name its other games
use. The club that played as Kingston in 1985/86 and 1990/91 stays `גילפורד קינגס` in all 4 games.

**Checking a European game, three sources** (each one wrong somewhere, so a fix needs two that agree):
- **linguasport** season pages (cited on the game pages): round headings, pairings, scores home team
  first, and footnotes (forfeits, neutral venues). Its dates are the round's reference date, so a
  game may have been played a day or two earlier.
- **English Wikipedia** season articles, read as raw text (`index.php?title=…&action=raw`). Its group
  tables can be wrong (1978/79: 376–299 where the four games add to 347–294), and so can its leg
  order (1967/68 Gießen). The "Maccabi Tel Aviv B.C. in international competitions" article lists
  every game, with occasional score slips (Crystal Palace 1980: 83–74 for 83–75).
- **Yedioth Ahronoth** scans (`.claude/newspaper_archives.md`), searched by exact score in the days
  after the game: the primary source, and the one that settles a disagreement between the other two.

### Volleyball playoff series that carried regular-season results

In some late-1990s and early-2000s seasons, a playoff series counted the two teams' regular-season
meetings as its first games. The press then called the first playoff game "משחק 3". The owner
decided on 2026-11-21, after asking a volleyball editor, to number the way the press did:

- The regular-season meetings keep their league label (`מחזור N`, or `פלייאוף - מחזור N`).
- The playoff games start at `משחק 3`: `פלייאוף - חצי גמר משחק 3`, `4`, `5`.
- The season page carries the marker in `|הערת משחקים ליגה=` (shown under the league games list),
  not in `|סיכום העונה=`:
  `משחקי הפלייאוף גררו את תוצאות משחקי הליגה הסדירה, ולכן הסדרות התחילו במשחק מספר 3.`

Seasons numbered this way: 1997/98 (semi-final and final), 1998/99, 1999/00, 2002/03 (semi-finals
against Mateh Asher). Before you renumber a season, confirm in the press that the series counted
the earlier meetings: the paper's series score after a playoff game must equal the carried games
plus the playoff games. A series played in full from game 1 (1991/92's semi-final and third-place
series) keeps `משחק 1` onward.

**Home, away or neutral in European tournaments played at one venue:** go by where the game was
played. A game against the host is `חוץ`, and a game against another visiting team is `נייטרלי`.
For example: the CEV Cup tournaments in Moers (1997) and Lausanne (1999), and both CSKA Sofia
qualifiers in Sofia (2001). The game title is not reordered.

## 8. Non-Game Entities

**Fan Songs** (`שיר:` namespace, template `{{שיר}}`):
- Parameters: `קטגוריה`, `שם השיר`, `עונת בכורה`, `על השיר`, `ביצוע לשיר`, `מילים`

**SEO / OpenGraph metadata** (WikiSEO): the only `{{#seo:}}` call is in `תבנית:מטה נתונים על העמוד` (title in `title_mode=replace`, description, keywords, image). Per-entity wrappers call it: `שיר/מטה נתונים על העמוד` (from `{{שיר}}`; title `שיר: <name> – מכביפדיה`, image always the default logo), `פרופיל/מטה נתונים על העמוד` (from `{{פרופיל}}`), `קטלוג משחקים/מטה נתונים על העמוד`. **`פרופיל כדורגל` (football player pages) never calls it** — those pages get only WikiSEO defaults (page title, logo, no description). Pages with no `#seo` call still get og tags from the defaults. To check what a page sets, `action=parse&prop=properties` lists the `title`/`description`/`keywords` page props; `prop=headhtml` does NOT include WikiSEO's tags — fetch the rendered page for those.

## 8b. Season Pages: the Titles Section (`|הישגים=`)

All three sports keep a season's titles in one parameter of the season template
(`{{עונת כדורגל}}` / `{{עונת כדורסל}}` / `{{עונת כדורעף}}`), comma-separated, each entry
`Competition^result`:
`|הישגים=ליגת העל^זכיה, גביע המדינה^גמר, גביע הטוטו^חצי גמר, אלוף האלופים^זכיה, ליגת האלופות^שלב הבתים`.
The result may be empty (`גביע המדינה^`) while the competition is still running.

- **The page shows the entries in the order they are written.** The display templates
  (`עונת כדורגל/הצגת הישגים עונתיים`, `עונת כדורסל/הצגת הישגים עונתיים`, `עונת כדורעף/הישגים`)
  print the array as is, with no sort. In a separate pass over the same list, the same
  templates store each entry as a row of `Achievements` / `Basketball_Achievements` /
  `Volleyball_Achievements` (`Season`, `Competition`, `Achievement`). Football strips quote
  characters from `Competition` before storing it (`המרות/שם ללא גרש וגרשיים`). Row order in
  those tables carries no meaning.
- **Order is by importance, the same every season** (agreed by the team 2026-11-14):
  1. league
  2. State Cup (Mandate era: the Eretz Israel Cup)
  3. league cup (Toto in football; Winner/Chance in basketball)
  4. Super Cup
  5. other domestic cups (Leibowitz Cup, Shimshon Shield, Federation Shield, …)
  6. Europe, by tier: the champions' competition (Champions League / European Cup / EuroLeague)
     → Cup Winners' Cup → the next cups (Europa League / UEFA Cup, CEV Cup, Korać Cup, EuroCup)
     → Conference League, Challenge Cup, Intertoto
  7. other international (Asian Cup, Adriatic League, Intercontinental Cup)

  Inside every group except Europe, the existing order stays.
  **Not by date:** sorting by Maccabi's last game in each competition would move a cup to a
  different place each season, depending on the round Maccabi went out in. The game tables
  hold only Maccabi's games, so the date of a competition's real final isn't available for any
  competition Maccabi was knocked out of.
- **The tables on a season page follow the same order**: `.claude/season_page_tables.md`.
- **A competition that starts later goes in at its rank, not at the end.** That's how pages
  fall out of order: the cups played early in the season are entered first, and the league is
  then appended after them.
- **Football 1966/68 has no `|הישגים=`.** `{{עונת כדורגל}}` checks the season name and renders
  that season's titles from its own template, `עונת כדורגל/הצגת הישגים עונת 1966/68`.
- **The competition is shown as written, but linked through its main name.** The display
  template looks the name up in `מפעל <sport>/קבל שם מרכז` and links to that page. If the
  lookup doesn't know a variant, it links to the name as written, and shows plain text when
  no such page exists. For example, `CEV CUP` on 4 volleyball seasons links to
  `כדורעף:CEV Cup`, but the page shows the variant text.

## 9. Football Player Events (`|אירועי שחקנים=`)

Each event is one pipe-separated entry in the `|אירועי שחקנים=` parameter of `קטלוג משחקים`.

**Format:** `name::jersey::event_type::time::team`  (5 fields, separator is `::` — double colon)

**Fields:**
- `name` — player name as it appears on the wiki
- `jersey` — jersey number, or `אין-מספר` for historical games without jersey numbers
- `event_type` — see valid types below
- `time` — minute (integer), or empty for lineup events
- `team` — `מכבי` or `יריבה`

**Valid event types:** exported from the wiki's `#בחר` switch that turns each string into Cargo
`Games_Events` numbers. `<other>` is any subtype not listed; where
its row is not marked invalid, a typo there is stored with no tracking category. After a change to
that template, re-run the command in the comment (without `--write` it only checks, and exits 1 when
this table is stale).

<!-- event-types:start -->
<!-- Generated from [[תבנית:קטלוג משחקים/הזנת אירועי משחק לטבלת אירועי משחק]]. Do not edit by hand, run: uv run python -m maccabipediabot.maintenance.events.export_event_types --write -->

| Typed event | EventType | SubType | Note |
|---|---|---|---|
| `הרכב` / `הרכב-<other>` | 1 | – |  |
| `הרכב-שוער` | 1 | 111 |  |
| `ספסל` / `ספסל-<other>` | 2 | – |  |
| `ספסל-שוער` | 2 | 211 |  |
| `גול` | 3 | 30 |  |
| `גול-רגל` | 3 | 31 |  |
| `גול-נגיחה` | 3 | 32 |  |
| `גול-עצמי` | 3 | 33 |  |
| `גול-חופשית` | 3 | 34 |  |
| `גול-בעיטה חופשית` | 3 | 34 |  |
| `גול-פנדל` | 3 | 35 | also stores a second event, 8 / 81 |
| `גול-מספרת` | 3 | 36 |  |
| `גול-קרן` | 3 | 38 |  |
| `גול-חזה` | 3 | 39 |  |
| `גול-לא ידוע` | 3 | 37 |  |
| `גול-<other>` | 3 | 30 | **invalid**, page lands in `קטגוריה:שחקנים עם תיוג שער לא חוקי` |
| `בישול` | 4 | 40 |  |
| `בישול-קלאסי` | 4 | 41 |  |
| `בישול-חופשית` | 4 | 42 |  |
| `בישול-בעיטה חופשית` | 4 | 42 |  |
| `בישול-קרן` | 4 | 43 |  |
| `בישול-סחיטת פנדל` | 4 | 44 | also stores a second event, 8 / 84 |
| `בישול-חוץ` | 4 | 45 |  |
| `בישול-לא ידוע` | 4 | 46 |  |
| `בישול-נגיחה` | 4 | 47 |  |
| `בישול-<other>` | 4 | 40 | **invalid**, page lands in `קטגוריה:שחקנים עם תיוג בישול לא חוקי` |
| `מחליף` / `מחליף-<other>` | 5 | – |  |
| `מוחלף` / `מוחלף-<other>` | 6 | – |  |
| `כרטיס צהוב` / `כרטיס צהוב-<other>` | 7 | 71 |  |
| `כרטיס צהוב-שני` | 7 | 72 |  |
| `כרטיס צהוב-ראשון` | 7 | 74 |  |
| `כרטיס אדום` / `כרטיס אדום-<other>` | 7 | 73 |  |
| `פנדל` / `פנדל-<other>` | 8 | – |  |
| `פנדל-החמצה` | 8 | 82 |  |
| `פנדל-עצירה` | 8 | 83 |  |
| `קפטן` / `קפטן-<other>` | 9 | – |  |
| `נבדל` / `נבדל-<other>` | 20 | – |  |
| `הכרעה` / `הכרעה-<other>` | 12 | – |  |
| `הכרעה-גול` | 12 | 121 |  |
| `הכרעה-החטאה` | 12 | 122 |  |
| `מבוטל` / `מבוטל-<other>` | 13 | – |  |
| `מבוטל-גול` | 13 | 131 |  |
| `מבוטל-גול_בפנדל` | 13 | 132 |  |
| `מבוטל-גול_עצמי` | 13 | 133 |  |
| any other main type | – | – | **invalid**, page lands in `קטגוריה:משחקים המכילים אירוע לא תקין` |
<!-- event-types:end -->

- `גול-עצמי`: the name is the player who scored into their own net, and the team field is that player's own team.
- **Yellow cards:** 71 is the plain `כרטיס צהוב`, and `כרטיס צהוב-ראשון` is 74, although the wiki's `Games_Sub_Events_Mapping` names 71 "כרטיס צהוב ראשון". maccabistats' `parse/maccabipedia/maccabipedia_parser.py` maps 71 / 74 / 72 / 73 to `YELLOW_CARD` / `FIRST_YELLOW_CARD` / `SECOND_YELLOW_CARD` / `RED_CARD`.
- `Games_Events_Mapping` / `Games_Sub_Events_Mapping` hold only descriptions of the numbers, and not for all of them. Trust this table.

**Two-yellows sending-off:** written as `כרטיס צהוב-ראשון` + `כרטיס צהוב-שני`, with **no** separate `כרטיס אדום`. The club site shows it as one `yellow-red.png` icon on the squad page plus a `secondyellow` event on the events page (which lists events **newest first**); its parser maps both to `FIRST/SECOND_YELLOW_CARD`.

**Common invalid/legacy types and their correct replacements:**

(Hand-written. `גול`, `בישול` and `גול-חופשית` are accepted, see the table above: `גול` and `בישול` mean the kind is not known, so replace them only when a source shows it, and `גול-חופשית` is a free-kick goal: leave it.)

| Invalid (found in old pages) | Replace with |
|-----------------------------|-------------|
| `גול` | `גול-רגל` |
| `גול-קלאסי` | `גול-רגל` |
| `גול-ידוע` | `גול-רגל` |
| `גול-ישראל` | `גול-רגל` |
| `גול-פרץ` | `גול-רגל` |
| `גול-רגך` | `גול-רגל` (typo: ך instead of ל) |
| `גול-לא רגל` | `גול-נגיחה` |
| `גול-חופשית` | verify context; likely `גול-רגל` |
| `בישול` | `בישול-קלאסי` |
| `בישול-רגל` | `בישול-קלאסי` |
| `בישול-קלאיסי` | `בישול-קלאסי` (typo) |
| `בישול-סחיטת פנדל מוצלח` | `בישול-סחיטת פנדל` |

**Example:**
```
אבי נמני::10::הרכב::0::מכבי
אבי נמני::10::קפטן::0::מכבי
אלי דריקס::7::הרכב::0::מכבי
ערן זהבי::14::ספסל::0::מכבי
אבי נמני::10::בישול-קלאסי::34::מכבי
אלי דריקס::7::גול-רגל::34::מכבי
אלי דריקס::7::מוחלף::72::מכבי
ערן זהבי::14::מחליף::72::מכבי
```

**The single-colon trap:**  
A single `:` before the minute (e.g. `גול-נגיחה:67`) instead of `::` (e.g. `גול-נגיחה::67`) causes the template to tag the page as having illegal events, even though the type name is valid. Always use `::` between every field.

**Tracking category:** Pages with bad events are added to the `משחקים המכילים אירוע לא תקין` tracking category (populated by the `הזנת אירועי משחק` template's `#ברירת מחדל` branch for unknown main event types).

## 9b. Awarded (technical) games, per sport

The score fields always hold the **official** awarded score (e.g. 2:0 in the 1950s–60s, 20:0 today in
basketball, 3:0 in football and volleyball); the flag decides win/loss. The score on the court of a
game that was played and then awarded goes in `|סיכום משחק=`.

| Sport | Flag | Values | What it does |
|---|---|---|---|
| Basketball | `\|תוצאה בטכני=` | `ניצחון` / `נצחון` / `הפסד` | Sets Technical 1/2; the flag alone decides the result. A score that contradicts the flag goes to hidden `קטגוריה:משחקי כדורסל טכניים עם תוצאה סותרת`. |
| Volleyball | `\|תוצאה בטכני=` | `ניצחון` / `נצחון` / `הפסד` | Sets Technical 1/2 and forces the score to 3:0 / 0:3 (header and Cargo). |
| Football | `\|טכני=` | `ניצחון` / `נצחון` / `הפסד` | Sets Technical 1/2; the result comes from the score, and the flag only decides a draw. |

## 10. Basketball Player Stats (`|שחקנים מכבי=` / `|שחקנים יריבה=`)

Basketball game pages use template `משחק כדורסל`. Player data is **not** a `::` delimited row — each player is a named-parameter sub-template:

```
{{אירועי שחקן סל |שם=טל ברודי |מספר=7 |דקות=38 |חמישייה=כן |נק=22 |זריקות עונשין=6 |קליעות עונשין=5 |זריקות שתי נק=8 |קליעות שתי נק=4 |זריקות שלוש נק=5 |קליעות שלוש נק=3 |ריבאונד הגנה=3 |ריבאונד התקפה=1 |פאולים=2 |חטיפות=3 |איבודים=2 |אסיסטים=7 |בלוקים=0}},
{{אירועי שחקן סל |שם=אולסי פרי |מספר=12 |דקות=35 |חמישייה=כן |נק=18 |זריקות עונשין=8 |קליעות עונשין=6 |זריקות שתי נק=7 |קליעות שתי נק=6 |זריקות שלוש נק=0 |קליעות שלוש נק=0 |ריבאונד הגנה=9 |ריבאונד התקפה=3 |פאולים=3 |חטיפות=1 |איבודים=2 |אסיסטים=2 |בלוקים=2}},
{{אירועי שחקן סל |שם=מיקי ברקוביץ' |מספר=5 |דקות=12 |חמישייה= |נק= |זריקות עונשין=0 |קליעות עונשין=0 |זריקות שתי נק=2 |קליעות שתי נק=0 |זריקות שלוש נק=1 |קליעות שלוש נק=0 |ריבאונד הגנה=1 |ריבאונד התקפה=0 |פאולים=2 |חטיפות=0 |איבודים=1 |אסיסטים=1 |בלוקים=0}}
```

Multiple players are joined with `,\n` (comma + newline). Both `|שחקנים מכבי=` and `|שחקנים יריבה=` use the same format.

**Key fields:**
- `מספר` — jersey number (integer or empty)
- `חמישייה` — `כן` if starting five, empty if bench (real pages use empty string, not `לא`)
- `נק` — total points scored, or empty if the player scored 0 / data unavailable
- `זריקות/קליעות שתי נק` — free throw attempts/made (confusingly named "two-point throws")
- `פאולים טכני` — optional, omit entirely if zero

## 10b. Basketball Competition Codes & Playoff Naming (basket.co.il)

The `games_all.json` feed tags each game with a numeric `game_type`. Only **stable, single-meaning** codes are mapped in `translations._BASKET_GAME_TYPE`:

| `game_type` | Competition (`מפעל`) |
|---|---|
| `5` | `ליגת העל` (regular season) |
| `34` | `הסופרקאפ הישראלי` |

**Playoffs are NOT keyed off the code.** Each playoff round gets its own `game_type` (observed: `16`=רבע גמר, `26`=חצי גמר, the final is yet another), so enumerating them is whack-a-mole. Instead, when a code isn't in the map, `discover_games_latest_season` recovers the competition from the **game page header** via `crawl_basket_co_il._competition_from_game_page`: the top-league h4 reads `ליגת <sponsor logo> סל …`, so once the logo `<img>` is dropped the tokens `ליגת סל` sit adjacent → `ליגת העל`. This positively identifies the top division across every round while excluding cups (`גביע … סל`) and the second tier (`ליגת לאומית בכדורסל`), and handles all current and future ליגת העל playoff rounds with no code maintenance. Only if both the code is unmapped **and** the header is unrecognised (e.g. a brand-new cup) does discovery raise — preserving the fail-loud-don't-silently-lose-a-competition guarantee at the competition level. To support a genuinely new competition (a cup), extend `_competition_from_game_page` (or add a stable code to `_BASKET_GAME_TYPE`).

**Playoff games:** `מפעל=ליגת העל` with the round in `שלב במפעל`, e.g. `רבע גמר - משחק 1`, `חצי גמר - משחק 2`, `גמר - משחק 3`. The page title uses only the competition: `כדורסל:DD-MM-YYYY מכבי תל אביב נגד <יריבה> - ליגת העל`. basket.co.il's raw header label (`- רבע הגמר משחק מספר N`) is normalized to this convention by `crawl_basket_co_il._normalize_fixture`.

## 11. Volleyball Player Stats (`|שחקנים מכבי=` / `|שחקנים יריבה=`)

Volleyball game pages use template `משחק כדורעף`. Player data is a `::` delimited row per player:

**Format:** `name::shirt_number::score[::לא-שיחק]`

- `shirt_number` — jersey number (integer)
- `score` — points scored, or `ללא-נקודות` if the player played but scored 0
- `לא-שיחק` — optional 4th field; present when the player was listed in the squad but **did not play**
- Players are joined with `,\n` where the comma starts each new line (the first player has no leading comma)

**Example (from real game):**
```
סאם בורגי::3::19
,גיא כהן::4::2
,ניקולס גונזלס::5::ללא-נקודות::לא-שיחק
,וסילי דניסוב::10::12
,אומרי רויטמן::13::ללא-נקודות
```

Both `|שחקנים מכבי=` and `|שחקנים יריבה=` use the same format. The IVA uploader
(`upload_volleyball_games_from_iva_site.py`) fills them, with sets, coaches, referees and crowd,
from the IVA DataProject box score; names go through `volleyball/iva_names.json` and a name
missing there is written in English (given name first) and reported, never guessed in Hebrew.

## 12. External Research Sources

See `.claude/maccabipedia_research_sources.md` for the full reference of where to search for data by sport and type (stats, rosters, video, etc.).

## 13. Navigation Categories

Pill-style navigation strips on player/staff achievement category pages, rendered by two DPL-based templates:

- `תבנית:ניווט קטגוריות זכיה בתארים` — params: `ענף`, `תואר`, `האם אנשי צוות` (optional `כן`).
- `תבנית:ניווט קטגוריות עונות במכבי` — params: `ענף`, `האם אנשי צוות` (optional `כן`).

### Category title patterns

| Pattern | Kind | Role |
|---|---|---|
| `שחקני {sport} שזכו ב-{N} {trophy_type}` | trophy | players |
| `אנשי צוות {sport} שזכו ב-{N} {trophy_type}` | trophy | staff |
| `שחקני {sport} ששיחקו {N} עונות במכבי` | seasons | players |
| `אנשי צוות {sport} שהיו {N} עונות במכבי` | seasons | staff |

### How the nav renders

Each template uses DPL with a regex on category titles (`[1-9]` or `[1-9][0-9]` for the count) plus a `PAGESINCATEGORY > 0` filter, so only categories with at least one member appear in the strip. New milestone categories materialize automatically when a player gets categorized — no need to pre-create them.

### Why milestone counts go stale (and the refresh job)

The "won N titles" / "played N seasons" count is computed **live** inside `תבנית:פרופיל כדורגל/הצגת פרטי שחקן` from Cargo data (`סך הכל תארים` = the player's Maccabi seasons ∩ Maccabi's title-winning seasons; since 2026-11-21 the titles come from `Football_Title_Winners` instead, see below, while the seasons count is still live). MediaWiki does **not** re-parse a profile page when that underlying Cargo data changes, so after a new title is recorded the page keeps emitting its old `שזכו ב-N תארים` category until something forces a reparse. A new top milestone (e.g. `שזכו ב-18 תארים`) then never gains a member — it stays red-linked and absent from the nav strip.

The game-upload purge (`gamesbot.collect_related_pages_from_game`) only refreshes players who **appeared in the uploaded game**, and the trophy itself is a separate `Achievements` row written by a season-page edit that purges no profiles at all — so even a full-time starter goes stale.

The catch-all is `maintenance/football/refresh_by_category.py`, run by a daily cron (`.github/workflows/refresh_player_profiles.yaml`, 01:00) that then runs `sync_navigation_categories` so the repopulated milestone categories get their page + nav template. `sync_navigation_categories` alone can't fix this — it only touches category pages, and a zero-member milestone has none to touch.

**Scope matters for cost.** By default the job refreshes only players from the **two most recent seasons** (~42 pages, ~1.5 min), resolved via Cargo (`Games_Events` joined to `Football_Games`, `Team=1` for Maccabi). That's the exact set whose counts can change, since the template derives titles from *seasons the player played*. Two seasons rather than one because seasons roll over mid-July while a title for the season that just ended is recorded around then — refreshing only the newest season would miss winners who left over the summer. `--all` sweeps every profile (~800 pages, **~28 min**) and is only needed after historical `Achievements` rewrites; run it by hand, not on a schedule. Note `wiki_purge`'s default 50-page chunk overshoots the 45s read timeout on these Cargo-heavy pages, so the job batches in tens ([[project_profile_purge_batch_size]]).

### The football title winners table (profiles read it; nothing keeps it current)

Before 2026-11-21 the profile computed titles live: it credited a player with every title of a season in which the player appears on any Maccabi game sheet (friendlies included); staff get every title of a season in which they appear as `CoachMaccabi` on a game sheet (`סטטיסטיקה/שליפות/מתקדמות/עונות שבהן אימן מאמן`). Card #635 starts moving those credits into data: a Cargo table, `Football_Title_Winners` (`Person`, `Season`, `Competition`, `Role`: one row per credit), declared in `תבנית:טבלאות מידע/זוכי תארים בכדורגל`. Its rows are stored by **one page**, `הזנת זוכי תארים בכדורגל`: a `==` heading per season, a `===` heading per won competition, and one `{{זוכי תארים בכדורגל/הזנה לקארגו |שם= |עונה= |מפעל= |תפקיד=}}` line per credit. A line with `|הוסר=<reason>` stores no row.

- **`תפקיד` is free text**, so roles with no data elsewhere (owners, general managers) can be added by hand. The values in use are `שחקן` (today's player rule) and `מאמן` (today's staff rule); `איש צוות` is reserved for a staff title added by hand on a profile. Spelling variants split a role, so reuse an existing value.
- **Filled on 2026-11-21** from the old rules, plus the two Super Cup 2026/27 removals that profiles carry by hand as `|הוסר=` lines.
- **The profiles read it** (since 2026-11-21). Only the two list builders changed: `פרופיל כדורגל/הרכבת רשימת זכיות/שחקן` takes the person's rows with `Role="שחקן"`, `.../איש צוות` the rows with any other role. Each still applies the profile's add/remove fields and the same competition-kind filters. Each still defines the array `עונות` (seasons played / coached) although its query no longer uses it, because the page reads that leftover array later (the seasons count in `הצגת פרטי שחקן` and `הצגת פרטים מקצועיים/איש צוות` and its category, defined there only when their own `עונות` argument is set). Before the switch, every profile's 12 lists, 80 whole pages and every profile's categories were identical old vs new.
- **Nothing keeps it up to date.** A title won later, a game sheet added or a lineup corrected later does not change any credit until the page changes: a refill from the old rule (once, the same evening, after a lineup fix moved a 1939 credit to another player) or a line added by hand. Who does that is not decided. A new 2026/27 debutant does not get that season's Super Cup.
- **Editing the page does not re-render the profiles.** Purge the person's profile (`forcelinkupdate`, so the categories follow); the nightly two-season refresh above does not cover it.
- **Checked against the live profiles on that day**, person by person and kind by kind, against the per-count categories (`שחקני כדורגל שזכו ב-N ...` for playing, `אנשי צוות כדורגל שזכו ב-N ...` for staff). Staff matched for everyone. Playing matched for everyone except one person whose profile has type `איש צוות`: that type shows only the staff section (`פרופיל כדורגל/הצגת פרטים מקצועיים/איש צוות`), which sets only the staff categories, so that person's playing titles have no category. Type `משולב` shows both sections.
- The staff section's State Cup category is misspelled on the wiki: `אנשי צוות צוות כדורגל שזכו ב-N גביעי מדינה`.
- A first version, `Football_Player_Titles` (players only), was deleted the same day. The upload code was not merged; the player part is in closed PR #312 (rebuild from the rule, verify table == page, re-store without a new revision, compare with every profile).
- Saving the page empties and refills the table (see the edge-cases file, "When Cargo stores a page's rows"), so never save or purge on top of a revision that is minutes old. Now that profiles read it, a profile rendered during that window caches too few titles until it is purged again: check the row count before purging profiles.

### Maintenance script

`packages/maccabipediabot/src/maccabipediabot/maintenance/sync_navigation_categories.py` enumerates every category found by `site.allcategories(...)` matching the four patterns, builds the canonical template invocation, and overwrites any page whose wikitext doesn't already match. Then purges all matched pages with `forcelinkupdate=true` so DPL caches refresh. Daily cron (`.github/workflows/sync_navigation_categories.yaml`).

Two side effects worth knowing:

- **Backfills missing pages.** `allcategories` returns categories that have ≥1 member even when no wiki page physically exists for them (redlink categories left over from before `AutoCreateCategoryPages` was installed, or from category-add paths the extension didn't hook). The script's save step creates the page from scratch, in addition to installing the template.
- **One-time spacing normalization.** Equality is exact (no whitespace tolerance). On first run, any page whose wikitext only differs by spacing gets re-saved to match the canonical exactly. From the second run onward, all matching pages skip cleanly.

### Sports and trophy types today

- `כדורגל` — אליפויות, גביעי מדינה, גביעי הטוטו, etc.
- `כדורסל` — אליפויות, גביעי מדינה, גביעי אירופה, הגביע הבין יבשתי, etc.
- `כדורעף` — אליפויות, גביעי מדינה, etc.


## 14. Game Category Sort Keys

Every category a game page lands in is sorted by a **year-month-day** key, so category
listings read chronologically.

### The key

Each sport's main template defines it once, next to its other `#vardefine` calls:

```
{{#vardefine: מפתח מיון |{{#תנאי: {{{תאריך המשחק|}}} |{{#time:Y-m-d|{{{תאריך המשחק}}} }} }} }}
```

Every category assignment then ends `|{{#var: מפתח מיון}}]]`. Sub-templates render on the
same page after the main template runs, so they read the same variable — no parameter
plumbing. The `#תנאי` guard matters: `{{#time:Y-m-d|}}` on an empty date returns *today*,
which would stamp dateless games with the day they were last rendered.

### Why a key is needed at all

`תאריך המשחק` is `DD-MM-YYYY`, and so is the page title (`כדורסל:16-02-2017 ...`). Both the
default title sort and a raw `|{{{תאריך המשחק|}}}` key therefore sort by **day of month**
first. Before this was fixed (2026-09-11) every game category in all three sports was
mis-ordered, e.g. 01-05-2003 → 03-05-1982 → 04-04-1994.

### Where it is applied

| Template | assignments keyed |
|---|---|
| `תבנית:משחק כדורסל` | 55 of 56 |
| `תבנית:קטלוג משחקים` (football) | 40 of 40 |
| `תבנית:משחק כדורעף` | 53 of 54 |
| 15 sub-templates of the three | 31 |

Two deliberate exclusions: `משחקי כדורסל ללא תאריך המשחק` and its volleyball twin, whose
members have no date by definition. `תבניות עזר לקטלוג משחקים` is also skipped — it tags
template pages, not games.

The six `משחקי זכייה בתואר` assignments previously keyed by `{{{עונה|}}}` now use the date
key too: identical order across seasons, and it fixes the within-season tie-break that
used to fall back to day-of-month.

### TRAP: a category name can contain a pipe

`[[קטגוריה: משחקי זכייה ב{{{מפעל|}}} (כדורסל)|...]]` — the name itself holds
`{{{param|default}}}`. Splitting a category body on its *first* `|` truncates the name to
`משחקי זכייה ב{{{מפעל` and silently points the page at a different (or no) category. Any
script that rewrites sort keys must split only on a pipe at **brace depth zero**. Three
lines in `משחק כדורסל` were broken this way and repaired the same day; the tell is
unbalanced braces inside the category body, so assert `body.count("{") == body.count("}")`
after every rewrite.

### Applying a change

Editing these templates re-categorizes every game page. **The job queue on this host does
not drain on its own** — measured 2026-09-11, a category sat at 10 of 47 re-rendered
fifteen minutes after the edit and did not move. Plan on purging the pages yourself with
`action=purge` + `forcelinkupdate`, in batches of 10 (50 blows the 45s API timeout). The
full sweep was 10,122 pages and took about 40 minutes.

Enumerate by title prefix and namespace, not by category — no single category holds every
football game, and in the custom namespaces the prefix must **exclude** the namespace name
or `allpages` silently returns nothing:

| sport | namespace | prefix |
|---|---|---|
| football | 0 | `משחק:` |
| basketball | 3003 | *(empty)* |
| volleyball | 3001 | *(empty)* |

Until a sweep finishes, a category legitimately shows a mix of date-keyed and title-keyed
entries. That half-migrated state looks worse to a reader than the original bug, so finish
the sweep in the same sitting as the template edit.

## 14b. Sort Keys In General

The rule the game templates are one instance of.

### Set a sort key deliberately, everywhere

MediaWiki's default sort key is the page title. On MaccabiPedia that is almost never the
order anyone wants, because game titles start with `DD-MM-YYYY` — relying on the default
is exactly how all three sports ended up ordered by day of month. Treat "no sort key" as a
decision you have to justify, not as the safe option.

### Use `yyyy-mm-dd` whenever the member has a date

Zero-padded and fixed width, so lexicographic order *is* chronological, with no locale
ambiguity and no century wraparound. Never sort on the `DD-MM-YYYY` that the page titles
and the `תאריך המשחק` parameter carry — that is the bug, not the fix.

### When the member has no date

Sort by whatever a reader scans for. People, venues and opponents read by name, and the
page title already *is* the name, so the default is acceptable there — player categories
carry no sort key today and that is fine.

One open question, not yet decided: people currently sort by **first** name, because the
title is `גיורא שפיגל`. Sorting by surname would match how a reader looks someone up, and
would need a `|שפיגל, גיורא` style key on the profile template. Separate change, separate
discussion.

### How to add one

Inline, when the date is in scope on that template:

```
[[קטגוריה: <שם הקטגוריה>|{{#time:Y-m-d|{{{תאריך המשחק}}} }}]]
```

Through a variable, when many assignments share the key or when sub-templates need it —
what the game templates do, because 11 of their 15 category-assigning sub-templates receive
no date parameter at all and plumbing one into each would be a wider change than the sort
key itself:

```
{{#vardefine: מפתח מיון |{{#תנאי: {{{תאריך המשחק|}}} |{{#time:Y-m-d|{{{תאריך המשחק}}} }} }} }}
...
[[קטגוריה: <שם הקטגוריה>|{{#var: מפתח מיון}}]]
```

Two things to know about `#time` here:

- **Always guard the empty case.** `{{#time:Y-m-d|}}` returns *today*, so an unguarded key
  stamps a dateless page with whatever day it was last rendered.
- `#time` reads `16-02-2017` as day-month-year, because PHP treats dash-separated dates as
  European. That is why the raw parameter can be fed straight in with no reformatting.

### Is a sort key on many categories expensive?

No. Measured by parsing the same 179 category assignments three ways via `action=parse`
(nothing saved), 2026-09-12:

| variant | ppvisitednodes | postexpandincludesize | cputime |
|---|---|---|---|
| no sort key | 1 | 0 | 0.012 |
| inlined `#time` per category | 359 | 1790 | 0.019 |
| one `#vardefine`, read by each | 184 | 1800 | 0.016 |

Against budgets of 1,000,000 nodes and 8,388,608 bytes that is 0.04% and 0.02%. A whole
game page renders in 16,613 nodes / 0.333s, so the keys are ~2% of its own cost either way.
`#time` is **not** an expensive parser function — `expensivefunctioncount` stays 0, so the
separate 10,000 limit is untouched.

The variable form is about half the nodes of inlining (184 vs 359), because the date is
computed once per page instead of once per category. Both are negligible; pick the form on
the plumbing argument above, not on cost.

Storage is unaffected in practice: MediaWiki stores a collation key in `categorylinks` for
every page-category pair regardless, and the prefix adds ~10 characters to each row.

The only heavy part is one-time — re-rendering the pages afterwards (10,122 pages, ~40
minutes).

### Checklist for a sort-key change

1. Split category bodies **only at brace depth zero** — a category *name* can contain a
   pipe (see the trap in §14).
2. Assert `body.count("{") == body.count("}")` on every rewritten line before saving.
3. Edit **one** template first, purge a handful of its pages, and confirm before the rest.
4. Verify against the live wiki, not the template text:
   `action=query&list=categorymembers&cmprop=sortkeyprefix&cmsort=sortkey`. Compare the
   member count to what it was before — a member that disappeared means a mangled name.
5. Purge the affected pages; see §14 on the job queue not draining by itself.

## 15. Cargo Name Columns — Raw, Grouping And Normalised

Measured on production 2026-09-13. Three different spellings of the same club
or venue exist, and **only two of them are stored as columns**. Mixing them up
returns zero rows with no error, which is how one club has been reading 0 for
every statistic.

### The three spellings

| spelling | where it lives | example |
|---|---|---|
| **raw** — as displayed, quotes intact | `Opponents.OriginalName`, `Stadiums.OriginalName`, wiki page titles | `בית"ר ירושלים` |
| **identity** — one id per club across renames and mergers | `Opponents.CanonicalName` | `בית"ר תל אביב רמלה (מרכז)` |
| **normalised** — quotes and gershayim removed | **no column anywhere**; produced at write time by `תבנית:המרות/שם ללא גרש וגרשיים` and stored in `Football_Games.Opponent` / `.Stadium` | `ביתר ירושלים` |

**The normalised spelling is a transform, not a column.** It is applied when a
game page is written, so the games table holds it, and no lookup table does.

### CanonicalName is a club identity, not an escaping aid

It is the club's **id across renames and mergers** — the thing that stays put
while the name changes. It is emphatically **not** the escape-safe or
normalised form: of the 37 `Opponents` rows whose `OriginalName` carries a
quote, **0** have a quote-free `CanonicalName`. Both columns keep the quote.

Measured shape: 289 rows, **271 distinct ids**, of which **10 collect more than
one name** (28 rows). And the identity property holds — **0 names map to more
than one id** — so a name determines a club unambiguously and code may rely on
that.

    בית"ר רמלה   בית"ר תל אביב   בית"ר תל אביב רמלה
    הפועל בת ים  מכבי בת ים            ──→  בית"ר תל אביב רמלה (מרכז)

    הכח מכבי רמת גן  הכח עמידר רמת גן  הכח רמת גן
    הכח תל אביב      מכבי רמת עמידר    ──→  הכח רמת גן (משוכלל)

Note those groups are **mergers as well as renames** — `הפועל בת ים` and
`מכבי בת ים` are not spellings of one name.

For the 261 single-name clubs the id is simply a copy of the name. For all 10
multi-name clubs the id is a synthetic label suffixed `(מרכז)` or `(משוכלל)`
and is **deliberately not any of the real names** — which is the right design,
since picking one era's name as the id would make the other eras look like
aliases of it. The consequence for code: **group by `CanonicalName`, never
display it.**

This is also why a filter on one club name must expand to every name that club
ever carried: "games against this club" spans the renames, and that is what the
alias self-join produces.

For **`Stadiums` the pair carries no information at all**: 199 rows, and
`OriginalName <> CanonicalName` in **zero** of them. Venue variants are grouped
by `_pageID` instead — several rows on one stadium page — which is why the
two alias self-joins are not symmetrical:

    stadiums:   join s1._pageID = s2._pageID          match and return CanonicalName
    opponents:  join o1.CanonicalName = o2.CanonicalName   match and return OriginalName

### The trap this creates

`תבנית:המרות/המרות יריבה/יריבה לרשימת יריבות מקושרות` **strips the input** and
then matches it against `Opponents.OriginalName`, which is raw. For any club
whose stored name has a quote the two never meet, the template returns
`"<em>ללא תוצאות</em>"`, and the caller ends up with
`Opponent IN ("<em>ללא תוצאות</em>")` — valid SQL, zero rows, no error.

Verified live: `בית"ר ירושלים`, `בית&#34;ר ירושלים` and `ביתר ירושלים` all
return `ללא תוצאות`, while `הפועל תל אביב` returns itself.

**This is a latent trap, not a live defect — checked, not assumed.** 37 clubs
carry a quote in `Opponents.OriginalName`, but the club pages do not reach that
lookup with the raw name: `בית"ר ירושלים` renders `משחקים 173, ניצחונות 76,
תיקו 43, הפסדים 54` — the correct figures — and contains no `ללא תוצאות`
anywhere. The `יריבות` (list) parameter is safe by construction too, because it
strips each value and compares it to the already-stripped games column.

So **nothing needs fixing today.** What to avoid is *introducing* a caller that
passes the raw page name to that lookup — it will return nothing, silently.

If a caller ever needs the raw form, note that **Cargo rejects `REPLACE()` in a
`where`** (verified: MWException), so the comparison cannot be normalised in
SQL; it has to be normalised in the caller, or the club needs a second
`Opponents` row carrying the normalised spelling under the same
`CanonicalName`.

### Which columns keep quote characters

Per column, measured rather than assumed — querying a stripped column with a
raw name returns zero rows and no error:

| keeps `'` and `"` | stripped |
|---|---|
| `Football_Games.Competition` (`גביע מלצ'ט`) - `'` only: no value has `"` (`גביע אופא`) | `Football_Games.Opponent` |
| `Football_Games.CoachMaccabi` (`ג'ורדי קרויף`) | `Football_Games.Stadium` |
| `Football_Games.Refs` | `Competitions.OriginalName` / `CurrentName` |
| `Games_Events.PlayerName` (14 rows) | `Stadiums.CanonicalName` |
| `Opponents.OriginalName` (37 rows) | |

`probe_quotes_by_column.py` in `.claude/tmp/` asks each column directly.

### Two Cargo behaviours that bite when you write SQL by hand

**A literal quote queries fine. An HTML entity does not.** This is the root of
the "you get an error when you query a name with `"`" convention, and the cause
is usually misplaced: the error comes from the entity, not the quote.
`{{PAGENAME}}` hands a template `בית&#34;ר ירושלים`, and
`CargoSQLQuery::newFromValues` runs `htmlspecialchars_decode($whereStr,
ENT_QUOTES)` on the finished WHERE, turning it back into a bare `"` *inside*
the string literal. Measured, all against `בית"ר ירושלים`:

| WHERE form | result |
|---|---|
| `= "בית\"ר ירושלים"` (backslash) | returns the row |
| `= "בית""ר ירושלים"` (doubled) | returns the row |
| `= 'בית"ר ירושלים'` (single-quoted) | returns the row |
| `= "בית&quot;ר ירושלים"` (entity) | **MWException** |
| `LIKE 'בית%ר ירושלים'` | returns the row |

So stripping before querying avoids the crash — no quote, no entity — which is
why the templates do it, and the price is that a stripped value can never match
the raw `Opponents.OriginalName`. The alternative, which works: decode the
entity yourself, escape the literal, and **refuse a surviving `&`**. That last
part is not optional, because the same decode makes an unrecognised entity an
injection: `Opponents.OriginalName = "x&#x22; OR 1=1 OR ""` returned all 289
rows, identical to `where=1=1`. `CargoLuaLibrary` shares this path, so it is
not an API-only concern.

**Values come back escaped from the API and decoded in Lua.**
`CargoSQLQuery::run()` applies `htmlspecialchars()`, which is why the JSON API
shows `בית&quot;ר ירושלים` for a value the database stores with a literal `"`
(`LIKE '%quot%'` → 0 rows). `CargoLuaLibrary::cargoQuery` returns
`htmlspecialchars_decode(...)`, so Scribunto sees the literal.

### `join on` is a LEFT JOIN — and that does not mean pruning is free

Unmatched rows survive with NULL columns (82 games have no `Competitions` row:
`ידידות` 81, `גביע מלצ'ט` 1). That rules out row **loss**, not row
**multiplication**. Measured right-side cardinality:

| join | rows | distinct keys | multiplies |
|---|---|---|---|
| `Games_Referees` on `_pageID` | 1,460 | 1,460 | no |
| `Football_Games_Uniforms` on `_pageID` | 1,790 | 1,790 | no |
| `Competitions` on `Competition=OriginalName` | 23 | 23 | no |
| `Games_Events` on `_pageID` | 149,574 | 3,453 pages | **yes, up to 43×** |

So dropping an unused join changes nothing for the first three, and joining
`Games_Events` when you only wanted games multiplies every count.

See `.claude/lua_modules.md` for the Lua layer built on these facts.

## 16. What Looks Unused But Isn't (before any cleanup)

MediaWiki's `Special:UnusedTemplates` / `UnusedImages` / `UnusedCategories` and `Special:Lonelypages` only see
links and transclusions. These pages show up on those lists but are in use, or are kept on purpose. Never delete
one for being on a list.

**The rule for any cleanup.** The wiki does not tag these pages (a marker category was considered and turned down:
one more thing to keep tagged). So every cleanup must find them itself, twice: when it builds the list it
suggests, and again in the delete script right before each delete (page text and categories read live, compared
with lists taken from the last full dump). A page in one of the classes listed from here down to "What is safe to
delete" is never suggested for deletion (at most it appears at a low score, marked never-delete) and never
deleted, even if it is on a list someone approved. Approval of a list does not override this check.

A script can find most classes by itself: the tracking tree, rotation categories, built file names, live Cargo
declarations, `הזנת` and other data pages, forms, files the skin names, the keep-on-purpose list. A person must
still check the rest: names built in repo code, `#switch` icons, `[[:קובץ:]]` links, archive files, redirects
and recent work.

A name built at run time counts only while the page that builds it is in use. For example `תבנית:פרופיל` is
itself unused, so the `פרופיל/משחקים בולטים/<type>` pages it would build are dead too. In the same way, a
declaration of a Cargo table that prod never created, or a season table holding only a "no league this year"
comment that no season page asks for, is not protected.

**Picked or read at run time**
- **Main-page rotation pages** (`עמוד ראשי/ערך מומלץ/*`, `…/ציטוט מכביסטי/*`, `…/סטטיסטיקה מתחלפת/*`, rotating
  images). The main-page templates choose them at random from a category, with DPL `randomcount` seeded by the
  date, and transclude the pick with `{{:{{#arrayindex…}}}}`. Only the current pick has a link, so the rest sit
  on Lonelypages. Here the category is the mechanism: membership *is* the use.
- **Tracking pages and tracking categories**: see `.claude/tracking_categories.md`. A tracking page is read, not
  transcluded. An empty tracking category means nothing is broken today *only if a template still adds it* (see
  the rename case below).
- **Names built at run time.** Each name is used the day its page or item exists. Patterns:
  - Files: `{{דגל|country}}` flags. Profile photos `<name> - פרופיל.png`, and `<display name>-פרופיל.png` /
    `.jpg` with no spaces (the per-sport profile templates and `תבנית:פרופיל`). Portal images `<name> מפעלים.jpg`,
    `<name> מתקנים.jpg`; the portal templates strip `'` and `"` from the name first (`שם ללא גרש וגרשיים`).
  - Templates: per-season tables. A season page finds them through a category (`.claude/season_page_tables.md`),
    so no page links to a table by name; the season templates still test for `טבלת ליגת <sport> <season>` to
    fill `עונות … ללא טבלת ליגה`. Not protected: `{{פרופיל/פרטים מקצועיים/{{var:סוג פרופיל}}}}` and its
    `/סטטיסטיקות/`, `/משחקים בולטים/`, `/מספרים עונתיים/` siblings, because only `תבנית:פרופיל` builds them and
    it is itself unused.
  - Repo code: bots and Lua modules name pages in quoted strings, with `_` and f-strings (e.g. the league-table
    updaters build `תבנית:טבלת ליגת כדורסל {season}`, and may write next season's table before any page asks for
    it). A page a bot reads or writes by title is in use.
- **Icons in a `#switch` branch no page uses today**, often written lowercase (`fb-…`). The branch fires the day
  its value appears.
- **Files the skin or LocalSettings load by URL**: no wiki page links them.

**Data and forms**
- **Pages that store Cargo rows** (§5): the `הזנת …` data-entry pages (`הזנת מפעלי כדורגל/כדורסל/כדורעף`,
  `הזנת זוכי תארים בכדורגל`) are on Lonelypages. Deleting one empties a whole table, and the stats with it.
- **Cargo declaration templates** (`תבנית:טבלאות מידע/*`) are never transcluded. Some also hold mapping-table rows.
- **Page Forms**: a template named only in a `טופס:` page's `{{{for template|…}}}`, and query-form templates
  that render only in `Special:RunQuery`, never look used. `טופס:` pages themselves sit on Lonelypages.
- **Misnamed content**: a league-table template holding a real table under a name no season page asks for (a
  wrong year, a reversed `1981/80`). Rename it to the name its season page builds; don't delete it, because it
  may be the only copy.

**Kept on purpose, or fixed rather than deleted**
- **A template named in a `#cargo_query` it never runs**: a second `format=` overrides `template=`, e.g.
  `תבנית:הפרדת שליפת קארגו` in `שופטי כדורעף ללא עמוד`. It really is unused, but keep it: fixing that query needs
  it. Decide together with the query.
- **Categories checked by `#קיים`/`#ifexist`**: the check shows on `linkshere`. Deleting the category page
  changes what the checking page renders.
- **Pages filed in a category by a person**: decide together with that category, not alone (but see the
  rotation pages above, where the category is the use).
- **Files linked as `[[:קובץ:X]]`** (a link, not a display) still show on UnusedImages.
- **Unused archive files** (press scans, league-table clippings, programs, game videos): attach them to their
  game or season page. Not a press file tagged `ללא משחק=כן` with a `נושא:` line: it belongs to no game
  (a youth or children's team, a club piece) on purpose; never tie it to a game. A ticket, poster, scarf or uniform file that looks unused usually has a bad or missing
  tag (its tracking category says so): fix the tag.
- **Redirects nobody links to inside the wiki** are still entry points from the search box, Google and old
  outside links. Delete only those left by renames in the file, template and category namespaces.
- **Recent work**: a page created or edited in the last weeks may be work in progress. Ask its author.

**What is safe to delete.** Each needs a live check per page first: no members, no links, no redirects to it,
and text that is the stub (or nothing):

- **Empty categories holding only the AutoCreateCategoryPages stub.** When a page joins again, the extension
  usually recreates the same stub. Some ways of adding a category bypass it (§13, maintenance script), but the
  category still works without a page: its members list shows on a red link. The extension does *not* restore
  `__HIDDENCAT__` or a parent link, so a hidden or tracking category is not in this group.
- **Empty categories in an old naming format**: every category of that format is empty (3 or more), e.g.
  `כדורסל/שחקנים שלבשו מספר N`, now `שחקני כדורסל שלבשו מספר N`. Treat months as a variable too, word-bounded
  (`יוני` sits inside `אצטדיונים`).
- **Tracking categories a template renamed**: the old name is empty and no template adds it. Retarget the pages
  that name it (e.g. project pages) first. While its page still carries a parent link into the tracking tree,
  the delete check refuses it. Once you have shown that no template adds the name, take that link off in a
  separate edit, and only then delete.

**Checking that nothing names a page.** Search the raw text of every page (what `Special:ReplaceText` finds) *and*
the repo (`packages/`, `infra/lua_modules/`, `skins/`, LocalSettings). On both sides, normalise `_` to a space,
drop invisible direction marks (U+200E/U+200F), and decode `%D7…` URL-encoded titles. Then match a *reference*,
not a substring. A substring search hits longer names that start with this one (`מספר 1` inside `מספר 14`) and
prose. For a title with a namespace prefix, match the name after its prefix with
`[:=|"']\s*NAME\s*(?=[\]|}\n"']|$)`. For a main-namespace page or a template, also match `[[NAME`, `[[NAME#` and
`{{NAME`, because a template is called without its `תבנית:` prefix. Finally, check the name patterns above that
are built at run time.

**Old category names that still hold pages: check for stuck memberships first.** When a template changes the
category name it writes, MediaWiki should re-save the categories of every page using it (a background
refreshLinks job). On this host the job queue does not drain on its own (§14, "Applying a change"), so pages
can stay in the old name for months. For example,
`תבנית:תיוג מדבקות וקלפים` switched from `מדבקות מעונת …` to `מדבקות וקלפים מעונת …`, but sticker files edited
minutes before the switch stayed in the old categories until they were purged. The page text was right, only the stored categories were
stale. So "an old-format category that still has members" may need no edit at all.

- **Find them:** render each member fresh with `action=parse&page=<title>&prop=categories` (it saves nothing).
  The membership is stuck only if the parse returns no error *and* puts the member in the new category instead
  of the old one. A failed parse (Lua or Cargo error, timeout, 508) proves nothing, and purging it would save
  the broken list. A member that still renders into its category is not stuck, but it may still carry a bad
  template argument (see the game photos below).
- **Fix them:** `action=purge&forcelinkupdate=1` on the stuck pages (batches of 5–10). It changes no text.
  Check one page first (`action=query&prop=categories&titles=<title>&cllimit=max` shows the stored list), then
  do the rest.
- **Then:** the old categories are empty and can be deleted like any old format, after a live check that no
  members are left. A category with no page simply disappears once it is empty.
- **Do it every time a template renames a category:** after the rename, run the check on the old name.

**Not stuck: game photos tagged with a space.** `{{תיוג מדיה ממשחק|משחק=משחק: …}}` with a space after the
colon writes `קטגוריה:משחק: …/תמונות`, a different category from the game's `משחק:…/תמונות`. `משחק:` is a
title prefix in the main namespace, not a namespace (see "Football `משחק:` is a title prefix" above), so the
space is part of the title: `משחק: X` is another page, often a leftover redirect. The template's lookups
(`Football_Games._pageTitle=` for football, `_pageName=` for basketball and volleyball) then find nothing: the
file's box says "ללא תוצאות", the game page does not show the photo, and the season and opponent categories
that `…/הוספה לקטגוריות` adds are missing too. Basketball and volleyball break the same way: `כדורסל:` and
`כדורעף:` are real namespaces, so a link or `{{#קיים}}` to `כדורסל: X` still resolves, but the category name
and the Cargo `_pageName=` compare are plain strings and keep the space. Basketball press
(`{{תיוג עיתוני כדורסל}}`) is the exception: files tagged `כדורסל: X` with the space still get every derived
category, so they need no fix. Purging the file or the game page does
not help while the space is there. The fix is the game value itself (remove the space), or a template that
normalises it.

Every football media template breaks on the space, not only photos: press (`{{תיוג עיתונים|שיוך משחק=}}`),
programmes (`{{תיוג תוכניית משחק|משחק=}}`), scarves (`{{צעיפים/תיוג|משחק=}}`) and tifo
(`{{תפאורה/שיוך למשחק|שם עמוד המשחק=}}`). Photos, press and tifo fail the Cargo `_pageTitle` lookup; programmes
and scarves have no lookup, but write their category under the spaced name. Only photos, programmes and
scarves make a category named after the game, so a search by `משחק: ` category prefix misses press and tifo.
Press is the only one with a tracking category: spaced press lands in
`קטגוריה:קטעי עיתונות עם שיוך לא תקין למשחק`. Photos (`|default=` left empty), programmes, scarves and tifo
write nothing when the game is not found, so no tracking category catches them. Before a cleanup like this, look
through the whole tracking tree under `קטגוריה:קטגוריות תפעוליות` for others that may hold the broken files
(`.claude/tracking_categories.md` says how to list it). To find them all, scan the file text for
`=\s*(משחק|כדורסל|כדורעף):[ \t]+\d`. Once the space is removed, purge the game page too: its media gallery is
cached and an edit to the file does not refresh it.
