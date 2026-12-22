---
name: add-source
description: Use when told to crawl, scan or mine a site, archive, database or book for MaccabiPedia ("here is a new site, crawl it"), or to finish or re-check a crawl's findings before the owner sees them. You write only the fetcher and parser; the shared scripts compare with the wiki, open every source as a reader would, count the items and make the cards. Not for uploading newspaper clips or videos (their own skills).
---

# Add a source

You write one thing: the code that reads this site. Everything after the parsing is
`packages/maccabipediabot/src/maccabipediabot/maintenance/sources/`. If a step below does not
fit your source, change the shared code in a PR; do not write a private copy of it.

What may be written to the wiki, and who checks it: `CLAUDE.md` section 0. This skill adds no
approval of its own.

## 1. Before crawling

- Grep `.claude/maccabipedia_research_sources.md` for the site. It may be crawled already, and
  its entry says how and with what traps.
- Get the number of items first (a sitemap, an index, the archive's CDX list). Without it nobody
  can say what was missed.
- Read five items of each kind by eye, then write the parser.

## 2. Crawl

- Work in a folder that outlives the session, not in `/tmp`.
- Report through `findings.Crawl` (its docstring is the manual): every item ends as `covered` or
  `skipped` with a reason, `finish()` raises when some are unaccounted for, and a second run
  carries on where the first stopped. `progress.json` there is the heartbeat.
- `findings.KINDS` is the format. Another site worth crawling is a `new_source` finding. Write
  a score with Maccabi's points first, a value as the page words it, and list a gallery's photo addresses in `images`.
- web.archive.org: call `wayback_gate.wait_turn()` before each request and `note_refusal()`
  after a refusal, with no sleeps of your own. Other sites: one request a second or slower.
- A 403 or a captcha: stop and ask the owner. Never work around it.

## 3. Check

```
uv run python -m maccabipediabot.maintenance.sources.check <folder> --wiki-only
uv run python -m maccabipediabot.maintenance.sources.check <folder>
```

The first is quick: run it on the first fifty findings. Many rows that "say the wiki has
nothing where it has something" mean your own lookup is broken; fix that before crawling on.
The second opens the sources. Exit 1 means something is unaccounted for: fix it, do not report
around it.

Then, by outcome in `checked.jsonl`:
- **needs press**: look the game up in the newspapers and the other sources
  (`CLAUDE.md` section 0.2, point 4) and write what they say in `press.json`, with the clip (the script's docstring has the form).
  Run the check again. A row the press cannot settle stays here and gets no card.
- **NOT CHECKED**: settle it by eye, or hand it over under those words.
- **drop**: read a few of each kind by eye, then say how many.
- **decide**: what goes on.

The script cannot tell whether an article is worth linking, or belongs on this page and not on
the season's. Read the pieces, and see the articles rules in `.claude/data_rulings.md`.

## 4. Review, then hand over

- `wiki-reviewer` on the rows, as `CLAUDE.md` section 0.3 says. Fix the kind of row it rejects,
  not only the row.
- Rows the table in section 0.1 lets you apply: apply them (step 5).
- Rows for the owner: a few go in the chat. Many go on the decisions page:
  `uv run python -m maccabipediabot.maintenance.sources.cards <folder>` writes one card per wiki
  page. Put `cards/img/` in the page's files, then each
  `cards/decisions/<id>.json` in its database as
  `decisions/<id>`.
- Say the totals line of the check in the hand-over, and who reviewed what.

## 5. Apply

- Save the page's `answers` to a file and run `cards <folder> --answers <file>`. It writes
  `approved.jsonl` with the approved rows only, and lists the ones that need another tool
  (a new game page: `.claude/adding_a_game.md`).
- `uv run python -m maccabipediabot.maintenance.wiki_apply <folder>/approved.jsonl` is a dry run;
  its docstring has the rest. It runs `verify_page` after each save.
- Upload a row's clip with its edit (`upload-newspaper` skill).

## 6. Register the source

Add it to `.claude/maccabipedia_research_sources.md` (what it holds, its address patterns, its
traps, where it is wrong) and to the wiki page `מקורות שימושיים`, then run
`uv run python .claude/scripts/research_sources_sync.py`.
