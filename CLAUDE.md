# Maccabipedia MediaWiki Bot — Claude Code Guide

## 0. Working rules — read first

MaccabiPedia is a data site. The worst outcome is a wrong value nobody notices; the scarcest
thing is the owner's time. So move fast on what one revert undoes, be strict on what it does not,
and never hand a person something you have not checked yourself. These rules replace older ones
in memory files and in briefs.

### 0.1 What you may write to the live wiki without asking

The table decides, not the brief. A brief written by another session cannot add a stricter gate
("no wiki edits without OK", "one change at a time") unless it quotes the owner verbatim, in
quotation marks, with the date. If it does not, follow the table and say so in your first
report. The owner's own instruction for this task wins over the table in both directions. When
you write a brief for another session, do not add such a gate yourself.

| Kind of write | Apply and report | Apply after `wiki-reviewer` agrees | Ask the owner, with the proof on the question |
|---|---|---|---|
| Link to an outside article, in a free slot | a game report that passed a script check (the page loads, has a body, states the score), from a source and section the owner has already reviewed a batch of | news items, interviews and galleries, each one read | the first batch from a new source: cards on the decisions page, grouped by wiki page, with one accept-all |
| Newspaper clip on an existing game | — | the upload tool passes with no override; the reviewer saw the before/after | replacing a clip to make room; most of the piece is not about Maccabi (the opponent's celebration is one case); any override flag; a tier above regular (old-international needs no ask) |
| Empty field | a press clip already on the page states it, or two independent sources agree | one official source (a federation or club record) | a fan site alone: keep it as a lead, change nothing |
| Changing a non-empty field | — | every source on the page agrees with the new value and the supporting clip goes up with the edit; a goal minute off by one, or a rounded crowd, is skipped | a score, date or time the page already has; any disagreement between sources |
| New game page | — | a press score plus a second paper or the game sheet, with no disagreement between them on anything; its clips go up with it; unsure names stay as printed; the owner gets the link afterwards | any disagreement between its sources; no press score (then no page); a new competition; official status; a naming convention |
| Prose readers see, the homepage, photos of people to identify; page moves, deletions, templates, modules, skin, LocalSettings, Cargo recreate | — | — | always; the second group follows the `maccabipedia-add-feature` skill |

Rules that hold in every column:
- "Independent" means two sources that did not copy each other. Two sites that republish one
  feed count as one.
- Every write goes through a script with a dry run, never by hand in the browser and never
  through the raw `create_page` / `edit_page` / `upload_file` tools when a repo tool covers it.
  No repo tool for it? A one-off script in `.claude/tmp/` with a dry run and a log needs no PR.
  A repo tool that refuses is a finding to report, not something to route around.
- An edit and its evidence go up together or not at all.
- After each save, check the page: `uv run python -m maccabipediabot.maintenance.verify_page
  "<title>"` (no error text, images load at the size the page uses, no new red link), or
  `--hours N` for everything the bot edited. Exit 1 means fix it before the next save.
  `upload_newspaper` and `wiki_apply` already end with it.
- Several field edits go through `python -m maccabipediabot.maintenance.wiki_apply`, from a list
  that names each row's evidence. Its log is the log below, and `--revert <log>` undoes the batch.
- Keep a log of what you changed (page, field, old value, new value, source), so a batch can
  be reverted and reported.
- Unsure which row? The stricter one. The owner's standing rulings on data are in
  `.claude/data_rulings.md`; read it before proposing or applying a data change.

### 0.2 "Verified" means all of this

A finding, a proposal or a finished page is verified only when:
1. **The source was opened the way a reader would open it.** The link resolves, the image
   renders, the text says what you claim.
2. **The wiki's current value was read live**, from the page or Cargo (unescape `&quot;`), and
   not taken from a crawl's notes.
3. **The sources already on the page were read first** (its clips, its video, its links). A
   question they answer is not a question for a person.
4. **Every kind of source we hold for that sport and year was tried**, not only the one that
   raised the question: the press for that date on the Drive (`.claude/newspaper_archives.md`,
   with its search script), the books and the other Drive folders
   (`.claude/drive_research_sources.md`), the outside sites
   (`.claude/maccabipedia_research_sources.md`), and the game's video when the page has one
   (`.claude/game_video_check.md`).
   The row names each one tried and what it said, "nothing there" included. A source that
   turns up something new is searched again for more of the same. This point is for a value
   (a score, date, time, name, crowd), a new game page and anything that goes to the owner; a
   link in a free slot needs points 1 to 3 only.
5. **The job's totals are stated**: how many items exist, how many you covered, how many you
   skipped and why.

Anything that missed one of these is labelled NOT CHECKED, in those words, on the row itself.

### 0.3 Review happens before a person sees it

Do not wait to be asked for a reviewer.
- A code diff goes to the `reviewer` agent.
- A wiki write in the middle column goes to the `wiki-reviewer` agent, every row, one call per
  twenty rows.
- A report or list of proposals goes to it too: every row when there are fewer than ten,
  otherwise three rows of each kind plus the ones you are least sure of. Fix what it finds,
  then widen the sample once.
- The handoff's first line says who reviewed and what they found. A subagent that cannot call
  the reviewer returns its rows marked NOT REVIEWED to its caller.

### 0.4 Messages

- If it is not the person's move, send nothing, or one line.
- If it is their move, open with the answer or the question, in three lines at most. Then
  `Next:` with their items before yours.
- Anything longer is a report page; the chat gets the summary and the link.
- Every wiki page, file and PR you name is a link you opened yourself. Never send a `file://`
  link or a local path.
- A question carries its proof image, what the page's own sources say, and your recommendation.
  One question per message, asked so that "yes" is a complete answer.
- Reports and pages use Maccabi's yellow and blue, never red.
- A job with many items to decide (a crawl, a sweep) puts them on one decisions page. The
  owner's pick on a card approves exactly that card's action: act on it and do not ask again
  in the chat. A job with a few questions asks them in the chat and needs no page.

### 0.5 Where lessons go

A lesson goes into this repo, in the task's own PR: a ruling on data into
`.claude/data_rulings.md`, a rule on how to work into this section, a fact into the matching
`.claude/*.md` file. Never a behaviour rule into auto-memory, where the next session misses it.
Better than a written rule is a check in the tool that makes the mistake impossible.

## 1. Script Execution
- **NEVER use `python3 -c`**, `python -c`, or any inline Python. No exceptions. Not even one-liners.
- **NEVER use multiline bash commands**, heredocs (`<< 'EOF'`), or commands containing `#` comments.
- **Always write scripts and temp data to files**, not inline. Use the Write tool to create the file, then `Bash` to run it. With worktrees, each session has its own working directory so files stay isolated.
- To open files/URLs: `bash .claude/scripts/open-in-browser.sh <url-or-path>`

## 2. Environment
- Running scripts requires `MACCABIPEDIA_UA_SCRIPT` env var — set in `settings.json` env. Pywikibot reads credentials from `user-password.py` directly; never use `source ~/.secrets`.
- **Always use `uv run` instead of running commands directly** — e.g. `uv run python`, `uv run pytest`. This auto-detects the local `.venv` without activation. Works in both the main repo and worktrees.

## 3. Git Workflow
- **Always work on a feature branch.** Nothing is committed directly to `master`; everything goes through a PR.
- **Use worktrees** for feature branches to avoid collisions between parallel sessions. Hooks in `.claude/hooks/` automatically create worktrees at `../maccabipedia_mediawikibot-wt/<name>/` with config and venv.
- Before any `git add`, run `git status` and review every file. Only stage files directly related to the current task.

### Commit Message Format
Commits on a branch use **Conventional Commits** with a scope: `type(scope): description`. A PR's title is different: the outcome in plain words (`maccabipedia-add-feature` step 6), because the squash merge makes it the line on master.

| Scope | Covers |
|---|---|
| `maccabistats` | `packages/maccabistats/` |
| `mcp` | `packages/maccabipedia-mcp/` |
| `football` | `packages/maccabipediabot/src/maccabipediabot/football/` |
| `volleyball` | `packages/maccabipediabot/src/maccabipediabot/volleyball/` |
| `basketball` | `packages/maccabipediabot/src/maccabipediabot/basketball/` |
| `maintenance` | `packages/maccabipediabot/src/maccabipediabot/maintenance/` (videos, papers, etc.) |
| `calendar` | `packages/maccabipediabot/src/maccabipediabot/calendar/` |
| `ci` | `.github/workflows/` |
| `dev` | `pyproject.toml`, `CLAUDE.md`, settings, tooling, and `common/` and `pywikibot_configs/` in the bot package |

Examples: `fix(maintenance): treat HTTP 400 from oEmbed as broken video`, `feat(maccabistats): add best_scorers_in_one_game`

## 4. Lessons Learned

### Always validate API responses before parsing
Cargo Export returns HTML error pages on internal errors — not JSON. Always check `response.status_code == 200` and `'application/json' in response.headers.get('Content-Type', '')` before calling `.json()`. Log the raw response on failure.

### Use football bot as reference template for other sports
When implementing a feature for volleyball/basketball, always inspect the equivalent football implementation first and use it as the reference.

### Hebrew files opened in Windows apps need UTF-8 BOM
Use `utf-8-sig` encoding when writing CSV/TXT/JSON files with Hebrew text that may be opened in Excel or other Windows apps.

### Never use pywikibot's file_page.upload() — use requests directly
Produces malformed HTTP (bad MIME headers, LF-only line endings) → Apache 400. Use `requests.post(..., files=...)` with pywikibot session cookies. Reference: `maintenance/tickets/wiki_tickets.py` → `upload_file()`.

### Finding "who last edited X" — use recentchanges/revisions, not search
`search_pages` ranks by relevance, not recency, so a page from yesterday can be missing from the first page of results even when `total_hits` is much larger than `limit`. For "last edits" / "who fixed this recently", use `site.recentchanges()` or `page.revisions(reverse=True)` (pywikibot) sorted by timestamp instead.

### Where a page's render time goes — read MediaWiki's profile, don't delete pieces
`action=parse&prop=limitreportdata` returns `limitreport-timingprofile`: every template with its
ms, share and call count, summing to 100%. Deleting one call at a time and diffing walltime is
worse twice over — a page varies ±0.05 s between identical renders, so anything under ~0.1 s is
noise, and removing a container (a `#בחר` switch, a section wrapper) removes everything inside it,
so those lines double-count and the list cannot be summed. Profile lines are inclusive of children
too, so read the tree, not the column. The same report carries the walltime, node count and
`expensivefunctioncount`. Scripts: `.claude/tmp/timing_profile.py` pattern.

### Pick perf targets by traffic × render time, not by render time alone
GA4 tells you what readers actually load (Organic Search only — the rest is bots,
`.claude/google_analytics.md`); rendering those exact titles tells you what it costs. Measured
2026-09-22: the most-read pages (songs in the `שיר:` namespace, chant categories, homepage) render
in 0.04–0.65 s and are not worth touching, while `עונות` (1,538 views, 1.44 s) and
`פורטל שחקנים` (3.1 s) are. GA `pageTitle` is not the wiki title — query `pagePath` to get titles
that resolve.

### basket.co.il quotes player nicknames inconsistently across competition types
League game pages render a nicknamed player's box-score name with a doubled apostrophe (`''`), but cup pages (e.g. Israeli Super Cup) use a straight `"`. `_PLAYER_NAME_NORMALIZE` in `basketball/translations.py` needs both quote-style variants per nicknamed player, or a future new page type will upload the raw, unnormalized name again.

## 5. Workflows

### Telling the Updates Group What Changed

Oren follows MaccabiPedia work in the "Maccabipedia Updates" Telegram group; Roee is in it too.
**When you finish work that changed pages on the live wiki (www.maccabipedia.co.il), announce it
there right before `.claude/scripts/finish-session`**, through `.claude/scripts/notify_updates.py` — the
`maccabipedia-add-feature` skill's last step says how. 2–3 lines in Hebrew on what changed, with
links to the pages. Put each link on words already in the sentence, such as the page's name, by
writing `[words](URL)`; never paste a raw URL, which reads badly in the group. That is the only
markup the script knows, and any other Markdown shows raw. It sends at once, so send one message
per thread, once the work is really done.

Send nothing else there, whether a question, a progress note, or work that changed only the local
test wiki or nothing at all, because it reaches a person outside this session. The one other
sender is the daily digest (`maintenance/daily_digest/`): a Claude-written summary of the wiki's
recent changes, new games and merged PRs. One maintainer's personal scheduler runs it every
morning; the schedule is not in this repo, so a clone never posts it on its own. It does not
replace the per-thread note. If the script fails, tell the user and pass on its error as it is.

### Finishing a Session

Every session runs in a named tmux session that outlives the conversation. After a crash the
restore tooling reopens every session that does not say its work is done — including yours, with
nothing left to do.

**When the work is done, run `.claude/scripts/finish-session --why "<what was done, what is left>"`
from the worktree root as your last act** — after you have told the user everything, because it
closes your tab on the spot. The session itself keeps running for a day: still in `list-sessions`,
still on the user's phone, and `new-oracle <name>` brings the tab back at the PC. Off Roee's PC the
wrapper prints one line and exits 0; there is no session tooling, so don't mention it to the user.

Never run it at an ordinary handoff. A session marked finished while work remains is skipped by
the next crash restore, silently, and the user loses the tab. There is no `unfinish` and none is
needed — any later activity in the session clears the marker by itself.

### Any change, start to finish

Use the `maccabipedia-add-feature` skill (`.claude/skills/maccabipedia-add-feature/SKILL.md`)
for every change to code, templates, modules, the skin or docs: shape → local-wiki test →
independent review → PR → gradual rollout → merge on a CI-green commit → look at it → Telegram
update. Adding or fixing data on wiki pages with a tool that already exists needs no PR; section
0.1 governs it, and the Telegram update still applies.

### maccabistats Version Bump (maccabistats PRs only)

Any PR touching `packages/maccabistats/` must also include, before the PR is created:

1. **Version bump** — update `packages/maccabistats/src/maccabistats/version.py`:
   - New feature or fix → increment minor version (`2.X` → `2.X+1`)
   - Small patch → increment patch version (`2.X.Y` → `2.X.Y+1`)
2. **Changelog entry** — prepend a new entry to `packages/maccabistats/CHANGELOG.md` with the new version and a short description
3. **Commit both** on the feature branch (e.g. `bump: maccabistats 2.61`)

### Skin Version Bump (skins/Maccabipedia/ PRs only)

Any PR changing `skins/Maccabipedia/` must bump `"version"` in
`skins/Maccabipedia/skin.json`. The `skin_version_bump` CI check enforces this
on PRs. MediaWiki surfaces the version on `Special:Version`, so the bump is how
the `deploy-skin` skill verifies prod actually received the new skin.

## 6. Context Window Hygiene

Tool results fill the context window, so keep outputs small:

- **Subagent results**: an agent that has the Write tool puts long output in `.claude/tmp/` and returns a summary with the path. `Explore`, `researcher`, `reviewer` and `wiki-reviewer` have no Write tool: ask them for the findings themselves, scoped to what you need, not a "comprehensive" report.
- **Write vs Edit**: never use Write to modify an existing file — Edit sends only the diff. Only use Write for new files, and avoid writing files larger than ~100 lines in one shot; break them up.
- **Bash outputs**: if a script produces more than ~50 lines, redirect verbose output to a temp file and print only the final result.
- **Trello reads vs writes**: writes use the MCP (`add_card`, `add_comment`, `move_card`, …); reads use the `.claude/scripts/trello_*.py` helpers, never the MCP read tools. MCP output can't be redirected to a file, so `get_cards_by_list_id`/`get_card` dump full card JSON (~40K chars) straight into context. The scripts save full JSON to `.claude/tmp/` and print a trimmed view. See `.claude/trello.md`.
- **Knowledge files** (`.claude/*.md`): never Read the whole file. Use Grep to find the relevant section, then Read only those lines.

## 7. Reference Files
- `.claude/maccabipedia_structure_knowledge.md` — Game pages, player pages, templates, Cargo API, (§7b) **renaming a game page: use `move_game_page.py`, never a bare `page.move()`, or its media drop off the gallery**, and (§16) what looks unused but is not: read before any cleanup
- `.claude/tracking_categories.md` — the tracking system under `קטגוריה:קטגוריות תפעוליות`: tracking pages (a query editors read, never transcluded, so "unused" lists show them by mistake) and the error categories templates fill. Read before calling any page or category unused or deleting one
- `.claude/maccabipedia_research_sources.md` — External data sources: rosters, match results, historical records, photos, video. **Starts with tips for searching any source** (search broad and filter by eye, open items instead of trusting titles, proof before a data fix) — read them before any hunt for missing items
- `.claude/skills/upload-newspaper/` (skill; rules in `rules.md`) — uploading newspaper scans in every sport: crop to the Maccabi article (never a whole page), cut along the page's rules, the edge review, the per-game cap, file names for one or several pieces (a Hebrew description, never `(2)`), the tagging template. Read before any newspaper upload
- `.claude/newspaper_archives.md` — Scanned newspapers on the shared Google Drive: which archives exist (Yedioth single pages vs Hadashot HaSport full issues), **saving a downloaded page there (`save_newspaper`, never by hand)**, the text-layer search script (`maintenance/papers/search_newspaper_archive.py`), bulk OCR of the image-only issues to search across months, and how to date a game from the press
- `.claude/drive_research_sources.md` — every other research source on the shared Drive: books, the Football Association photo archive, Pendel, Shem HaMischak, the 12p forum dump, interviews, programmes, memorabilia, compiled game lists and league tables. For each: what it is, years, sports, format, text layer, how to search it
- `.claude/adding_a_game.md` — adding one missing historical game by hand (shared steps + a per-sport table: football / basketball / volleyball): proving it is missing, finding and reading the newspaper scans, resolving names without inventing them, the canary game page, linking newspaper files (the upload rules themselves live in the `upload-newspaper` skill), purge
- `.claude/maccabistats_knowledge.md` — maccabistats Python package API reference
- `.claude/maccabipedia_youtube_channel.md` — MaccabiPedia YouTube channel conventions + Google Drive backup layout (used by `upload_game_video`); putting a game video up (Drive backup, YouTube, playlist, wiki field) → the `upload-game-video` skill
- `.claude/game_video_check.md` — reading a score, a scorer or a minute from a game's video: where to get it (Drive copy first), the ffmpeg commands, what counts as proof, when to answer "cannot check"
- `.claude/basketball_videos.md` — attaching game videos from the club and EuroLeague channels: title traps (Hebrew scores read right to left), the match keys, the slots, and how to run the backfill and the scheduled job
- Prod deploys → the `deploy-skin` and `deploy-localsettings` skills (`.claude/skills/`). Skin = `skins/Maccabipedia/` via snapshot + manual FileZilla upload; LocalSettings = `infra/local-wiki/config/LocalSettings.shared.php` only (never `env.prod.php`). FTP creds in `infra/local-wiki/.env`.
- `.claude/game_and_season_summaries.md` — how humans write `|סיכום משחק=` and `|סיכום העונה=` (the shape of each, score order, links, spelling, voice, sources) plus the owner's own rules. Read before writing any summary
- `.claude/data_rulings.md` — the owner's standing decisions on data: source order, what proof a fix needs, names, official status, what does and does not go on the wiki. Read before proposing or applying a data change; add a ruling the moment it is made
- `.claude/maccabipedia_data_edge_cases.md` — the checklist of data traps, measured: quote rules per column and the four encodings of `"` (PAGENAME, `format=template`, API, Lua), games with no events / no competition row / blank fields, players without numbers or profiles (`לא ידוע`), penalties stored twice, number 0 meaning "unknown", Cargo's silent 100-row limit and other wikitext/Lua mechanics. Read before trusting a query, harness or rewrite
- `.claude/php81_upgrade_checklist.md` — what breaks when the wiki moves from PHP 7.4 to 8.1+ (Cargo starts encoding `'` as `&#039;`, which several templates and Lua modules do not decode), how to test each item on a PHP 8.1 local wiki. Add to it when you find code that depends on PHP 7.4 behaviour
- `.claude/visual_diff.md` — the before/after screenshot comment CI posts on every PR that touches the skin, Lua modules or LocalSettings: which pages (defaults + a `<!-- visual-pages -->` block in the PR description), how changed vs unstable is decided, the `visual-diffs` image branch, running it locally
- `.claude/season_page_tables.md` — the tables on season pages in every sport (league, Euroleague, the football international group table): the one-template-per-season pattern, which slot a table takes (read before adding any league table, on a competition page too), the renderers and their row format, `מיקום ראשון` for a partial table, and the press-table scans that game pages already carry in `|טבלת ליגה=` (a primary source that beats Wikipedia/RSSSF/wildstat)
- `.claude/lua_modules.md` — every wiki Lua module, in `infra/lua_modules/`: why one query per block, the Hebrew-filters/English-code rule, the row-limit and unsupported-filter guards, which Cargo columns keep quote characters, how to run the stub-based Lua tests, and the lessons of rewriting a template chain as a module (production gates via TemplateSandbox with no edit, `mw.ext.cargo.query` vs `#cargo_query`, wikitext semantics to copy, gates that cannot pass vacuously), and the first multi-sport module `SeasonTrophies` and the conventions it sets
- `.claude/season_pages.md` — football season pages: where their render time goes, the one-season-per-era local seed and its traps (stale local templates; local games-list renders hammering production), and the per-change rollout order (games-list icons, מספרים עונתיים, the ticket check, the squad's shirt number, the squad module `Module:FootballSeasonSquad`)
- `.claude/google_analytics.md` — GA4 traffic data: GTag extension on the wiki, the `google-analytics` MCP server (official Google one, `uv tool run` not pipx), service-account credentials in `~/.config/maccabipedia/`, and which of the two GA4 properties to query
- `.claude/trello.md` — Trello convention: reads via `.claude/scripts/trello_*.py` (save full JSON to tmp, print trimmed), writes via the MCP; why; how to find list/board IDs
- `.claude/prod_server.md` — the hosting account behind the wiki: DirectAdmin (cron, no shell) and FTP access, the **250k file (inode) cap** and where the files are, how thumbnails are written (the 2x-only hook, why there is no 404 handler, wait 24h before deleting thumbs), and the cleanup log. Read before deleting anything on the server
- `infra/local-wiki/` boots self-contained: `docker compose up -d --build` renders the skin with no prod fetch. Third-party extensions are SHA-pinned in `infra/local-wiki/extensions.json` and downloaded (HTTPS commit tarballs, no git) into the image at build time (`fetch-extensions.sh`); bump a pin by editing its `ref` and running `uv run python scripts/resolve_extension_pins.py`. Pulling real wiki pages into the local wiki is optional via `uv run python scripts/download_pages_from_prod.py` (HTTP `Special:Export` → `downloaded-pages/` → `seed-content.sh`). A seeded wiki can be snapshotted to / restored from `infra/local-wiki/fixtures/wiki-snapshot.sql.gz` (`scripts/snapshot-db.sh`, `scripts/restore-db.sh`) — that fixture is what lets CI boot a real wiki with real data and run the football-query comparison harnesses on a PR.
