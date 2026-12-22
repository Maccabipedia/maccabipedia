# Checklist: before the wiki moves to PHP 8.1 or later

Production and the local wiki run **PHP 7.4.33** (`infra/local-wiki/Dockerfile`). This file
lists what is known to change when that moves to 8.1+. Add to it whenever you find code that
depends on PHP 7.4 behaviour. Mark each item fixed with its PR.

## How to use it

1. Build the local wiki on a PHP 8.1 image (change `FROM` in `infra/local-wiki/Dockerfile`),
   restore the snapshot, and run the checks below there before production moves.
2. Every item says how to see the break. Do not tick an item from reading code alone.

## 1. `htmlspecialchars()` encodes the apostrophe

PHP 8.1 changed the default flags of `htmlspecialchars()` from `ENT_COMPAT` to
`ENT_QUOTES | ENT_SUBSTITUTE | ENT_HTML401`. Cargo runs it on every value it outputs. On 7.4 a
`'` in a Cargo value arrives **raw**. On 8.1 it is expected to arrive as **`&#039;`**, zero-padded (inferred from the PHP change, not yet seen here), a
spelling the wiki has never met. `"` is `&quot;` on both.

This hits Cargo output only: `format=template` arguments, `no html` lists and the
`action=cargoquery` JSON. `{{PAGENAME}}`/`{{FULLPAGENAME}}` encode in MediaWiki itself
(`&#39;`, `&#34;`) and do not change. See `.claude/maccabipedia_data_edge_cases.md` §1
for the four encodings today.

Known places that rely on the raw `'` (each was checked on 7.4 only):

| where | what breaks on 8.1 | how to see it |
|---|---|---|
| `Module:SportQueries` `ENTITIES` | it decodes `&#39;`, `&#x27;`, `&apos;` but not `&#039;`, then refuses any `&` left. A Cargo-fed name with `'` is refused | a page whose name argument comes from a Cargo value with `'` |
| `תבנית:כדורסל/רשימת משחקים/הצגת משחק` | ticket/poster icons: `PageName` comes from `format=template`; `#pos` no longer finds `'` → single-quote branch → "unclosed string literal" in the games list | season page with a game against פנרבחצ'ה that has a ticket |
| `תבנית:כרזות לפי עשור/הצגת כרזה` | same `#pos` choice on a `format=template` `gamePage` | the posters-by-decade page, a game title with `'` |
| `תבנית:קבל כרטיס/כרזת/צעיף משחק לפי שם עמוד` (fixed 2026-12, card 678) | safe from game pages (FULLPAGENAME = `&#39;`, decoded). Their games-list caller is the row above | — |
| `תבנית:המרות/החלפת קידוד גרש וגרשיים` | decodes only `&#39;` and `&#34;`. Callers that feed it Cargo values (the press categories `עיתונות נגד ...`, fed `Opponent` from Cargo) keep `&#039;` → wrong category names | a press file tagged to a game against an opponent with `'` |
| `Module:FootballSeasonSquad` (line ~142) | fixes only `&#39;` in a Cargo-fed page name | a squad with a player whose page has `'` |
| `Module:FootballPlayerStats` | already decodes `&#039;`: fine | — |
| Every `{{#if:{{#pos: X|'|}}| "X" | 'X'}}` on a Cargo value (`grep '#pos'` over the template namespace) | same as the games list | per template |

The fix pattern: decode before the test, quote the raw value. In wikitext,
`{{#pos: {{#replace: {{#replace: X|&#039;|'}}|&#39;|'}}|'|}}`. In Lua, add `&#039;` to the
entity table. Prefer fixing these before the move. The extra decode is harmless on 7.4.

## 2. Extensions

- `new-EmbedVideo` needs PHP 8 and is not installed. See `.claude/prod_server.md`. After the move it becomes an option.
- Before the move, check each pinned extension in `infra/local-wiki/extensions.json` against
  8.1 (its `extension.json` `requires.platform.php`, and its changelog). MediaWiki 1.39 itself
  supports 8.1.

## 3. Deprecations that become warnings

PHP 8.1 deprecates passing `null` to built-in string functions. Old extension code logs
deprecation notices to PHP's `error_log` (next to the wiki
logs, `.claude/prod_server.md`). They are harmless but can bury real errors, so watch the log for the first days.
