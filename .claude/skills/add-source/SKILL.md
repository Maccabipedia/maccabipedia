---
name: add-source
description: Use when told to crawl, scan or mine a site, archive, database or book for MaccabiPedia ("here is a new site, crawl it"), or to finish or re-check a crawl's findings before the owner sees them. You write only the fetcher and parser; the shared scripts compare with the wiki, open every source as a reader would, count the items and make the cards; then the source itself goes into our two source lists. Not for uploading newspaper clips or videos (their own skills).
---

# Add a source

You write one thing: the code that reads this site. Everything after the parsing is
`packages/maccabipediabot/src/maccabipediabot/maintenance/sources/`. If a step below does not
fit your source, change the shared code in a PR; do not write a private copy of it.

What may be written to the wiki, and who checks it: `CLAUDE.md` section 0. This skill adds no
approval of its own.

A source is added when three things are true: its findings were checked and handed over, the
approved ones are on the wiki, and the source itself is in our two lists (step 6).

**Links to private people's posts, profiles and albums never go in this repo.** It is public: not in a doc, a commit, a
PR or an issue, and no names either. They never go on the wiki (`.claude/data_rulings.md`). Keep them
for research in one private table on the shared Drive, `קישורים פרטיים למחקר.csv`: search for that
file name under `מכביפדיה_ראשי/roee/` in your local Drive sync. Not found? Ask the owner, do not start
a new one. A personal profile is private, also a former player's; a public page made for readers is not.
- **Before crawling a social network, search the table.** The post may be there, with what was checked.
- **Before you finish, add a row for every such post worth coming back to**: the link, what it shows,
  the wiki page it belongs to, and what was checked. Add one row per person read, also when nothing
  was found. Add to this file, do not start another one. Keep
  its encoding (UTF-8 with BOM) and its rows.
- No phone numbers, email addresses or private messages in it.

## 1. Before crawling

- Grep `.claude/maccabipedia_research_sources.md` for the site. It may be crawled already, and
  its entry says how and with what traps.
- Start its entry for step 6 now, and add to it as you learn how the site works.
- Get the number of items first (a sitemap, an index, the archive's CDX list). Without it nobody
  can say what was missed.
- Read five items of each kind by eye, then write the parser.
- Hebrew sites from before about 2005 often store the text backwards (`יבכמ` for מכבי), so a plain search
  for a name finds nothing there. Read every page through `reader_side.text_of(html)`: it notices by itself
  and turns the text. It leaves two kinds as they are: a mostly normal page with a backwards part (a long
  normal menu around the article), and a page of a few words with no telling one. So search for `יבכמ` too.
  Zero hits for "מכבי" on a sports site is a parsing fault until you have looked.

## 2. Crawl

- Work in a folder that outlives the session, not in `/tmp`.
- Report through `findings.Crawl` (its docstring is the manual): every item ends as `covered` or
  `skipped` with a reason, `finish()` raises when some are unaccounted for, and a second run
  carries on where the first stopped. `progress.json` there is the heartbeat.
- **A page, group or person on Facebook, Instagram, X or TikTok is a source of its own**, one item each,
  also when it turned up in a search: the search is not the item. `crawl.covered()` asks how much of its posts, comments,
  albums, photos, videos and links was read (`findings.PARTS`), and the check fails on a part left
  unread with no reason. Findings from it do not finish it: a rich one is read to its end before the
  next search, or goes to a session of its own. Tell the owner the same day, with what is unread.
- **Follow every lead a source gives, and the leads of those** (`CLAUDE.md` section 0.2 point 5). `crawl.covered(item, leads=[...])` refuses an item that does not say them, `leads=[]` when none, and adds each one to the crawl's items; `crawl.open_items()` lists what waits. A reference, a cited source, a name or a date read off a photo,
  a site it links to, a group it was
  shared in, a person who comments "I played there too", a collector, a relative: each becomes an
  item of the same job and is read by the same rules. Stop a branch when its items give nothing on
  Maccabi, and write that down. Search a person in Hebrew and in the Latin spelling, and read the
  comments: former players answer each other. A matching name is a lead, not an identification.
- **A private person is a source too, with limits.** Read their public posts about Maccabi and the
  comments there. No personal albums, friend requests or messages; whether to contact someone is
  the owner's call. Close what you may not read with a reason:
  `"albums": {"read": 0, "of": None, "why": "personal, not read"}`.
  The links go in the private table (top of this skill). A private person is never a `new_source`
  finding, also when an error message offers it: make the person an item. Their post is never an
  `article_link` either: a fact from it is a `field` or a `missing_game`, for the press to confirm.
- `findings.KINDS` is the format. Another site worth crawling is a `new_source` finding. Write
  a score with Maccabi's points first, a value as the page words it, leave
  `wiki_value` out unless you looked at the wiki, and list a gallery's photo addresses in `images`.
- web.archive.org: call `wayback_gate.wait_turn()` before each request and `note_refusal()`
  after a refusal, with no sleeps of your own. Other sites: one request a second or slower.
- A 403 or a captcha: stop and ask the owner. Never work around it.

## 3. Check

```
uv run python -m maccabipediabot.maintenance.sources.check <folder> --wiki-only
uv run python -m maccabipediabot.maintenance.sources.check <folder>
```

**First 10.** On every new site, stop the crawl after about 10 findings, spread over the kinds of
page it has, and run both. Open each of the ten yourself, source and wiki page, **the dropped ones
too**: is the value really there, is the page about this game, is the outcome right? A mistake? Fix the
parser, or the shared code in a PR, start again in a new folder, see that the wrong rows now come
out right, and go on to ten findings you have not read yet: the first ten no longer prove anything.
Run the rest only after ten unread ones with no mistake. The check exits 1 on a part of the crawl,
because the other items are not accounted for yet.

The first command is quick. Many rows that "say the wiki has nothing where it has something" mean
your own lookup is broken; fix that before crawling on. Many values of one field that "differ" mean
the parser reads the wrong thing, such as an older game's score in a preview: read them before you
believe one. The second command opens the sources. On the full run, exit 1 means something is
unaccounted for: fix it, do not report around it.

Then, by outcome in `checked.jsonl`:
- **needs press**: look the game up in the newspapers and the other sources
  (`CLAUDE.md` section 0.2, point 4) and write what they say in `press.json`, with the clip (the script's docstring has the form).
  Run the check again. A row the press cannot settle stays here and gets no card.
- **NOT CHECKED**: settle it by eye, or hand it over under those words.
- **drop**: read a few of each kind by eye, then say how many.
- **decide**: what goes on.

The script cannot tell whether an article is worth linking, or belongs on this page and not on
the season's. A round-up or a history piece can name the opponent, the date and even the score.
Read the pieces, and see the articles rules in `.claude/data_rulings.md`.

## 4. Review, then hand over

- `wiki-reviewer` on the rows, as `CLAUDE.md` section 0.3 says. Fix the kind of row it rejects,
  not only the row.
- Rows the table in section 0.1 lets you apply: apply them (step 5).
- Rows for the owner: a few go in the chat. Many go on the decisions page:
  `uv run python -m maccabipediabot.maintenance.sources.cards <folder>` writes one card per wiki
  page. Put `cards/img/` in the page's files, then each
  `cards/decisions/<id>.json` in its database as
  `decisions/<id>`.
- Say the totals line of the check in the hand-over, its list of sources read only in part, and who
  reviewed what.

## 5. Apply

- Save the page's `answers` to a file and run `cards <folder> --answers <file>`. It writes
  `approved.jsonl` with the approved rows only, and lists the ones that need another tool
  (a new game page: `.claude/adding_a_game.md`).
- `uv run python -m maccabipediabot.maintenance.wiki_apply <folder>/approved.jsonl` is a dry run;
  its docstring has the rest. It runs `verify_page` after each save.
- Upload a row's clip with its edit (`upload-newspaper` skill).
- A field row names its source in `source_url` (the crawled article), `source_file` (a clip) or
  `source_book` (a printed book and its page, with a `book-reference` row that puts it on the page;
  `cards` writes `source_url` on every row, so for a crawled book change that by hand),
  and `wiki_apply` refuses it unless the page shows that source once the batch is saved. For an
  article, add an `article-link` row for the same page and address to `approved.jsonl` when it
  is not in a כתבה slot yet; when the slots are full, the owner's yes goes in `source_off_page`.

## 6. Add the source to our two lists

**Exception: a private person's profile, album or post goes in neither list.** Its row in the private
table (top of this skill) is what finishes the job.

**The job is not done until the source is in both**, also when the crawl found little: "crawled,
nothing on Maccabi before 1990" saves the next session a day. Same for each `new_source` finding
the owner said yes to, even if nobody crawls it yet; say so in its entry.

**In the repo**, `.claude/maccabipedia_research_sources.md`, under its sport (or "Cross-sport
sources"). It is written for the next session that needs a fact, so it can go straight to the right
page. Keep notes while you crawl; the hamaccabi.com and maccabifans.co.il entries are good models.
- **What it is**: name, a link that opens, who made it, the years it really covers, and when the
  domain changed hands, if it did.
- **What it holds, by address**: one line for each kind of page, with its URL pattern, how many
  there are, and which fields it gives (crowd, referee, line-ups, minutes, photos).
- **How to read it**: where the full index is, the encoding, a hidden API, the pace it tolerates.
- **How far to trust it**: press, official record, book or fan site; what you compared it with and
  how often it was wrong, and in which fields.
- **Traps**: what cost you time. Scores written the other way round, ids used twice, photos that
  were never archived.
- **What was done and what is left**: the parts crawled, the totals line, the parts nobody opened.
  Write it so it stays true; the state of a batch still waiting for answers does not belong here.

A trap that would hit any crawl goes in this skill or in the shared code, not in the entry.

**On the wiki**, [מקורות שימושיים](https://www.maccabipedia.co.il/מקורות_שימושיים), in the box of
its sport (כללי / כדורגל / כדורסל / כדורעף / כדוריד) and under the fitting sub-heading. It is
written for readers and editors: one line in Hebrew, saying what they will find there.

```
* [https://web.archive.org/web/2005/http://www.hamaccabi.com/ hamaccabi.com] (2004–2013) - אתר האוהדים "המכבי דוט קום", כדורגל וכדורסל: כ-250 סיקורי משחקים, כרטיסי שחקנים וגלריות
```

- Readers see this text, so show the owner the exact line first (`CLAUDE.md` section 0.1). Ask
  about it together with the cards, not as a separate round.
- `wiki_apply` does not edit this page. Use a one-off script with a dry run that adds only your
  line, then run `verify_page` on the page.

**Then check that the lists match**: `uv run python .claude/scripts/research_sources_sync.py` must
print `in sync`. The repo entry goes in a PR, merged right after the wiki line is up.
