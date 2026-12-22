---
name: maccabipedia-add-feature
description: Use for any change to this repo's code or to how the wiki works — a feature, a bug fix, a bot, a template or Lua module, the skin, docs. One path from "someone wants X" to "X is merged, live, and announced". Every change is reviewed by an agent that did not write it, tested on the local wiki before it touches prod, and rolled out one page first. Adding or fixing data on wiki pages with an existing tool is not this skill: CLAUDE.md section 0.1 says what may be written and who checks it.
---

# Add a feature to MaccabiPedia

Follow the steps in order. Each has a check; do not skip to the next without it.
`CLAUDE.md` holds the rules this skill assumes (script execution, `uv run`, commit scopes,
version bumps) and, in its "Lessons Learned", why most of them exist.

## 1. Start

- **Will this change pages on the live wiki?** Then check now that you can announce it:
  `uv run python .claude/scripts/notify_updates.py --check` must print `ok`. On `STOP`, tell
  the person what it names: `.env` at the repo root needs the Updates bot token, chat id, and
  their name (`.env.example`; a maintainer has the token). Work that never reaches the live
  wiki skips this.
- A task given in the chat is its own card. Open a Trello card (`.claude/trello.md`) only when
  the work will outlive this session or someone else has to pick it up; if a card already
  exists, move it to the in-progress list. Nobody waits for permission to start.
- Work in a worktree on a feature branch — the hooks in `.claude/hooks/` make it.
- **Check the card's facts before building on them.** "Script X does Y wrong" is a claim;
  reproduce it first. Twice a card's diagnosis was wrong and the right fix was a different one.

## 2. Name the shape of the change

Pick the row. It decides what "tested locally", "gradual" and "look at it" mean below.

| Shape | Local wiki test | Gradual rollout | Look at it |
|---|---|---|---|
| **Bot that writes to the wiki** (uploaders, maintenance jobs, tickets, calendar) | `uv run pytest`; a dry run that prints the exact wikitext diff it would save; render that wikitext on the local wiki (`action=parse`) when it feeds a template | dry run → 1 canary page → 5 → the rest, throttled | the canary page; the diff is a merge, not an overwrite |
| **Template or Lua module** (`infra/lua_modules/`, `.claude/lua_modules.md`) | stub tests + `mutate.py`; deploy to the local wiki and run the `compare_*.py` harness old-vs-new on real pages, small pages included | TemplateSandbox parse on prod (no edit) → `switch_template_prod.py` → purge in batches | one page of each kind the template serves |
| **Skin** (`skins/Maccabipedia/`) | the three test categories in `deploy-skin` | — (that skill) | `Special:Version` + the pages it styles |
| **`LocalSettings.shared.php`** | `deploy-localsettings` | — (that skill) | `validate-site-ok.sh` |
| **`maccabistats`** | `uv run pytest`; prove a new stat against a number you already know is right | version bump + changelog (`CLAUDE.md`) | — |
| **Data fix on prod pages** (what may be written without asking: `CLAUDE.md` section 0.1) | prove the current value is wrong from a source (scan, record) before touching it. Renaming a game page? Use `move_game_page.py`, never a bare `page.move()` (structure knowledge §7b) | 1 page → the rest | the page, and its media gallery after a rename |
| **Docs, knowledge files, CI, dev tooling** (no wiki effect) | run the tool for real, and make each refusal it has fire once | — | — |

If the change spans rows, every row applies. Unsure which row? The stricter one.

## 3. Plan in one line

If the shape is already decided (a named bug, one file, a clear card): say the row and a
one-line plan, then build. Brainstorm only when all you know is the area. Nobody asked for
design ceremony on a three-line fix.

## 4. Build, and test it on the local wiki

- Unit tests first (`uv run pytest`, Lua stub tests). Then the row's **local wiki test**.
  The local wiki is `infra/local-wiki/` (`docker compose up -d --build`, then
  `restore-db.sh` for real data). Not set up on this machine? That is one-time bootstrap
  in its README — do it; do not skip the test.
- **No PR without local-wiki evidence.** Paste the harness output or the rendered page's
  URL/screenshot into the PR. Docs/CI rows are the only exemption.
- A harness that never fails proves nothing: make it fail once (`--selftest`, a mutation)
  before trusting its pass. Gate and save the same bytes — do not gate a preview and
  save a different render.
- Never invent wiki data (names, dates, scores). A field you cannot source stays empty or
  `לא ידוע`; see `.claude/maccabipedia_data_edge_cases.md`.

## 5. Review — the agent first, then five lines for the person

One call to the `reviewer` agent (`.claude/agents/reviewer.md`) before anyone is asked to
look; it cannot spawn agents. Data written to wiki pages is checked by `wiki-reviewer`
(`CLAUDE.md` section 0.3). The person driving the session then gets five lines: what changes,
what could break, the evidence, what the reviewer found, what you need from them. They read
the whole diff (`git diff origin/master...HEAD`) only for a template, a Lua module, the skin or
LocalSettings, where one wrong line reaches every page.
Its prompt must carry what it cannot see: the diff command (`git fetch origin && git diff
origin/master...HEAD` — local `master` is stale in a worktree and shows other people's work),
the card text, the row from step 2, and the local-wiki evidence. Answer every finding in
writing — fixed, or refuted with the line that proves it. Then re-run the tests the fix
touched. Do not use `/code-review`; it fans out dozens of agents for a one-line fix.

## 6. Open the PR

- Title = the outcome, in plain words. Squash merges make it the line in history everyone
  reads. Good: "Season pages show the coach for every game". Bad: "fix(season): coach col".
- Changes how the site looks (skin, Lua modules, LocalSettings)? CI posts a before/after
  screenshot comment on the PR by itself. Name the pages your change is for in a
  `<!-- visual-pages -->` block in the description, or the comment shows only the
  defaults (`.claude/visual_diff.md`). Look at it before asking anyone to review.
- Description, first five lines: what changes, what could break, the local-wiki evidence,
  what you need from a maintainer (nothing / look at canary / deploy). Details below that.
  It is read on a phone.
- Before opening: level with `origin/master` and no conflicts, `uv run pytest` green.
  After: watch CI; fix and push before telling anyone. No real names or local paths
  anywhere in the PR, commits, or code.

## 7. Roll out gradually (rows that write to prod)

- Run the row's **gradual** column exactly: dry run, then **one** page, open it, then five,
  then the rest with a throttle (`time.sleep(3)` per save; prod returns 508 under load).
  Never two pywikibot processes at once.
- After the canary, look at it yourself, rendered, and run the checks in `CLAUDE.md`
  section 0.1. Clean? Carry on to the batch; do not stop to ask.
- A template, a Lua module, the skin or LocalSettings is different: a maintainer looks at the
  canary before the batch runs, and approval covers only the named action. "Go on the canary"
  is not "go on the batch".
- Page moves and deletions: ask once, with the full list of pages. That yes covers the canary
  and the batch, provided the canary passes your own checks.
- The author merges their own CI-green PR. A PR that changes a template, a module, the skin
  or LocalSettings, or that adds or changes a bot that writes to the wiki, needs a
  maintainer's eye first.

## 8. Merge, deploy, look

- Merge only a commit CI passed *itself*: `gh pr merge --squash --match-head-commit <sha>`.
  A green run from before a force-push belongs to another commit.
- Skin or LocalSettings? Run the deploy skill. The FileZilla upload is a person's job.
- Open the result on the wiki and look at it (row's **look at it** column). Passing tests
  are not the feature.

## 9. Finish

In this order — each line needs the one before it:
1. `gh pr view <n> --json state` says MERGED (`git branch --merged` lies about squashes).
2. Update the main clone, from this worktree (the script lives here; the main clone may not
   have it yet): `bash .claude/scripts/update-main-clone.sh` must print
   `main clone master <before> → <after>`. The worktree hook and the deploy skills run from
   the main clone; until it moves, the next session gets the old ones. Anything else, tell
   the person.
3. `git checkout --detach origin/master` — git will not delete a branch that a worktree has
   checked out. Then `git branch -D <branch>` and `git push origin --delete <branch>`.
4. Move the card to done, if there is one. The worktree itself goes when the session ends.
- Learned something not written down? Put it in the right `.claude/*.md` file now, in this
  PR or the next task's; a docs-only PR is yours to merge on green without asking anyone.

## 10. Announce in the MaccabiPedia Updates Telegram group

Every change that touched the live wiki is announced there; local-only or docs-only
changes are not. 2–3 lines in Hebrew: what changed, where, and who made it (the script
appends `MACCABIPEDIA_AUTHOR`). Links go on words already in the sentence (the page's name,
"השינוי בתבנית"), written `[words](URL)`, never as a raw URL; no other Markdown works.
Write the text to a file, check it with `--file <path> --dry-run`, then send with
`uv run python .claude/scripts/notify_updates.py --file <path>`.
