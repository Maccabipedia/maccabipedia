# Tables on season pages (all sports)

Every sport's season page shows its tables the same way: **each table is a template page that
says which season it belongs to**, and the season page shows every table of its season, in a
fixed order. Nothing is computed from games, and nothing about a table is written on the season page.

Live in all three sports since 2026-12-23.

## How to add a table

1. Create a template page named `טבלת <competition> <season>`, with the stage at the end when a
   competition has two tables in one season (`... 1976/77 (בית הגמר)`). **A league table keeps its
   fixed name** (`טבלת ליגת כדורגל <season>`, `טבלת ליגת כדורסל <season>`, `טבלת ליגת כדורעף <season>`),
   whatever the league is called: the bots and `עונות … ללא טבלת ליגה` look for that name.
   Copied last season's page? Change its `עונה`, or the table shows on last season's page.
2. Call the sport's renderer, with these fields first:

```
{{טבלת ליגת כדורגל
|עונה=1947/48
|מפעל=ליגת החירום
|כותרת=טבלת ליגת החירום
|טבלה=...
}}
```

| Field | What it decides |
|---|---|
| `עונה` | the season page that shows the table, spelled as in that page's title |
| `מפעל` | its place on the page, through `תבנית:סדר מפעלים` |
| `כותרת` | the title above it; empty: the competition's name. A league table's is `טבלת הליגה` (volleyball: `טבלת ליגה`) |
| `מספר שלב` | optional: 1, 2, … when two tables of one competition come out in the wrong order (they sort by page name) |

3. A competition that never had a table: add its line to `תבנית:סדר מפעלים`, and to
   `infra/season_pages/wiki_pages/competition_order.wiki`. Its rank is its group in the order
   below, so nobody invents one. The sport is part of the line, because one name can be two
   tiers: `הליגה האירופית` is second tier in football and the champions' competition in basketball.
4. Create the category page `קטגוריה:טבלאות עונת <season> (<sport>)` if the season had no table
   (`season_tables.py categories` does it), or the wiki writes a general one by itself (AutoCreateCategoryPages), with no parent category.
5. Purge the season page.

To take a table off a season page, delete its page or its `עונה`.

- **Only tables of groups or stages Maccabi played in**, and only Maccabi's group. A knockout
  round has no table.
- **A table on a competition's page**: only for a competition of one season (ליגת החירום), by
  calling the same template page there. Never paste rows into an article.
- **A league that was stopped has no champion.** `תבנית:טבלת ליגת כדורגל` colours row 1 as the
  champion; pass `|ללא אלופה=כן` to leave it plain. Football only: the basketball and
  volleyball renderers do not have it.

**The order of the tables is the order of the titles** (the owner, 2026-12-22): the importance
order in `.claude/maccabipedia_structure_knowledge.md` §8b (league, State Cup, league cup, Super
Cup, other domestic cups, Europe by tier, other international), in every sport. A second league in
the same season comes right after the regular league. Two stages of one competition go in the
order they were played. The page's contents list has one line for all of them, "טבלאות דירוג".

**When a field is missing or wrong**, two tracking categories say so: `טבלאות ללא שיוך לעונה`
(no `עונה`; a season with no page, such as a typo `2026-27`; or a season that is not the one in the
page's name, such as a page copied from last year) and
`טבלאות עם מפעל ללא סדר` (the competition is empty or not in the list: shown last).
Expected in the first one: six old football tables with no season page (1932, 1934, 1935, 1936, 1944,
1981/80). A table written before its season page stays there until the table page is saved again.

## How it works

| Page | Role | Source |
|---|---|---|
| `תבנית:סדר מפעלים` | sport and competition → rank | `wiki_pages/competition_order.wiki` |
| `תבנית:שיוך טבלה לעונה` | called by each renderer: puts the table page in its season's category, with rank, stage and page name as the sort key | `wiki_pages/table_assignment.wiki` |
| `תבנית:טבלאות עונה` | called by each season template: lists the category (`#dpl`, by sort key) and builds the section | `wiki_pages/season_tables.wiki` |

- The category is added only in the template namespace, so a page that shows a table does not
  land in it.
- The rank is saved in the sort key: after changing a rank, null-edit that competition's table
  pages, then purge their season pages.
- Why a category and not Cargo: the title is a field on the page, so all that was left to store
  was the order, and that did not justify new Cargo tables (decided with the owner, 2026-12-23).
- Football pages 1928–1945/46 that hold only a comment ("no league this year") are not tables.
  They keep the season out of `עונות כדורגל ללא טבלת ליגה`.

**Changing one of these templates** (`infra/season_pages/season_tables.py`, each write needs the
owner's OK): build the new text, `compare --sport ...` against production, switch with
`switch_template_prod.py`, purge, look at the pages. The tool also fills fields (`plan`, `fill`),
creates the category pages (`categories`) and takes a job back (`undo --log`).

- **`strip` is the last step of the 2026-12 move**: it removes the ignored `טבלה משתנה1..3` from the 31
  basketball season pages. After it, `undo --log <the strip log>` comes before reverting the
  basketball season template, or the tables of 1967/68–2000/01 disappear.
- **A link to the tables** from inside a page is `[[#טבלאות_דירוג|...]]`. The old names (`#טבלת_דירוג`,
  `#טבלת הליגה`) lead nowhere; one season summary had such a link. The wiki's search finds no
  `#...` links, so read the page texts.
- A long batch can lose the bot's login in the middle (`ERROR badtoken`, nothing saved). The tool
  logs in again once and goes on.

## What exists per sport (September 2026)

| Sport | Template per season | Count | Section title |
|---|---|---|---|
| Football | `טבלת ליגת כדורגל <season>` | 100 | טבלת הליגה |
| Football | `טבלת בית בינלאומי כדורגל <season>` | 17 | from the template (see below) |
| Basketball | `טבלת ליגת כדורסל <season>` | 72 | טבלת הליגה |
| Basketball | `טבלת יורוליג <season>` (2016/17→) | 10 | טבלת יורוליג |
| Basketball | `טבלת יורוליג בתים <season>` (2001/02–2015/16) | 15 | טבלת יורוליג (בתים) |
| Basketball | `טבלת יורוליג טופ16 <season>` (2001/02–2014/15) | 14 | טבלת יורוליג (טופ 16) |
| Volleyball | `טבלת ליגת כדורעף <season>` | 43 | טבלת ליגה |
| Basketball | ~40 more European tables, named per competition (see below) | | טבלת דירוג |

Counts are `list=allpages&apnamespace=10&apprefix=`, minus the renderer itself where it
shares the prefix. **Don't count by category**: `קטגוריה:טבלאות ליגת כדורגל` holds 89 of
the 100 football tables (1928, 1929, 1930, 1933, 1936, 1941, 1942, 1943, 1945/46,
2004/05 and 2008/09 are outside it). Note also `טבלת יורוליג` as a prefix returns 39 —
10 of its own, plus בתים and טופ16.

**Three renderers, three different row formats** (rows separated by commas, fields by `^`):

| Renderer | Fields |
|---|---|
| `תבנית:טבלת ליגת כדורגל` | `שם^מש'^נצ'^תיקו^הפ'^שע' זכות^שע' חובה^נק'` (8) |
| `תבנית:טבלת כדורסל` | `שם^מש'^נצ'^הפ'^נק' זכות^נק' חובה^נק'` (7, **no draw column**) |
| `תבנית:טבלת ליגת כדורעף` | `שם^מש'^נצ'^הפ'^נ"ז^נ"ח^מערכות זכות^מערכות חובה^נק'` (9) |

Volleyball's renderer *is* `תבנית:טבלת ליגת כדורעף`, the same page as its per-season
prefix — there is no `תבנית:טבלת כדורעף`. Each renderer documents its own format in
its `<noinclude>`; read that before writing rows.

About 40 older European basketball tables are named by competition: `טבלת גביע אירופה לאלופות
(כדורסל)` (22), `טבלת פיבא יורוליג מוקדמות …` (8), `טבלת הליגה האירופית (כדורסל)` (4),
`טבלת גביע קוראץ' (כדורסל)`, `טבלת סופרוליג בית מוקדם (כדורסל)`. The `פיב"א` spellings are redirects.

## The current-season table bots save only between games (card #608, 2026-10-17)

The `update_league_table_status` workflow (football, volleyball, basketball, EuroLeague) runs
on `0 */8`, but GitHub starts it 2–3 h late, so one run a day lands around 21:00 Israel time,
mid-game. livescore's table is **live**: a game in progress already counts in it at its
current score. A run at 21:08 once saved a basketball game's second-quarter score. The
livescore scripts now skip the save while `games_in_play(stage)` finds a game in play
(`basketball/livescore_table.py`).

- Decide by `Epr`, not `Eps`: 0 = not started, 2 = over. `Eps` is "FT", or "OT" for a game
  *finished* after overtime. A guessed `Eps` list ("AOT") would have frozen the EuroLeague table.
- `Esd` / `Edf` are Israel local time (they match the kickoff hours on game pages).
- The basketball endpoint is a CDN (`prod-cdn-public-api`). At 21:08 it served a second-quarter
  table (about 20:00) for a game whose `Edf` was 21:04, so a snapshot can be an hour stale. The
  guard should still hold, because a stale snapshot's events are just as stale (unverified).
- Volleyball reads the IVA site, not livescore, and has no such guard.

## Football's league table numbers come from football.co.il (card #612, 2026-11-07)

livescore never applies IFA rulings: the 3:0 technical win for Netanya over Hapoel Petah Tikva
(1:1 on the pitch, ruled 28.10.2026) stayed a draw there, as do points deductions. The IFA site
(`football.org.il`) answers a Cloudflare captcha to scripts. The league's own site,
`football.co.il/stats/`, applies both, and its page loads the table from a plain JSON API
(not in the page's HTML — look at the network calls, not the source):
`https://cdnapi.bamboo-cloud.com/api/football/standings?format=json&iid=573881b7181f46ae4c8b4567&returnZeros=true&filter={"tournamentId":902,"seasonName":"26/27"}`
(902 = Ligat HaAl, 719 = Leumit). `football/football_co_il_table.py` reads it;
`football/update_league_table.py` saves it. livescore stays only as the "game in play" check.
(PR #278 first took the numbers from English Wikipedia; the owner preferred the official site.)

- Teams are matched by the site's `id` (`TEAM_ID_TO_HEBREW`), stable across seasons; its `name`
  is English one season and a Hebrew short form ("מכבי ת\"א") another. An unknown id fails the run.
- `points` already includes deductions; `penaltyPoints` stays 0 (Tiberias 2026-27: 2-4-4, 4 pts).
- Stages: `RegularSeason`, then `ChampionshipRound` + `RelegationRound` with full-season totals
  (2024/25: 6 + 8, 36 / 33 games). The bot switches to the playoff rounds by itself once they
  have games — no manual swap. Rows are ordered by `position`, not by the answer's order.
- The archive is not always sane: 2025/26 shows Netanya in both playoff rounds with 98 games and
  an all-zero regular season. So a run fails on W+D+L ≠ games, more than 36 games, points above
  3·W+D, not 14 different teams, teams other than those already on the wiki page, or fewer
  games for any team than the page has. A really annulled game needs that team's games lowered
  once by hand on the wiki; the error says so.
- Its games endpoint (`/api/football/game`) answered empty, so it cannot replace livescore's
  in-play check. The bot checks all three livescore stages (regular, championship, relegation)
  all season — `games_in_play` only counts games dated within a day — and fails if a stage
  answers without `Events`, so the check cannot pass on an empty answer.
- The workflow's other sports run when football fails (`if: !cancelled()`).
- Season rollover: bump `SEASON` only (the template name and football.co.il's "26/27" both come
  from it); add any promoted team's id. Give the new table page its `עונה`, `מפעל` and `כותרת` (in every
  sport), or no season page shows it. A new season page starts without `|טבלה=` rows, or the
  "same teams" check fails on last season's teams.

## Football's international group table (cards #540 / #161, 2026-09-22)

`תבנית:טבלת בית בינלאומי כדורגל <season>` — one per season in which Maccabi played a
group stage: 1968/69, 1970/71 (Asian Champion Club Tournament), 1977/78, 1978/79,
1980/81, 1993/94 (Intertoto), 2004/05, 2015/16 (Champions League), 2011/12, 2013/14,
2016/17, 2017/18, 2020/21, 2024/25, 2025/26 (Europa League), 2021/22, 2023/24
(Conference League). 2026/27 has none — out in the Conference League play-off.

The older pages still answer `{{... |כותרת}}` with their title, from a `#switch` around the
renderer call. The fields replace that; a new page does not need it.

**A 36-club league phase (2024/25, 2025/26) shows only the 7 rows around Maccabi.**
That works through `מספר יורדות`'s neighbour on the renderer, **`מיקום ראשון`**: the
position of the first row (rows are numbered from it, and only a real 1st place gets
the `champion` highlight). Without it the renderer numbers from 1, exactly as before —
verified byte for byte across the 89 league tables in `קטגוריה:טבלאות ליגת כדורגל` —
which, as above, is not all 100. The 11 outside it were checked separately: they
render with no error and no row of theirs carries a 9th field.
It is a template-level parameter
and **not a 9th row field**, because three live league tables (1946/47 Hapoel Petah
Tikva, 1970/71 Hapoel Kfar Saba, 1974/75 Hakoah Maccabi Ramat Gan) already carry a
stray 9th field in one row.

`מספר יורדות=0` is passed explicitly: left empty, the renderer's `{{#ifexpr: > 0}}`
raises "שגיאה בביטוי" on every row.

Tool: `infra/season_pages/european_group_tables.py` (data in the JSON beside it) —
`check`, `renderer`, `candidate`, `preview`, `publish`. See `.claude/season_pages.md`
for the rollout order of season-page changes in general.

## Game pages already hold the press tables — use them

**`תבנית:קטלוג משחקים` takes `|טבלת ליגה=<file>`, and 72 European group games carry a
scanned newspaper/UEFA table "after matchday N".** (Match the parameter allowing
spaces — `|טבלת ליגה =` appears too, and MediaWiki trims it; a strict `=` match finds
only 71.) Since 2026-12-27 a page also finds its table
by the file name, with the field empty (`upload-newspaper/rules.md`, "League tables"), so read the
rendered page. That is a primary source for the
standings of that round, and for the last matchday it is the final table. It beats
en.wikipedia, RSSSF and wildstat, which copy each other.

Found this way, 2026-09-22:
- **1980/81**: the press table gives Maccabi 9:15 and Netanya 12:7. en.wikipedia and
  wildstat have 8:14 / 11:6 because they hold the 1.7.1980 game as 1-0; it was 2-1
  (Yedioth 2.7.1980 p38, the club's site, our game page). Wikipedia is wrong.
- **1970/71**: the press table counts the 3-0 walkover against Al-Shorta in the goals
  (11:2), as our game page does; RSSSF leaves it out.
- **1977/78 and 2020/21**: the scan on the last game predates the group's end (other
  clubs still had games, or a game was postponed), so it is not the final table.
- Scans are absent for 2024/25 and 2025/26 (league phase).

The scans also name clubs as the Israeli press did: "משטרת בגדאד" for Al-Shorta,
"מועדון טהרן" for the 1969 Iranian club, "פאראק מאליזיה" for Perak.

**1968/69, the Iranian club:** our pages call it `משטרת טהרן`, following Maariv of
26.1.1969 ("אלופת איראן, משטרת טהראן"). Yedioth that same week calls it "פרספוליס",
as do RSSSF and en.wikipedia (Persepolis won the 1968-69 Tehran tournament; PAS
Tehran, the actual police club, finished 4th and did not travel). The contemporary
Israeli press contradicts itself — don't "fix" one to the other without new evidence.

## Checking a table's numbers against the press (every season, 2026-12)

Tables on the site were compared with the printed final table, where one was found. What decided:
- **Maccabi's row: add up our own game pages.** When the printed row equals that sum, it settles the row, and
  Wikipedia with another number is wrong. Wikipedia was usually the source of our wrong rows, so its agreement with
  us proves nothing. When its page prints every result, add those up too: 2001/02 EuroLeague contradicts its own table.
- **Another club's row:** wins to losses, points to the record, and goals or baskets for to against over the whole
  table. This finds a wrong table. It does not prove a right one, because a paper can leave one game out of both
  sides. Compare with the round before and the next day's paper.
- **Final means every club played all its games**, read from the games column. A headline saying "סופית" is not enough,
  and neither is Maccabi's own row.
- **Is this table on the right game?** Compare Maccabi's printed record with the sum of our games up to that date.
- **What does the page show?** Read the rendered page: a table can be named in the field, found by its
  file name, or be hidden because the page looks for another name. Editing or moving the file does not refresh the game
  page: purge it with `forcelinkupdate`.
