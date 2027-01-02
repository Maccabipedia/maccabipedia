# MaccabiPedia Research Sources

**This list and the live wiki page [`מקורות שימושיים`](https://www.maccabipedia.co.il/מקורות_שימושיים) are one list in two places.**
Every source sits in both. Add or remove a source in one, and do the same in the other in the same change.
- **Wiki side:** a terse Hebrew line in the right `{{קופסת עיצוב}}` box (כללי / כדורגל / כדורסל / כדורעף / כדוריד) and sub-group. The page is an outward-facing edit, so reproduce the rest of it unchanged.
- **Repo side:** the matching section below.
- **What only the doc carries:** how-to detail (APIs, query tricks, traps). It does not carry sources the wiki lacks.
- **Check they still match** before the PR:
  `uv run python .claude/scripts/research_sources_sync.py`
  It compares the two lists by source and prints whatever is on one side only.

**Crawling a whole site?** Use the `add-source` skill: the shared scripts do everything after the parsing.

## Tips for searching a source for MaccabiPedia

Prefer slow and complete over fast. A search that finds everything beats a quick one
that misses items.

- **Search broad, then filter by eye.** Search inside the source's own collection or
  category with broad terms: `maccabi`, `makkabi`, `makabi`, `tel aviv`, `מכבי`, and
  the club's historical names such as "Maccabi Israel" and "Maccabi Elite". List every
  hit and decide relevance by looking, not with a title pattern or regex. If a script
  has to filter, have it print what it dropped too.
- **Iterate on leads.** Each page or item you find points to more: the collection it
  belongs to, the seller's other items, related items, names and dates it mentions.
  Follow them and search again until no new leads turn up. `CLAUDE.md` section 0.2 point 5
  makes this a must for anything read outside the wiki, and `findings.Crawl` keeps the account.
- **No paid sources.** MaccabiPedia is an unfunded volunteer project (owner, 2026-12-25: "no
  money for now, we are volunteering project, we have no funding"). Never ask for a
  subscription. A paywalled archive is still useful: its free search snippets prove an article
  exists and say what it reports, and the same day is often in a free paper (the Glasgow
  Herald on Google News for a Scottish game the British Newspaper Archive holds behind a
  paywall).
- **Open every item.** Titles and descriptions are often wrong or incomplete. Look at
  every image and every file in the item, and read the date, teams and venue from the
  object itself.
- **Check the wiki before calling something new.** Query the Cargo table where there is
  one. Where there isn't, search File pages by the match date. A game with no page at
  all is a finding in itself.
- **A data fix needs a primary source** unless the error is nonsense: a newspaper of
  the time (`.claude/newspaper_archives.md`), with the quote and the PDF path. Anything
  else is a lead, not proof. A search miss does not prove absence.
- **When a site blocks bots, ask the user to save the page.** Don't retry in a loop.
- **When a site is a JavaScript app,** record its network calls and query the JSON API
  directly.
- **Save finds somewhere durable right away:** a Drive folder per source, with a file
  listing each item's link. Track anything not yet on the wiki in a Trello card.

### Facebook groups of collectors

What a crawl of ticket, programme and memorabilia groups (Israel, Italy, the Balkans, Romania,
Ukraine and more) taught. The owner closed it on 2026-12-28 with part of it unread, so it does not
show that a group is empty. Links to private people's posts: the `add-source` skill says where they go.

- **Search inside Facebook, then read the feed.** A search inside a group finds posts whose text
  names Maccabi; a ticket that shows only in the photo is not found. "Searched" is not "read".
- **Basketball and ex-Yugoslav ticket groups gave the most new tickets**, mainly European away games.
  The general football groups read after them mostly repeated tickets we had, with a few new
  programmes. Check the game's page, the Drive, and any session that owns tickets before
  calling one new.
- **"+N" on the last picture hides photos**, also in posts that have comments under them. Opening
  every such post is the rule ("Open every item" above). Sorting them first by text and visible
  pictures saves days but can lose a ticket, so it needs the owner's yes, and what was left out is
  listed as NOT CHECKED.
- **Save the photos soon after the walk.** Their links expire.
- **Read by eye and by OCR.** Each caught tickets the other missed. Plant known tickets in every
  batch of contact sheets, small, tilted and blurred ones too, and report which were missed. Small
  tickets inside a pile were missed again and again: read crowded photos a second time, enlarged,
  and do not take "nothing found" as proof.
- **A badge or shirt with no year is dated by its crest and sponsor** against the kit pictures on the
  wiki. Open the pictures: the file names give the sponsor, not the crest.

## Cross-sport sources

**Old Maccabi websites (Wayback Machine):**

Pace for every Wayback source in this file, whatever its section: all sessions on one machine share one IP and Wayback refuses connections when they go too fast together, so send every request through the shared gate (`maccabipediabot.maintenance.sources.wayback_gate`), which slows down after a refusal, and never crawl beside another session without it. A 503 is usually a broken capture, not a refusal: retry it once later.

- maccabita.co.il, "תחיית המתים" (later "השחקן ה-13"), 2001–2004: https://web.archive.org/web/20021201114805/http://www.maccabita.co.il/default.asp — a football fan site, not the club's. Holds news and game reports (`news-open.asp?IDNews=`, or `print.asp`/`print_n.asp` for the same id), columns (`read_tur.asp?IDNews=`), fan-culture pages (`sitectr.asp?category=`: `listogames2000_2001`/`2001_2002` game lists, `sikom_*` season summaries, `history/*`, `songs`, `protokol/*` chat transcripts with players, `players/*`), player galleries (`gallery2/`, `gallery3/`) and one photo gallery per 2003/04 round (`gallery4/mahzorN.asp`, with score, round and photographers; round 13's header has a wrong score). Archived article ids run 170–2118, covering March 2002 to June 2004 with holes (ids 834–1045, summer 2002; most of 1259–1538, Dec 2002–Apr 2003); some ids survive only as an empty print page. Print pages date as M/D/YYYY or D/M/YYYY; ids grow with time, so neighbours settle it. Many game reports are reprints credited to Sportline or Maariv in a `[...]` line at the end. Forums (`forum/`, `mforum/`) are mostly noise. All rights reserved: link to it, never copy its photos without the owner's OK. A fan site is a lead below the press. The domain was reused by unrelated sites from 2007, so ignore captures from 2007 on. List captures with the CDX API (`url=maccabita.co.il/*`) and fetch raw pages as `web.archive.org/web/<ts>id_/<url>`; pages are UTF-8 or windows-1255. Wayback counts every crawl from one machine together: keep their combined rate under one request every 8 s, or it refuses connections
- maccabifans.co.il — **הלב הצהוב**, the official fan club of Maccabi Tel Aviv **basketball**, 2003–2013 (Wayback only; from about 2020 the domain is an unrelated WordPress site, so ignore captures after 2013). Home: https://web.archive.org/web/20070508213837/http://www.maccabifans.co.il/. A fan-club site, so a lead below the press (press > sheet > book; fan site sits with the book). What it holds, by URL:
  - `News.Asp?ID=N` (also `News2`/`News3`; ids run to ~11,000, ~3,700 of them captured): news, game reports, columns. The headline index is the news archive (`Archive.asp?rec=N`, ~360 captured pages) plus the homepage captures; pick game reports by headline from there. Game reports rarely give crowd or referees; game-day previews sometimes give the tip-off time and the appointed referees.
  - Photo bank: album pages `Gallery.asp?Category=N`, albums from 2002 to 2011, named "opponent home/away YEAR" or with a date; the images sit under `media/pic_lib/dataYYZZ/<competition>/<game>/` (e.g. `data0708/euroleague/mac_real_2802` = home v Real Madrid 28.02, `mac_X` home, `X_mac` away). Album ids were reused across site versions, so tie an album to the capture of the parent page that lists it, not to its id. A year in an album name may be the calendar year or the season's end.
  - Video: `TV/default.asp?vid=N` (2010–13), `MFPlayer.asp?VID=N`, `Video_Archive.asp?VID=N` (2009–10): mostly the site's own shows and fun clips. The archive does keep about 230 short clip files of single plays: `media/vid_lib/dataYYZZ/<comp>/<yymmdd_opponent>/`, `mf/mf2/mf/elements/videos/<season or dd.mm.yy>/` and `.../videos/<year>/` for 1977–1989 games. The `vid_lib/nosta/` history clips were not archived.
  - Players: `segel_show.asp?num=N` (2003–07) and `team.asp?num=N` (2007–13; `&segel=no` for past players) cards with birth date and place, height, position, seasons, a bio and **one shirt number** (the one worn when the card was written; cards from several site versions can differ). Older players' cards cover the club's whole history. `hall_view.asp` is an A–Z list of every player with links to the cards. `youth_show.asp?num=N` / `segel.asp?show=youth` the youth roster.
  - `nostalgia.asp` (2007–08): history pieces, e.g. the "היה היה" head-to-head series and "החודש לפני" month-in-history, several by the basketball historian; `Titles.asp`, `hall_of_fame.asp`, `history1/2.asp`.
  - `all_fixtures.asp?c=N`, `competition.asp`: fixture lists with round dates and final scores only (no crowd, no referees).
  - Wayback crawling notes: list pages with the CDX API, fetch raw pages with `web.archive.org/web/<ts>id_/<url>`, decode UTF-8 first then windows-1255. Wayback refuses connections after ~20 quick requests: keep every crawl from one machine under one request every 8 s combined, through the shared gate, and stop and ask after three refusals in a row.
- Ultras 96 (ultras.co.il, 2002–2009, Wayback only): https://web.archive.org/web/2004/http://www.ultras.co.il/ — site of the fan group Ultras Maccabi 96. The old ASP site runs 2002–2009 and is what this entry covers. 2010–2016 captures (about 500, most from 2011 and 2013) are a redesigned group site in UTF-8, not crawled yet. From about 2020 the domain is an unrelated site. "All rights reserved": link to it, never copy its photos. A fan site, so a lead below press.
  - **Per-game photo galleries**, mostly football with some basketball and volleyball, 2002/03–2008/09 (about 230 entries): `viewgame.asp?id=N` (2002–06) and `Gallery/ViewGame_Gallery.asp?section=FootBall|Basket&id=N&Year=YYYY` (2006–09). Each gallery page's sidebar lists the whole season with date and score, so one capture gives many games, including galleries never captured themselves. Traps: the score is written sometimes home first and sometimes Maccabi first; a cup final shows the penalty shootout, not the score; a few dates have day and month swapped (09/11/2004 = 11 September), a wrong month or year, or fall a day after the game. Friendlies are labelled `משחק אימון`.
  - **Category galleries** `viewcat.asp?id=N`, with a one-line caption per photo: past photos (2, 80), previous seasons (78), best derbies (82), pyro (39), flags and banners (41), fans (42, 88), group banners (117), 2002/03 title celebrations (59), press clippings (133), the group's 10th-anniversary party 2006 (134). Player categories by name.
  - **News** `one_news.asp?IDNews=N` (about 1,400 captured; titles in the `news.asp`, `magazin.asp`, `turim.asp` lists): per-game stands columns `טור קהל`, the fan-legend series `אגדות מן היציע`, interviews with former players and rival fans. The `קסם צהוב` series and `one_past.asp?IDNews=N` retell famous games (1970–1996). Their dates and scores match the wiki, but some crowd figures do not (14,000 vs 21,000 for the 1970 derby), so a crowd figure from there needs the press.
  - **Songs**: `songs.asp` and `songs.asp?IDCategory=20&page=N` (chants with lyrics, often naming the tune's origin), `cat.asp?cat=songs` (the group's own studio songs with credits). **Former players**: `past.asp` → `past_list.asp?IDCategory=N`, short unsourced fan profiles. **Group history**: `cat.asp?cat=m` (founded 1996), `cat.asp?cat=work`, `katavot.asp` (press about the group).
  - Crawling: list with the CDX API, fetch raw pages via `web.archive.org/web/<timestamp>id_/<url>`, bytes in windows-1255 for the 2002–09 site. Several sessions share one IP, so pass every request through one shared gate (one request every ~8 s in total) or Wayback refuses connections.
- hamaccabim.net (~2021): https://web.archive.org/web/*/hamaccabim.net — fan/information site (check snapshots for rosters & match data)
- **tzahevet.co.il** ("צהבת", basketball fan site, 2001–2012): https://web.archive.org/web/20020120161603/http://tzahevet.co.il/ — about 1,700 archived news pages (`news-open.asp?idnews=N`: game reports, interviews, history pieces), columns and large press-row photos (`gallery`). Pages are windows-1255. Reports name the starting five and sometimes the tip-off time: leads only, below the press and the club. **The live tzahevet.co.il is a different, new site whose game reports are written by AI: it proves nothing.** An article's Wayback capture must be from 2016 or earlier
- **tam.co.il** ("עיתון תל אביב", the Tel Aviv weekly, 1997–2008): https://web.archive.org/web/2001/http://www.tam.co.il/ — about 530 issues, one folder each (`tam.co.il/<d_m_yyyy>/sport1.htm` … `sport4.htm`, early ones `31_10_97/sport.html`), some 2,600 sport pages and more in `magazin*.htm`. Long interviews with Maccabi's football and basketball people, most of them nowhere else. The issue date is the folder name. Hebrew is stored in visual (reversed) order: a search for a normal word finds nothing until each line is turned round; a reader sees it correctly
- **Ha'ir** (Tel Aviv weekly, 2000–2001): https://web.archive.org/web/2001/http://www2.iol.co.il/hair/ — `hair/sport/<id>.stm` and `hair/archive/<issue>/sport/<id>.stm`, about 70 sport pages archived, some of them only an error line. One long interview per issue, about ten with Maccabi football people of 2000/01. Visual Hebrew, like tam.co.il. The pages carry an issue number and no date
- gate11.co.il (~2006): https://web.archive.org/web/20060613183922/http://www.gate11.co.il/ — fan site/forum "Gate 11" (check for photos, match reports)
- hamaccabi.com (המכבי דוט קום, 2004–2013; the domain was reused after 2013, ignore later captures): https://web.archive.org/web/2005/http://www.hamaccabi.com/ — fan site for football and basketball. About 249 game reports are captured as `sikor.asp?ID=N` (index: `magazin/sikorim_archive.asp`), plus news (`next.asp?ID=N`), player cards (`statistics/players.asp?ID=N&Game=soccer` or `Game=basketball`: birth date, shirt number, career, fan chant), and per-game gallery and fan-song pages (HTML only: Wayback kept almost none of the photos and none of the video or song files). List captures with the CDX API and read the raw page via `web.archive.org/web/<timestamp>id_/<url>`; pages are UTF-8 or windows-1255, and Wayback refuses connections after ~20 quick requests, so fetch one page every 6–12 s. A lead, below press: most reports carry date, round, stadium, crowd and referee in a side box, but the box's dates are sometimes month/day swapped or a day off, crowds are rounded, on some 2004 pages the whole box belongs to a different game than the report under it (match a report by its headline's opponent and score, never by the box), and the 2004 ratings/line-up boxes repeat one placeholder name (`ל. שטראובר`) for unknown players, so a box name is evidence only when the report's prose agrees. Player-card birth dates are sometimes written month-first, so check any of them against another source.
- **maccabi.co.il**, the basketball club's own site: https://maccabi.co.il/games/ (live) and https://web.archive.org/web/2008/http://www.maccabi.co.il/ (the old site). Official, so above the fan sites but still below the press (press > sheet > book). Two generations:
  - **The live site** (WordPress) has a page for every game from 1953: `maccabi.co.il/games/<opponent>-<dd-mm-yyyy>/`. The old `gameZone.asp?gameID=N` links that about 2,100 game pages carry in a `כתבה` slot ("סיקור המשחק באתר מכבי") redirect there, so they still work. A page gives the date, running quarter totals (15/29/57/90, not per quarter), the box score and often the club's report. It never gives referees or crowd. Every page is listed in `wp-sitemap-posts-game-1.xml` and `-2.xml` (about 3,600); the same sitemap index lists `players` (418 cards, each listed twice under two URL encodings: birth date, height, one shirt number, years at the club, titles, bio), `staff`, `game-articles` (2,795 reports) and `timeline` (season pages). Traps: the venue in the page's JSON-LD is the club's current home arena on almost every game, even 1960s away games, so ignore it; a 0:0 or x:0 score means "no score"; a tied final is the regulation score of an overtime game (the site drops overtime); 00:00 and 01:00 hours are blanks; many 1950s dates sit one or two days before the press date; European games of 1990–91 exist as empty shells dated 01-01-YYYY; on recent games the "home" box score sometimes mixes both teams' players; the opponent field on a few cup and pre-season pages names the wrong team. Fetch it directly (not via Wayback) at about one page a second. Its box scores of State Cup games from 2003 to 2011 fill games the wiki has points only for, but rows contain slips, and the fouls column changes meaning from game to game (next bullet). Compare each column's sum with the total line, and the row with Yedioth's box the day after.
    - **Trap, the box score's `עבירות של / על` column holds two numbers, and which one is the player's own fouls differs between games.** Add up each of the two over the team and compare with the fouls and turnovers of a player the wiki already has, before copying a row by hand; reading one column off turns fouls into steals.
  - **The old ASP site** (Wayback, 1997–2015) has a sparse `hebrew/` site of 1997–2000 in visual (reversed) Hebrew, and Flash-only home pages from 2001 to 2005. The 2003–05 per-game pages are `MaccabiPremiershipMainPageHeb.asp?x=N&Season=PL&SeasonYear=200304` (also `...EuroLeague...`, `...IsraeliCup...`, and `...Heb800`/`...Heb0304800` copies of the same game). There are 2005/06 game summaries, `GameSummary.asp?ID=N&Type=T&SeasonYear=200506`, and news and game reports, `News.asp?ID=N` (ids 1–5,182, about 3,600 captured, 2006–2015; plus `News3.asp`). A report there ends with a line like `שפטו: ..., 2,500 צופים בהיכל NOKIA` with referees and crowd, and the copies migrated to the live site's `game-articles` dropped that line. The site also has squads per season (`Team.asp?cYear=YYYY`, back to the 1950s), player cards (`Player.asp?PlayerID=N&cYear=YYYY`, and `MaccabiPersonalPlayerHeb04.asp?PLN=NN` for 2003–06), history text (`MaccabiHistoryHeb.asp?History=..&x=N`) and per-game galleries (`Gallery.asp?GameID=N`). List captures with CDX prefix queries (`url=maccabi.co.il/news&matchType=prefix&collapse=urlkey`). A domain-wide CDX query times out, because a 2013 crawler trap (`'images/css/css/js/...`) holds thousands of junk URLs. Fetch with `web.archive.org/web/<ts>id_/<url>`; pages are UTF-8 or windows-1255.
- **maccabi-tlv.co.il**, the football club's own site, 2005–2015 on Wayback: https://web.archive.org/web/2013/http://www.maccabi-tlv.co.il/iw/ (the live site is current). Official, so above fan sites, below the press. Site generations:
  - 2005–09 ASP.NET: `Game.aspx?gid=<code>` and `GameInfo.aspx?gameId=<code>` (previews with date, kick-off hour, stadium, ticket prices), `ArticleResponse.aspx`, `ImageGallery.aspx`.
  - 2009–11 ASP: `GameStats.asp?GameID=N` (both line-ups with substitution minutes, plus a minute-by-minute account), `Gallery.asp?cYear=Y&Zone=Z&GameID=N` per-game galleries, `Data.asp?id=N` news.
  - 2012–15 match centre: `iw/match/N` (Hebrew) and `en/match/N`. Each game has the date, competition, score and half-time score, stadium, crowd, referee, both starting line-ups with shirt numbers and the captain, both benches, coaches, and every event by minute (goals, cards, substitutions; minute 0 means unknown). It reaches back to at least 2001. Player cards are `iw/player/N`, with fixtures and squads per season.
  - 2015–16 WordPress: `match/<yyyy-mm>-maccabi-tel-aviv-N/`, which load the game data by script, so the archived HTML has none.
  - The live site: `match/<yyyy-mm>-<team>-<team>/events/`, with the team names in Hebrew, hyphens for spaces and no quote marks (`ביתר-ירושלים`); when one order gives a 404, try the other (`2003-05-מכבי-תל-אביב-מכבי-נתניה`, though Netanya hosted). It lists goals, cards and substitutions.
  - **Trap: agreement between the live site and the wiki proves nothing.** On four games of 2001–05 its players and cards were the same as the ones the bot imported into our game pages in 2018, with the minutes blank in both, so it is probably where those values came from. In all four, the next day's Yedioth and the club's site of the time named another player. So before changing a player, a card or a substitution, open the live match page too and name it in the row's evidence. When it disagrees with the press, the change goes to the owner (`CLAUDE.md` section 0.1).

  List with the CDX index pages (`page=N`, about 100 pages), and fetch as above.

**National archives:**
- Israel State Archives: https://catalog.archives.gov.il/
- NLI — JPress (historical Jewish press): http://web.nli.org.il/sites/jpress/Hebrew/pages/default.aspx — browse by year: https://jpress.org.il/Olive/APA/NLI_heb/
- NLI — Jrayed (enhanced search, Arabic+Hebrew): https://jrayed.org/en/newspapers/home
- NLI — Ephemera/posters: http://primo.nli.org.il/primo-explore/search?query=any,contains,%D7%9E%D7%9B%D7%91%D7%99%20%D7%AA%22%D7%90&tab=default_tab&search_scope=Ephemera1&vid=NNL_Ephemera&sortby=rank&lang=iw_IL
- NLI — Hadashot newspaper (color): https://www.nli.org.il/he/newspapers/
- NLI photos, posters and documents (Dan Hadani press photos from the late 1960s to the 1990s, Boaz Lanir, match posters): the site and the Rosetta delivery server (`rosetta.nli.org.il/delivery/DeliveryManagerServlet?dps_pid=IE…`) refuse scripts with a Cloudflare 403, and we don't work around it. Two other public services answer scripts, so go through them:
  - **Find items in the catalogue**: `https://nli.alma.exlibrisgroup.com/view/sru/972NNL_INST?version=1.2&operation=searchRetrieve&recordSchema=marcxml&maximumRecords=50&query=…` (50 records a page at most; the total is in `<numberOfRecords>`, and `&startRecord=51` gets the next page). `alma.all_for_ui=IE175322222` finds the record behind a Rosetta link. Never guess IE or FL numbers.
  - **Read the record**: `907 $c` = IE (the item), `$d` = FL (one picture file), `$k` = `AR_EVERYONE` (open) or `AR_IP_RANGE` (only inside the library), and treat any other value as not open. No `907` means the record gives no picture number. `245 $a` = title; `773 $t` = the film or album it belongs to; `093 $d` = the archive; `520` = caption (often missing); `903 $c` = copyright status; `939 $a` = licence.
  - **Get the picture**: `https://iiif.nli.org.il/IIIFv21/<FL>/full/full/0/default.jpg` for full size, `/full/600,/0/default.jpg` for a thumbnail, `/info.json` for the dimensions. A few files answer 500.
  - **Search traps**: an archive's full name can return nothing or only a few of its items, so combine single words: `alma.all_for_ui="הדני" and alma.all_for_ui="כדורסל"`. Titles are vague ("Maccabi – Hapoel, 1987") and "Maccabi" may be Jaffa or Haifa, so open the pictures before matching a game. A film often mixes events.
  - **Dates**: poster records often swap day and month and sometimes have the wrong year. Read the date printed on the poster.
  - **Rights differ per record** (`903`, `939`): Hadani photos over 50 years old are public domain and newer ones carry a "free use license"; Lanir's are non-commercial only. Most posters are "Copyright status not determined" with "no license subject to copyright"; some records are "privacy restricted access".
  - **Link for people**: `https://nli.primo.exlibrisgroup.com/nde/fulldisplay?vid=972NNL_INST:NLI&lang=he&docid=alma<record id>`.
- Israeli Museums Portal: https://museums.gov.il/he/items/Pages/default.aspx
- Harvard Digital Collections: https://digitalcollections.library.harvard.edu/catalog
- Israeli Film Archive: https://jfc.org.il/
- GPO National Photo Collection: https://gpophoto.gov.il/ — 160K+ digitized photos since pre-1948
- Maccabi World Union Archive: https://www.maccabi.org/who-we-are/archive — ~30K photos, posters, films from early 20th century
- Israel State Archives on YouTube: https://www.youtube.com/user/israelarchive/search
- Kan (public broadcaster) sports archive: https://www.kan.org.il/lobby/kan_sport/
- Vanished heritage stadiums of Tel Aviv-Jaffa (PDF, Avnei Moreshet / Prof. Eliyahu Stern, 2026): https://hamoreshet.org.il/viewer.php?file=/wp-content/pdf/present-based-past/Tel_Aviv_Disappeared_Stadiums.pdf — visual essay on the football & basketball grounds that disappeared from the city, incl. Maccabi TLV historical home grounds, with photos and dates

**Press:**
- Ynet archive: https://www.ynet.co.il/home/0,7340,L-4269-77-57,00.html
- Walla Sports: https://sports.walla.co.il/
- Old sport5.co.il (Sports Channel site, 2000–2005, Wayback only): https://web.archive.org/web/20040211051049/http://sport5.co.il/ — news and game reports, mostly football and basketball; its volleyball section has only 37 archived articles (2000–02). A news site, so a lead below the press. URL shapes: `DisplayAbstractDetails.asp?AbstractID=N&NodeID=N` (2000–02, also on e.sport5.co.il and sport5.nonstop.net.il) and `Articles/Article.asp?ArticleID=N&CategoryID=N` (2002–05). The exact archived URL is needed, including NodeID/CategoryID.
  - Reading: bytes are windows-1255, and the early pages store each Hebrew line in visual (reversed) order. Some captures print dates as month/day. URLs holding `%26` instead of `&` were archived as a menu with no article text (603 articles lost). About 4 in 10 raw fetches returned 503 the first time and most worked on a retry.
  - Matching to the wiki: sport5 writes `בית"ר`, `פ"ת`, `ראשל"צ`, `כפ"ס`, and Cargo returns quote marks as `&quot;`: unescape and normalise both sides first, or whole opponents never match.
  - Crawled 2026-12: about 10,400 articles saved. The site from 2007 on (`articles.aspx?docID=N`) was not crawled.
- JTA archive (Jewish Telegraphic Agency, 1923–): https://www.jta.org/archive — short English cables, a lead below the Hebrew press. A WordPress site: `https://www.jta.org/wp-json/wp/v2/archive?search=<word>&after=1919-01-01T00:00:00&before=1949-01-01T00:00:00&per_page=100` returns posts with their full text (tags: soccer 5592, sports 39623), one polite request every few seconds. Palestine sport is thin and stops around 1935: the 1927 Maccabi Palestine tour of the USA, the 1929 cup, Maccabi TA's coach Pollak in 1935; nothing on the 1936 or 1939 tours. "Maccabee" can be any Maccabi club (often Hasmonean Jerusalem), and a post's date trails the game by days.
- Pendel magazine (youth sports magazine, 1971–1981): https://pendelmag.com/index.html. It gives each issue's date (issues.html and the pages it links to) and serves issues 100–213 and 228 as PDFs at `https://pendelmag.com/pdf/<NNN>.pdf`. All of them are also on the Drive (see the Pendel row in `.claude/drive_research_sources.md`, which says where 228 is), so read from there.
- HaOlam HaZeh (weekly magazine archive): https://thisworld.online/
- Children's reading booklets (hpt.co.il): https://www.hpt.co.il/?Reading=1
- Trove (Australian newspapers — Maccabi tours): https://trove.nla.gov.au/
- Newspapers.com (US — Maccabi tours, paid): https://www.newspapers.com/
- British Newspaper Archive (UK — Mandate-era + European matches): https://www.britishnewspaperarchive.co.uk/ — pages are paid, but search results with snippets are free in a browser and name the local papers that covered a game (Falkirk Herald, Sussex Express, Derby Daily Telegraph); look for the same day in a free paper first.
- Europeana (European newspapers 1618–1996): https://www.europeana.eu/
- **Opponent-country newspapers**, for a game against a foreign team. They add what the Israeli press lacks: opponent line-ups, the referee, crowd figures, photos of our players and kits. Search every issue from about 3 days before the game to 5 days after it, Sunday editions included, and follow "continued on page N" to both ends of the article. Names are spelled by ear ("Miremowitz", "Rafael Kevy" for רפי לוי), so match them against the line-up. Every archive below gave something on a Maccabi game, except Le Temps, which is not read yet:
  - Netherlands, Delpher: https://www.delpher.nl/ — open to scripts. Search `https://jsru.kb.nl/sru/sru` with `x-collection=DDD_artikel`, `recordSchema=ddd` (without it the page and paper name are missing) and `date within "DD-MM-YYYY DD-MM-YYYY"`; article text at `https://resolver.kb.nl/resolve?urn=<article urn>:ocr`, page scan (JP2) at `<page urn>:image`. The page number is the `ddd:page` field of the search record; the page urn is the article urn with `:aNNNN` replaced by `:p006` (three digits, `ddd:010376365:mpeg21:p006`). Gave reports on the two Twente games of July 1977: the four best pages are on the Drive, and the search finds more, mostly short notices.
  - Austria, Arbeiter-Zeitung (1945–1989): https://www.arbeiterzeitung.at/ — its full-text search (`/suche/erweitert`) needs a registered user, and robots.txt keeps scripts out of `/suche/`, so a person searches there. Scripts can open the issue pages: OCR them and look for "Aviv" (English tesseract is enough). A page is `/ausgabe/YYYYMMDDa/<page>`, and the `a` is required. Gave full reports, line-ups and a referee for the First Vienna games of July 1978.
  - Iceland, timarit.is: https://timarit.is/ — all the Icelandic papers, with text search, but only in a browser: scripts get a security check, so a person downloads each page (the PDF button). Older papers often write "Ísraelsmenn" (Israelis) and not "Maccabi", so search by date too. The number in the PDF file name counts from 0 (`i1p7` is page 8). Newer Morgunblaðið issues keep the sports section apart, with its own page numbers: pick it in the viewer's dropdown (file name `i2`); a hit on the back page may be only a teaser. Gave the 1956 game against Iceland in New York, with four photos of our players, the Keflavík games of 1994 and the KR Reykjavík game of 13 July 2017.
  - Singapore, NewspaperSG: https://eresources.nlb.gov.sg/newspapers/ — the Straits Times and Eastern Sun, for the Asian Champion Club tournaments. Scripts get a browser check, so a person searches and downloads. Search results showed Straits Times reports of 1 and 4 April 1971 on the final that Iraq's Police Club refused to play; no page downloaded yet.
  - Switzerland, e-newspaperarchives.ch: https://www.e-newspaperarchives.ch/ — Swiss papers, among them the Zurich daily Die Tat (1935 to 22 September 1978). Search and result titles work in a browser after its security check; article text and page PDFs need a login (SWITCH edu-ID), and fast background requests get 403. Gave the Zürich game of 1978, the Grasshoppers games of 1995, and the titles of the August 1950 tour (Lausanne, Lucerne, FC Bern 5:5, Young Fellows).
  - Switzerland, Le Temps archives: https://www.letempsarchives.ch/ — Gazette de Lausanne, Journal de Genève and Le Nouveau Quotidien (1990s), free page images. Not read yet. robots.txt forbids all automated access, so only a person browses it. Search `/recherche?q=Maccabi`; `gdl:DD.MM.YYYY` in the query opens that day's issue.
  - Turkey, Milliyet: https://gazetearsivi.milliyet.com.tr/ — every issue 1950–2007, free with a registered account. Gave the Fenerbahçe games of August 1996, crowd figure and substitutions included.
  - Scotland, Glasgow Herald on Google News Archive: https://news.google.com/newspapers — free, about 1806–1990, browse by date (`?nid=GGgVawPscysC&dat=YYYYMMDD`). Pages come as image tiles, and the page order follows the viewer's "Next Page" link, not the number in the address. Gave the Dundee (1951), Falkirk (1953), Hearts and Morton (1966) games.
  - Italy, l'Unità: https://archivio.unita.news/ — the whole run, free PDFs (`/assets/main/YYYY/MM/DD/page_NNN.pdf`). Gave a full report with line-ups and a photo of the Lazio game of 29 August 1954.
  - Eastern Europe, Arcanum: https://adt.arcanum.com/ — Yugoslav (Borba, Politika, Magyar Szó), Hungarian (Népsport), Romanian, Polish, Bulgarian, Soviet and Georgian papers. Search and text snippets are free in a browser; pages need a paid subscription. The snippets alone mapped the 1950 Yugoslav tour (11 games), MTK 1947, Vojvodina 1954, Radnički 1959 and Dinamo Tbilisi 1989. Spell the club as the language does: Makkabi, Makabi, Макаби, Маккаби.
  - Korea, Naver News Library: https://newslibrary.naver.com/ — Dong-A, Kyunghyang, Chosun, Maeil 1920–1999, free, search 마카비. Gave the 1969 and 1971 Asian club finals; the page viewer allows only a low-resolution capture.
- Yedioth Ahronoth full archive (**requires TAU access**): http://192.115.83.120.rproxy.tau.ac.il/Olive/APA/Test/
- ProQuest Global (**requires TAU access**): https://www.proquest.com/?accountid=14765

**Local newspaper scans (MaccabiPedia shared Google Drive, `ארכיונים/ארכיון עיתונים/`):**
- Yedioth Ahronoth single sports pages 1939–2021 and full issues 1940–2019 (both text-searchable), Hadashot HaSport full daily issues 1954–84 (image-only), plus Sport HaBoker 1936–46, Aspaklaria 1947–48, Sport Israel 1949–50, Maariv 1994. Layout, search script, bulk OCR and how to date a game from them: `.claude/newspaper_archives.md`.

**Other research sources on the same Drive:** club books and biographies, the Football Association photo archive, Pendel magazine 1970s–1980, Shem HaMischak clips 1996–2005, the 12p forum dump, interview recordings with transcripts, match programmes, memorabilia (posters, kits, tifos), early league tables 1920–40, picks from public archives, and our own fanzine and writing drafts. What each one is, its years, format, text layer and how to search it: `.claude/drive_research_sources.md`.

**Memorabilia (tickets, programmes) and recorded games:**
- Internet Archive items (not the Wayback Machine): https://archive.org/ — collection `historicalbasketballguides` holds scans of about 34 Maccabi basketball programmes (1988–2004) and tickets. Movie collections (`opensource_movies`, `folksoundomy`, `sportstelevision`) hold full TV recordings of Maccabi football and basketball games from 2012 to 2026, often bundled several games to an item. Search API: `archive.org/advancedsearch.php?q=collection:<c> AND (maccabi OR ...)`. Files per item: `archive.org/metadata/<id>`.
- Bidspirit (aggregates Israeli auction houses): https://il.bidspirit.com/ — the house "הפעם השלישית" (`third-time`) sells Israeli sports memorabilia. Most of its Maccabi basketball tickets are already on the wiki. API details: search `il.bidspirit.com/services/search/searchItemsWithSearchServer/?...&time=PAST&token=<text>`, then full lot text from `getLotItemInfo?catalogKey=<ownerKey>&idInApp=<id>`.
- eBay, Kedem auctions: have Maccabi tickets, but both block bots, even headless Chromium. Ask the user to save the search page as HTML.

**Photos:**
- Getty Images: https://www.gettyimages.com/photos/maccabi-tel-aviv
- Facebook old photos album: https://www.facebook.com/media/set/?set=a.10201605865284990&type=3
- Retro blog 1: https://futboltelevisionretro.blogspot.com/2015/07/maccabi-tel-aviv-tv.html
- Retro blog 2: https://lagaleriadelfutbol.blogspot.com/2015/07/maccabitelaviv.html
- Alamy (including B&W historical): https://www.alamy.com/stock-photo/maccabi-tel-aviv.html
- Yoash Alroei blog: https://yoashtvblog.co.il/ — personal Israeli sport/history archive (research, vintage photos, first-hand recollections), incl. Maccabi TLV history posts
- 12p forum thread of old photos, mostly 1980s: https://forum.12p.co.il/index.php?app=forums&module=forums&controller=topic&id=175399
- Maccabiah exhibition photo (Ben Gurion airport): https://www.maccabiah.com/he/maccabiah/%D7%AA%D7%A2%D7%A8%D7%95%D7%9B%D7%AA-%D7%94%D7%9E%D7%9B%D7%91%D7%99%D7%94-%D7%91%D7%A0%D7%AA%D7%91%D7%92/%D7%9C%D7%90-%D7%A8%D7%A7-%D7%91%D7%A1%D7%A4%D7%95%D7%A8%D7%98-%D7%91%D7%94%D7%9B%D7%9C

**Forums:**
- 12p forum (songs, tifos, photos, all sports): https://forum.12p.co.il/
- 12p tifos page: https://12p.co.il/%D7%AA%D7%A4%D7%90%D7%95%D7%A8%D7%95%D7%AA/ (an older copy on the Wayback Machine: https://web.archive.org/web/20140803090116/http://www.12p.co.il/%D7%AA%D7%A4%D7%90%D7%95%D7%A8%D7%95%D7%AA)
- 12p gallery on YouTube (songs, tifos, atmosphere): https://www.youtube.com/@12pgallery
- **12p offline archive**: Full dump (98K topics, 3.7M posts) as SQLite DB + raw HTML on MaccabiPedia shared Google Drive. See `README.md` next to the DB for schema and queries. Searchable offline without accessing the forum.

**Tools:**
- List of club wikis and official sites worldwide: https://docs.ufpr.br/~mmsabino/sstatistics/fontes_pesquisa.html
- Ironi Ashdod's page on Maccabi: http://ironi-ashdod.co.il/team/%D7%9E%D7%9B%D7%91%D7%99-%D7%AA%D7%9C-%D7%90%D7%91%D7%99%D7%91

## Football

- **maccabi-tlv.nana.co.il** (the football club's official site, 2001–2004): https://web.archive.org/web/2003/http://maccabi-tlv.nana.co.il/ — 8,781 archived addresses. About 120 game pages with shirt numbers, minutes of goals, cards and substitutions, crowd and referee; 820 articles; league tables from 1948/49; photos; 67 wmv clips. Traps: the score is printed away-first, Hebrew is in visual order, and some event lines carry the wrong player, so compare a name with the press before using it. The minutes were compared with Yedioth of the next day on 118 games (2000/01–2005/06): where the wiki and the site differ by two minutes or more, Yedioth backed the wiki 15 times and the site 4, so a minute that only the site gives is a lead. Its shirt numbers are never used (`data_rulings.md`). A game page's address is `Reports/ShowGame.asp?GameID=N`

**Stats & results:**
- RSSSF league tables: http://www.rsssf.com/tablesi/israhist.html
- RSSSF top scorers: http://www.rsssf.com/tablesi/isratops.html
- RSSSF Israel in European Cups: https://www.rsssf.org/tablesi/isra-ec.html
- Football Association Archive: http://archive.football.org.il/
- The old IFA site football.org.il (about 2004–2017, gone; Wayback only): https://web.archive.org/web/20130929200535/http://football.org.il/Archive/Pages/History.aspx?page=1&TITLE=&START_DATE=&END_DATE= — its `/Archive/Articles/Pages/` section keeps about 4,200 articles, and the best of them are a history series by Asher Goldberg (`history<N>.aspx`, `articlehistory_<date>.aspx` and similar names, about 110 pages, listed on `Archive/Pages/History.aspx?PAGE=1..5`): the Mandate-era cups and leagues, the 1936 title derby, the War Cup, cup finals of the 1950s–60s, and player biographies (Pantz, Mirmovich), often with full line-ups, goal minutes and crowds. Several MaccabiPedia game summaries were already written from it, so check the page before calling a fact new. The rest is IFA news (national teams, youth, referees, discipline, cup draws). List pages with the CDX API (`url=football.org.il/Archive/&matchType=prefix`) and read the raw page via `web.archive.org/web/<timestamp>id_/<url>`: the title is in the hidden `hdnArticleTitle` field, the text in the `…RichHtmlField` div, the gallery with captions in `oImageGallery`. The gallery images are 317×217 px, too small to use, but their captions name the people. A picture-hash check against the IFA photo archive on the Drive (`ארכיון_ההתאחדות`, see `.claude/drive_research_sources.md`) found no pair, because the site crops every photo to one frame and many are newspaper clippings. The news pages of 2004–2017 add match reports of Maccabi's league, cup and Toto Cup games and player obituaries; their old-style pages (`oArticle<N>.aspx`, `LigatHa'Al…`, `TotoCup…`) carry the generic title "The Israel Football Association", so read the text, not the title. The site that replaced it (2017 on; the live site answers scripts with a 403, so read it through the Wayback Machine too) keeps its articles under `/magazine/?itemid=<GUID>` and `/?itemid=<GUID>` (about 900 in the archive): Goldberg's series was republished there, along with new pieces such as the 1962 cup final at the university stadium in Jerusalem, players' memories and reports of the cup and Toto Cup finals of 2017–2024. The title is in `<title>`, the date in `span.date`, the text in `section.sv-content`; some captures come gzipped. `/?catid=` pages are only lists of links. The club pages (`/Clubs/Pages/…`, Maccabi is `CLUB_ID=1061`) are a data directory of squads, game lists and honours, not articles. A secondary account written decades later: some of its scores differ from the wiki (e.g. the 1944 War Cup game against הכח ת"א, the 1965 cup semi-final), so settle each fact from the press of the day.
- football.co.il (the league's own site): https://www.football.co.il/stats/ — current tables with IFA rulings and deductions applied; the data is a JSON API with no captcha (`.claude/season_page_tables.md`). Its archive is unreliable (2025/26 broken), so prefer it for the current season only
- WildStat: http://wildstat.com/p/5015/club/ISR_Maccabi_Tel_Aviv
- Transfermarkt: https://www.transfermarkt.us/maccabi-tel-aviv/startseite/verein/119 — squads, transfers, market values, all seasons
- FBref: https://fbref.com/en/squads/04c011d8/history/Maccabi-Tel-Aviv-FC-Stats-and-History — advanced stats (xG etc.) from 1992-93
- WorldFootball.net: https://www.worldfootball.net/teams/maccabi-tel-aviv/ — all results + all-time player list
- dbFCZ, FC Zürich's games from 1920 (all the official ones, many friendlies): https://www.dbfcz.ch/ — dates and results, including both Intertoto games against Maccabi in 1978 (24 June, 29 July)
- Wikipedia — International Football: https://en.wikipedia.org/wiki/Maccabi_Tel_Aviv_F.C._in_international_football
- DFB Datencenter (German FA data center): https://datencenter.dfb.de/en/clubs/maccabi-tel-aviv — Maccabi's games in the Champions League (with some of its qualifiers), Cup Winners' Cup, UEFA Cup / Europa League (slug `europa-league` for both), Conference League and the Europa League qualifiers from 1992/93, not only games against German clubs. Many qualifiers are missing: `qualifikation-zur-champions-league` holds only squads, and there is no Conference League qualifier slug. A December 2026 check found no Maccabi game in it that the wiki lacked. Each match page gives date, kick-off, venue, referee and half-time score, usually the crowd; group-stage games and games against German clubs also have line-ups, numbers, goals with minutes, cards, substitutions, both assistants and the VAR. Each team-season page (`/competitions/<competition>/seasons/<season>/teams/maccabi-tel-aviv`) lists Maccabi's squad with shirt numbers, birth dates and contract dates, and some competition has such a page for every season since 1992/93, even when no match is listed. A real page shows the squad table; a wrong slug or season gives an empty page. No robots.txt; plain HTML, no API.
  - **Finding pages:** the club page shows only the current season and the site has no season list. Walk the season dropdown on a team-season page, then also try every season by hand, because the dropdown omits seasons that do have matches. The German site (`/competitions/...`, no `/en/`) has the qualifying competitions as their own slugs (`qualifikation-zur-champions-league`, `qualifikation-zur-europa-league`); the English site uses numeric season ids for recent seasons. The dropdown writes some seasons as `2024-25` and some as `2024-2025`; the wrong form returns an empty 200 page, so retry the other one. A wrong competition slug also returns an empty page, not a 404. Nothing before 1992/93: no Intertoto, no Asian Champions Cup.
  - **Traps:** times are German local time. A penalty shoot-out is shown as the score (Hajduk 2016: `3:4`). "Bloomfield" is given for almost every Maccabi home game, including Netanya, Ramat Gan, Haifa and the war-time games abroad. Stoppage time is often `90+0`. It mixes up namesakes (Dan and Ben Biton, Dan and Amit Glazer, Dor and Daniel Peretz, Idan Nachmias shown as Sagiv Jehezkel). Some pages put an event under the wrong team, so take a player's team from the line-ups, not from the event's side. Goals carry the running score (`1:2`); a goal without one was disallowed. Own goals are marked `Own goal` after the name and credited to the other team; the wiki files them under the scorer's team. It is a compiled source, below the press: treat a conflict as a lead to check in the paper of the day.
- Hapoel Petah Tikva museum: https://hpt.co.il/ — a club archive with every Hapoel Petah Tikva season, so also their games against Maccabi. A game page has the date, score, scorers with minutes, their line-up, referee, crowd, and the press reports: some typed out in full, others as clippings (`דבר`, `הבוקר`, `המשקיף`, `מעריב`, `על המשמר`), papers our Drive lacks for 1948.
  - **Pages:** a game is `/game/<season end year>/<competition>/<n>` (`/game/1948/other/3` is 13.3.1948); also `/seasons/<year>`, `/players/<Name>`, `/stats/opponents/maccabi_tel_aviv`.
  - **Traps:** `מחזור N` there follows Hapoel Petah Tikva's own games (13.3.1948 is their 3rd and Maccabi's 1st). The 3:3 with Maccabi Petah Tikva after it is listed under the emergency league, while the Mandate league book calls that game a friendly.
  - **Access:** pages sit behind a browser check (HTTP 429 to scripts, `robots.txt` included). Don't work around it: ask the user to save the page as HTML, which keeps the typed reports and the clipping links. The clippings themselves (`images.hpt.co.il`) open normally.
- Wikipedia — season category (partial, 1920–1923): https://en.wikipedia.org/wiki/Category:Maccabi_Tel_Aviv_F.C._seasons
- American Soccer History Archives (ASHA): https://ussoccerhistory.org/ASHA/ASHA/ — one plain-HTML page per US season (`year/<YYYY>.html`, no search box) listing tours by foreign teams in the US and by US teams abroad: dates, opponents, scores, cities and a tour roster (some tours are marked incomplete). To search, open the year page and look for `Maccabi`, `Palestine`, `Israel` and `Hapoel`; `Maccabi` also finds US clubs of that name (New York, Chicago, Los Angeles). It lists Maccabi tours in 1927 ("Maccabi F.C. of Tel Aviv") and 1936, a US all-star game against "Maccabi" in Jaffa (19.10.1951), and Israeli teams in 1947–1970. It has no scorers, no crowds for the 1927 and 1936 Maccabi tours (later Israeli tours do carry them), and it misses the fall 1956 tour. Its 1936 opponent names, dates and scores are already in use: on 21.11.2026 the Detroit game title was moved to אולסטארס מישיגן with its help. The opponent-city pages it leads to carry the rest, e.g. Frank Dell'Apa's Boston Globe-based page (Boston crowd 25000 → 8000) and soccermadeinstlouis.com (the St. Louis line-up clipping). It is a secondary compilation and several of its 1936 dates differ from the wiki's, so treat it as a lead and settle each fact from the press of the day.

**Books:**
- "ליגת ההתאחדות לכדורגל בתקופת המנדט הבריטי 1930-1948" (Eran Raval, 2022): every Mandate-era league game with scorers, often venue, referee, crowd and line-ups, and league tables. A PDF with a text layer on the Drive (`.claude/drive_research_sources.md`). Its scorer lists follow the majority of the newspapers, and the footnotes name the papers that disagree, so read the footnote before calling a conflict settled.

**Squads & players:**
- Transfer dates thread (X/Twitter): https://twitter.com/austurgi/status/1424947619260862468

**External club-history archives (opponent POV):**
- Scored catalog of ~130 per-club archives / meta-league databases — see [external_club_history_sites.md](./external_club_history_sites.md). Use these to find Maccabi TLV match details from the opponent's side (lineups, attendance, reports).

**Video:**
- maccabi-videos Vimeo: https://vimeo.com/428829885
- maccabi-videos YouTube: https://www.youtube.com/channel/UCxnAYpW-2OJUXbrSil5EeQQ
- maccabifullgame: https://www.youtube.com/channel/UCD5xM1VeIT7VaMhqv3xOZVw
- mtaarchive: https://m.youtube.com/user/mtaarchive
- oren211180: https://www.youtube.com/@oren211180 — mostly basketball (see the Basketball **Video** section), plus short football clips, mainly 1955–1995: goals, cup finals and derbies
- Fan and archive channels (YouTube unless noted):
  - NirHoori: https://www.youtube.com/@NirHoori-ii2vk
  - Old VHS tapes: https://www.youtube.com/@old-vhs-cassettes
  - Maccabi Netanya museum: https://www.youtube.com/channel/UCYU6tubzlzCofhIyV6gtPbw
  - Rak Maccabi: https://www.youtube.com/user/talhollander/videos
  - RAFI457 (Dailymotion): https://www.dailymotion.com/RAFI457/videos
  - Moshiko8: https://www.youtube.com/user/moshiko8/videos
  - Igal3232: https://www.youtube.com/user/IGAL3232
  - Unnamed channel: https://www.youtube.com/channel/UCGASJb2eN4q3myh8X3puSlg
  - King12: https://www.youtube.com/channel/UChNvpb-46shCJ46HpGcrpKw
  - Ultras 96 gallery: https://www.youtube.com/user/ULTRAS96Gallery/videos
  - MTAGold: https://www.youtube.com/user/eman12b/videos
  - 12p (השחקן ה-12): https://www.youtube.com/channel/UC_99ZaTojdch76HejJUkcVw
  - history0811: https://www.youtube.com/user/history0811/search?query=%D7%9E%D7%9B%D7%91%D7%99
  - YellowEmpire: https://www.youtube.com/channel/UCV0hd-MvTxjvWGik_O0emuQ/videos
  - Sport archive 1: https://www.youtube.com/channel/UC3fmhtLpKrJ525atoWJ4CCA
  - Sport archive 2: https://www.youtube.com/user/GamesSportsHD
  - arikezra: https://www.youtube.com/user/arikez/
  - maccabi videos (Dailymotion): https://www.dailymotion.com/maccabivid
  - pizz: https://www.youtube.com/user/pizz121987
  - "מלכת השכונה": https://www.youtube.com/channel/UCN2Sg4EFuIoxqcsN9gR1vqA
  - roei91g11: https://www.youtube.com/@roei91g11/videos
  - takzirim: https://www.youtube.com/@takzirim-f6b
- Maccabi TLV in Europe blog: https://mtainuefa.weebly.com/

**Songs:**
- 12p forum threads (2003–2014): https://forum.12p.co.il/index.php?showtopic=157350
- 12p player songs 2013/14: https://forum.12p.co.il/index.php?showtopic=151107
- 12p new songs 2009: https://forum.12p.co.il/index.php?showtopic=111646
- 12p old songs (2003): https://forum.12p.co.il/index.php?app=forums&module=forums&controller=topic&id=1224

## Basketball

- **aba-liga.com** (the Adriatic League's own site): https://www.aba-liga.com/calendar/2/1/ — official box scores of every Maccabi game in 2002/03 (season id 2) and 2011/12 (id 11): minutes, shots, rebounds by kind, assists, steals, turnovers, blocks, fouls, shirt numbers, quarters, three referees, tip-off. `calendar/<season>/1/` lists the matches, `match/<n>/<season>/1/Boxscore/` is one of them. **Match numbers repeat between seasons and are not in date order: check the teams, the date and the score on the page.** Tip-off is Central European time. A column that is zero for the whole team was not recorded. No crowd. In three 2002/03 games its quarters differ from Yedioth's running score, and Yedioth agreed with the wiki each time. robots.txt closes `/stats/get/` and `/live-match/` and asks for two seconds between requests
- **segevsport.com** (2003–2006): https://web.archive.org/web/2005/http://www.segevsport.com/ — box scores of Israeli games. Read in full: it confirms the wiki and adds nothing
- **ynet "איפה הם היום" / "לאן נעלמו כוכבי העבר"** (2005–2008, live): https://www.ynet.co.il/articles/0,7340,L-3127864,00.html — a series of long interviews with former players of Israeli basketball, mostly foreign ones; 25 pieces found, 13 of them on people who played for Maccabi. Pages open as `ynet.co.il/articles/0,7340,L-<id>,00.html`. There is no index: each piece links to a few others in its side column, and a web search for the series name with a player's surname finds more, so the list may not be complete. A player's own memory of dates and scores is a lead, not a source. Some pages hold only a headline over a video that is gone
- **salnews.com** (basketball news site, 2001–2008): https://web.archive.org/web/2004/http://www.salnews.com/ — about 4,900 archived news pages (`new/news-open.asp?IDNews=N`) and a large forum. A sample of 38 pages spread over the ids: 7 mention Maccabi and 3 are mainly about it, the rest is the NBA, Europe and other Israeli clubs. Not crawled further for that reason, and the forum was not read. Worth a targeted search by id range for one date

**Stats & results:**
- Hebrew Wikipedia (league seasons): https://he.wikipedia.org/wiki/עונת_2002/2003_בליגת_העל_בכדורסל
- Hebrew Wikipedia (state cup): https://he.wikipedia.org/wiki/גביע_המדינה_בכדורסל_2002/2003
- Safsal history archive (hub): https://www.safsal.co.il/history — Israeli basketball history pages (scores cross-verified 100% vs Wikipedia + our data; **venues sometimes wrong**; older `?page_id=` URLs are dead). Key Maccabi-relevant sub-pages:
  - State Cup finals (from 1955/56): https://www.safsal.co.il/h2575
  - Premier League milestones: https://www.safsal.co.il/h2555
  - Israeli teams in European cups (early decades): https://www.safsal.co.il/h2554
  - Season awards 1980–2002 (POY/Coach/Rookie/All-Star): https://www.safsal.co.il/h2552
  - National League champions: https://www.safsal.co.il/h2580
  - National League historic records: https://www.safsal.co.il/h2576
- EuroLeague Official: https://www.euroleaguebasketball.net/en/euroleague/teams/maccabi-rapyd-tel-aviv/tel/ — stats, rosters, results, records
- EuroLeague data API (plain JSON, no Vercel challenge, works for old seasons back to at least `E2003`): `https://api-live.euroleague.net/v2/competitions/E/seasons/E<start-year>/games/<gameCode>` gives `localDate` (tip-off in local time), `audience`, `referee1..3` (1 = main) and quarter partials; `.../v3/competitions/E/seasons/E<start-year>/games/<gameCode>/stats` gives the full box score per player. The `gameCode` is the number at the end of the game-center URL (e.g. the 2004 final is `E2003/220`). The old `live.euroleague.net/api/Boxscore` returns an empty body for old seasons.
- basket.co.il (Israeli Basketball Association): https://basket.co.il/team.asp?TeamId=1096&lang=en — official league stats per season (~2000-01+). The team page's games table lists the league and the Winner Cup (`גביע ווינר סל`, the league cup) but **never the State Cup**. Decode pages as UTF-8 yourself (`resp.content.decode("utf-8")`); `requests` guesses Latin-1 and the Hebrew comes out as mojibake.
- ibasketball.co.il (IBBA, the association's WordPress/SportsPress site): https://ibasketball.co.il/ — **the State Cup source from 2022/23**: each game has a match page with quarter scores (`table.sp-event-results`) and both full box scores (`table.sp-event-performance`), and links its league (`/league/<year>-900-גביע-המדינה-לגברים/`, year = season start). The site has no match pages for the 2020/21 and 2021/22 State Cups; for those, the association's own game reports (`/news/YYYY/MM/...`) give the score, half-time and scorers.
  - Finding a past game is not obvious: `wp-json/sportspress/v2/events` lists only the current season (its league/season/team filters return nothing for older ones), league pages and their RSS feeds list teams rather than games, and the `sp_event` sitemaps hold number-only URLs. What works: `wp-json/wp/v2/search?search=<text>&subtype=sp_event` reaches every season and returns post ids, then `wp-json/sportspress/v2/events/<post id>` gives the event's `leagues`, so keep the ones in a State Cup league. Event titles carry the team's current name, so search the senior team by its sponsor text (`פלייטיקה`, `Rapyd`); plain "מכבי תל אביב" matches thousands of youth games. A match's post id differs from the number in its URL.
  - State Cup league ids (`sp_league`): 2017→17426, 2018→17425, 2019→17421, 2020→14454, 2021→18037, 2022→18501, 2023→18905, 2024→19224, 2025→119809, 2026→120223.
  - Reports and previews (`wp-json/wp/v2/posts?search=גביע המדינה&after=…&before=…`) give dates, halls and the draw. A preview's referees are the planned ones, not proof of who officiated.
- linguasport (Wayback only; the bare domain is now a gambling spam site, never link it): every European club game with scores, half-time scores, round dates and footnotes (neutral venues, forfeits, replays, played-on dates). Covers Maccabi's Champions Cup / EuroLeague seasons 1958–2022/23, the Cup Winners' Cup (1966/67, 1969/70) and the Korać Cup (1993/94). The only 2023/24 capture is from September 2023, before the season, so it has no games. Finals overview: https://web.archive.org/web/20160519102508/http://linguasport.com/baloncesto/internacional/clubes/c1/palmares.htm ; season example: https://web.archive.org/web/20220123223023/http://www.linguasport.com:80/baloncesto/internacional/clubes/c1/C1_81.htm
  - Folders: `c1/C1_YY.htm` Champions Cup / European League / FIBA EuroLeague / SuproLeague (to 2000/01), `c2/C2_YY.htm` Cup Winners' Cup, `c3/C3_YY.htm` Korać, `EL/EL_YY.htm` EuroLeague from 2000/01 (`YY` = ending year; English Wikipedia does not link these, so find them through CDX). Find a working snapshot with the CDX API (`web.archive.org/cdx/search/cdx?url=...&filter=statuscode:200&output=json`), and fetch it before linking.
  - Scores are home team first: in `A - B | s1 | s2`, s1 was played at A. Checked against Yedioth scans in October 2026 (card #597), it was right in all 12 games where it disagreed with the wiki.
  - Every European game page 1958–2000/01 links its season's page in the first free article slot (`כתבה2` on most, `כתבה1` where that was empty). The 561 EuroLeague game pages 2001/02–2022/23 got theirs in October 2026 too (card #597), as a new `כתבהN` line after the last used one; the game template renders `כתבה1`–`כתבה10`.
  - Reading the `EL_YY.htm` pages (Word tables, flatten `<tr>` → cells): a round header `Competition Day N (date) / Competition Day M (date)` gives the dates of the two legs, and from 2016/17 a row holds two different games side by side (`A - B | score | C - D | score`), one per header date. A `(*)` on a score means played a day before (or after — read the section's note row, which may start with `NOTE :` rather than `*`) the header date. In "best of N" playoff rows the cell background colour marks the home court (`same color means same home court`); the first cell's colour is the first-named team's home. Playoff and semi-final rows start with a seed prefix (`4-5 (4):`, `2-3 :`) that looks like a score, so recognise team cells before score cells. `FINAL STAGE (city)` sections are neutral venues; the final's teams and score sit on two rows after a `VENUE: … DATE: …` row. Lettered footnotes carry postponements ("played on", "suspended") and overtimes. Compared in October 2026 against all 561 wiki EuroLeague games: one score disagreement (17-02-2011 at Olimpija: linguasport 83-65, but the wiki's 83-62 is confirmed quarter by quarter by the EuroLeague API, game `E2010/147`), the rest matched once postponements were accounted for (linguasport lists a postponed game under its original date with a footnote). The 2002 Ülker forfeit, then 20-0 on the wiki, was set to linguasport's official 2:0.
- FIBA history archive: https://www.fiba.basketball/en/history — FIBA's own record of every European club game it ran, one page per game, e.g. https://www.fiba.basketball/en/history/112-fiba-mens-european-club-competitions-tier-1/8938/games/68294 (Maccabi - Aris, 29-11-1979). Official, but below the press and below linguasport: checked in December 2026, every one of its 8 score or date disagreements with the wiki in 1978–1990 was a FIBA typo (linguasport agreed with the wiki each time).
  - Hubs (`/en/history/<id>-<slug>`, each lists its editions by season): `112-fiba-mens-european-club-competitions-tier-1` (Champions Cup / European League / FIBA EuroLeague / SuproLeague, 1958–2001), `212-fiba-mens-european-club-competitions-tier-2` (Cup Winners' Cup / Saporta), `164-eurocup-challenge` (holds the Korać Cup too), `215-fiba-intercontinental-cup`, and for women `211-fiba-womens-european-club-competitions-tier-1` (Champions Cup) and `165-fiba-womens-european-club-competitions-tier-2` (Ronchetti Cup). An edition is `/<hub>/<competitionId>`; its `/games` tab lists every game of the edition. `season` is the ending year (1980 = 1979/80).
  - No API is needed: the pages are Next.js App Router pages and carry their data in the `self.__next_f.push` script chunks (decode each as a JSON string and concatenate). One `/games` page holds every game object of the edition: date, both teams with `organisationId`, score, round, group, venue, host city, spectators. Maccabi Tel Aviv is `organisationId` 228 (its `teamId` changes every season); the women's team is 9340. Each game page adds referees with nationality, commissioners, spectators and both rosters (name, birth date, shirt number, height) from 1991/92; before that these are empty. Box scores and quarter scores (`gameDetails` in the page) exist only for a handful of games: five of Maccabi's SuproLeague 2000/01 games and the 2014 Intercontinental Cup.
  - Traps: the venue field is team A's home arena, not where the game was played (the 1980 Berlin final shows as Yad Eliyahu, 1958 games show arenas built years later, games moved to Belgium show the nominal host's city). Forfeits are dated `0001-01-01` and scored 20-0, where linguasport and the wiki use 2-0 / 2-1. Some editions are placeholders with no teams or dates (all of 1958/59, and the 1977 final). Rosters are one end-of-season list per edition: players who left mid-season are missing, and FIBA uses legal names (`Alfonso Johnson` = Buck Johnson). Opponent names can be wrong too: FIBA has "Balkan Botevgrad" for the 1967 Cup Winners' Cup semi-final, where the press says Botev Burgas.
  - robots.txt allows `/en/history`. Every page preloads Google reCAPTCHA, so a scraper that stops on the word "captcha" stops on every page; check the `<title>` instead. At one request every 2–4 s there was no 403 or 429, only two passing errors (a 500 and a DNS failure) that a retry cleared. A headless-Chrome screenshot of a game page is refused ("The request is blocked."), so save the raw HTML while crawling and render the saved copy offline for proof images. The old fibaeurope.com game links that many wiki pages carry answer 403.

**Rosters & players:**
- Kadorsela dictionary: http://www.cadursela.co.il/Dictionary.asp
- maccabifans.co.il (הלב הצהוב, the basketball fan club, 2003–2013, Wayback): player cards with birth date, height and one shirt number per card (the one worn when it was written) for players of every era, youth roster, game photo albums and videos; see cross-sport section
- maccabi.co.il, the club's official site: a page for every game from 1953 with quarters and box score, plus player cards and reports. See the cross-sport section for the live site, its sitemaps and traps, and the old ASP site on Wayback (game reports with referees and crowd). The old roster and video-archive links (`data.asp?id=153`, `archive.asp?cType=5`) no longer work on the live site; reach them through Wayback.
- Wikipedia Past Rosters: https://en.wikipedia.org/wiki/Maccabi_Tel_Aviv_B.C._past_rosters

**Video:**
- Maccabi Tel Aviv Basketball official YouTube: https://www.youtube.com/channel/UCqxNoI856R_vgs7aQolQhlg — ~6,000 videos in a `Season YYYY/YY` playlist per season, 1979/80 to now, plus dedicated `Games Highlights` / `Full Games` playlists from 2013/14. Titles carry the two teams and the final score but no date. **Hebrew titles read right to left** (the first team named takes the second number); English titles read in order, and the channel publishes both orders for the same game. Pre-2010 uploads use `<competition> <year>, <stage>, <teams> <score>` with no keyword at all. `תרכיז` / "Condensed Game" is a 15-minute condensed replay, distinct from a 3-minute `תקציר`.
- EuroLeague official YouTube: https://www.youtube.com/@EuroLeague — per-round highlights titled `Maccabi - <opponent> | R24 BASKETBALL HIGHLIGHTS 2025-26`, which match games via the `Leg` column (`מחזור 24`), plus `EUROLEAGUE CLASSIC GAMES` full replays. One channel-search request returns every video mentioning Maccabi.
- oren211180 YouTube: https://www.youtube.com/@oren211180 (`UCELBvjBJUq3utCLzDXUoyQA`) — about 1,000 videos from Israeli TV broadcasts, mostly Maccabi basketball 1967–2005: full European Cup / Euroleague games, cup finals, playoff series, and league games from the 1980s–90s. It also has exhibition games and preseason tournaments the wiki has no page for. Uploads from 2025 on follow one format: `<competition> <season> <stage>: <home> - <away> <score>`. **The Hebrew score reads right to left**, as on the club channel, so the first team named takes the second number. The description starts with an English line whose score reads in order, then `<venue>, D/M/YY` and the scorers. That date is the strongest match key, but in the early-1980s finals it is often a few days away from the date on the game page, then the stage in the title or description decides (rules in `.claude/basketball_videos.md`, "Deciding a match the matcher calls uncertain"). Older uploads are short clips with free-form titles (`מכבי ת"א-בני השרון 92:94 בהרצליה, 2007`) and name the home team in no fixed order. The same game is sometimes uploaded twice, once as an old clip and once as a new full broadcast. Also has player features, news items and national-team games, which are not Maccabi game videos.
- The club and EuroLeague channels are matched to game pages automatically by `basketball/videosbot_basketball.py`; see `.claude/basketball_videos.md`.

**Songs:**
- Old songs, Gate 11 forum (Wayback): https://web.archive.org/web/20151129024227/https://www.gate11.co.il/forum/index.php?showtopic=11217

**Photos, posters & tickets:**
- Tickets vs Maccabi Haifa, 1990s (archive.org item): https://archive.org/details/11-ISRAEL-MACCABI-HAIFA-BASKETBALL-TICKETS-STUBS-PC-80-90s-HAPOEL-TEL-AVIV-moka18
- Programmes and tickets in the `historicalbasketballguides` collection: https://archive.org/details/historicalbasketballguides?query=maccabi — about 34 programmes, 1988–2004
- Facebook group "Collector's Basketball Tickets": https://www.facebook.com/groups/139896060057554 — tickets of European basketball, Maccabi's away games among them. Read back to its first post in December 2026; look only at newer posts. See "Facebook groups of collectors" above

**Books:**
- "The Israeli Basketball Book" by Eliyahu Shochat: https://www.yumpu.com/ar/document/read/61848121/-

## Volleyball

**Stats & results:**
- IVA Premier League (from 2010/11 only): https://iva-web.dataproject.com/History.aspx?ID=29
  — English-only. Each match's `MatchStatistics.aspx?mID=` page is the official box score:
  set scores, referees (first listed = `שופט ראשי`), coaches, sometimes spectators, and per
  player number, points (`PointsTot` = aces + spikes + blocks) and who took the court. Some
  matches never get a box score (header and sets only). The game uploader reads it
  (`volleyball/iva_dataproject.py`); `learn_iva_names.py` maps its names to the wiki's Hebrew.
  Measured 2026-12-02 against 7 hand-filled 2026/27 pages: sets, coaches and referees matched
  every time; hand-typed points and `לא-שיחק` often did not (Eilaboun game: Costa 8 on the
  wiki vs 18 = 1 ace + 17 spikes on IVA).
- Walla Sports Volleyball archive (from ~2006): https://sports.walla.co.il/archive/191?year=2006&month=3

**Players & video:**
- Volleybox players: https://volleybox.net/maccabi-tel-aviv-t1631/players
- Volleybox videos: https://volleybox.net/maccabi-tel-aviv-t1631/movies
- Maccabi TLV VC Official YouTube: https://www.youtube.com/@maccabitelavivvc
- Israel Volleyball Association YouTube: https://www.youtube.com/@israelvolleyballassociation — full match broadcasts
- CEV (European Volleyball) YouTube: https://www.youtube.com/@CEVolleyball — Champions League highlights
- Josh Ayzenberg (Maccabi player) YouTube: https://www.youtube.com/@joshayzenberg2259
- Eliezer Kagan YouTube: https://www.youtube.com/@lotemk/videos

**History:**
- Wincol PDF (pre-establishment): https://www.wincol.ac.il/wincol.ac.il/originals/netunim-caduraf.pdf
- Facebook group "כדורעף ושאר סיפורים": https://www.facebook.com/groups/254545287973398

## Handball

Few dedicated sources.
- Fan songs, 12p forum 2009/10: https://forum.12p.co.il/index.php?app=forums&module=forums&controller=topic&id=107974
- Fan songs, 12p forum 2010/11: https://forum.12p.co.il/index.php?app=forums&module=forums&controller=topic&id=126273
- Handball association roster page (2025/26, with a few earlier seasons): https://handballisr.co.il/team.asp?TId=5&cYear=2026

For older rosters/players, check the cross-sport old sites on the Wayback Machine; maccabifans.co.il is basketball only and maccabita.co.il football only.

## Key coverage gaps

- **Handball**: no stats or video; rosters only for recent seasons
- **Volleyball 1960s–2010**: IVA starts at 2010/11, Wincol PDF covers pre-establishment — middle decades undocumented
- **Football pre-1950s**: RSSSF has tables but no lineups/match details; JPress is the best bet. The old football.org.il history articles (Football section) give some line-ups, goal minutes and crowds, as leads below the press
- **Basketball video pre-1980**: the club's channel starts at 1979/80, so the 1950s-1970s have no known video source. Later decades are covered — see the Basketball **Video** section above.
