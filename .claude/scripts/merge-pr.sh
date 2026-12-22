#!/usr/bin/env bash
# merge-pr.sh — the one way a session merges a PR. Steps 8 and 9 of the
# maccabipedia-add-feature skill.
#
#   bash .claude/scripts/merge-pr.sh <pr>                    # merge, then finish
#   bash .claude/scripts/merge-pr.sh <pr> --check            # every refusal, no merge
#   bash .claude/scripts/merge-pr.sh <pr> --maintainer-saw   # after a maintainer looked
#
# What it refuses:
#   - a PR that is not open, is a draft, is not aimed at master, or conflicts with it
#   - a PR that touches the skin, a template or Lua module, LocalSettings or bot code, unless
#     --maintainer-saw is given (the skill's Review column: those need a maintainer's eye)
#   - a head commit whose own CI run is not green; it waits for a running one
# What it does after the merge: checks the PR really is MERGED, updates the main clone,
# deletes the branch here and on GitHub.
#
# Exit codes: 0 done (or --check passed), 1 refused and nothing merged, 2 merged but a finish
# step failed (the ✗ line says which; do that step by hand).
set -euo pipefail

CI_WAIT_SECONDS="${MERGE_PR_CI_WAIT_SECONDS:-1200}"   # a full run takes about three minutes
NO_RUN_WAIT_SECONDS="${MERGE_PR_NO_RUN_WAIT_SECONDS:-180}"  # a push takes a moment to start one
POLL_SECONDS="${MERGE_PR_POLL_SECONDS:-15}"

die() { echo "✗ $*" >&2; exit 1; }

pr="" check_only=0 maintainer_saw=0
for arg in "$@"; do
    case "$arg" in
        --check) check_only=1 ;;
        --maintainer-saw) maintainer_saw=1 ;;
        -*) die "unknown flag '$arg' — usage: merge-pr.sh <pr> [--check] [--maintainer-saw]" ;;
        *) [[ -z "$pr" ]] || die "one PR at a time"; pr="$arg" ;;
    esac
done
[[ "$pr" =~ ^[0-9]+$ ]] || die "usage: merge-pr.sh <pr number> [--check] [--maintainer-saw]"

field() { gh pr view "$pr" --json "$1" -q ".$1"; }

state="$(field state)" || die "cannot read PR $pr from GitHub"
[[ "$state" == "OPEN" ]] || die "PR $pr is $state, not open"
[[ "$(field isDraft)" == "false" ]] || die "PR $pr is a draft — 'gh pr ready $pr' first"
[[ "$(field baseRefName)" == "master" ]] || die "PR $pr is not aimed at master"
[[ "$(field mergeStateStatus)" != "DIRTY" ]] || die "PR $pr conflicts with master — rebase it first"
sha="$(field headRefOid)"
branch="$(field headRefName)"

# The paths where one wrong line reaches every page, or writes to the live wiki.
files="$(gh api "repos/{owner}/{repo}/pulls/$pr/files" --paginate -q '.[].filename')" \
    || die "cannot list the files of PR $pr"
gated="$(grep -E '^(skins/|infra/lua_modules/|infra/local-wiki/config/LocalSettings\.shared\.php$|packages/maccabipediabot/src/)' <<<"$files" \
    | grep -vE '^infra/lua_modules/(tests|fixtures)/' || true)"
if [[ -n "$gated" && "$maintainer_saw" -eq 0 ]]; then
    echo "✗ PR $pr changes files a maintainer looks at before the merge:" >&2
    head -5 <<<"$gated" | sed 's/^/    /' >&2
    count="$(wc -l <<<"$gated")"
    [[ "$count" -le 5 ]] || echo "    … and $((count - 5)) more" >&2
    echo "  Give them the five lines (skill step 5). After they looked, run again with --maintainer-saw." >&2
    exit 1
fi

# CI must have passed on this very commit. A green run from before a force-push is another
# commit's; a run that has not started yet is not a pass.
started=$SECONDS
while :; do
    runs="$(gh api "repos/{owner}/{repo}/commits/$sha/check-runs" --paginate \
        -q '.check_runs[] | "\(.status) \(.conclusion // "none") \(.name)"')" \
        || die "cannot read the CI runs of $sha"
    total="$(grep -c . <<<"$runs" || true)"
    failed="$(grep -E '^completed ' <<<"$runs" | grep -vE '^completed (success|skipped|neutral) ' || true)"
    pending="$(grep -vE '^completed ' <<<"$runs" | grep . || true)"
    waited=$((SECONDS - started))
    if [[ -n "$failed" ]]; then
        echo "✗ CI is red on ${sha:0:7}:" >&2
        echo "    ${failed//$'\n'/$'\n'    }" >&2
        exit 1
    elif [[ "$total" -eq 0 ]]; then
        [[ "$waited" -lt "$NO_RUN_WAIT_SECONDS" ]] || die "no CI run exists for ${sha:0:7} — push again or start it by hand"
    elif [[ -z "$pending" ]]; then
        break
    else
        [[ "$waited" -lt "$CI_WAIT_SECONDS" ]] || die "CI on ${sha:0:7} is still running after ${CI_WAIT_SECONDS}s"
    fi
    sleep "$POLL_SECONDS"
done

if [[ "$check_only" -eq 1 ]]; then
    echo "✓ PR $pr would merge at ${sha:0:7} ($total CI checks green)"
    exit 0
fi

gh pr merge "$pr" --squash --match-head-commit "$sha" || die "GitHub refused the merge of PR $pr"
# gh can print an error and still exit 0 on a network blip, so ask again.
[[ "$(field state)" == "MERGED" ]] || die "PR $pr is not MERGED after the merge command — look at it on GitHub"
echo "✓ PR $pr merged at ${sha:0:7}"
if [[ "$maintainer_saw" -eq 1 ]]; then
    gh pr comment "$pr" --body "Merged with \`--maintainer-saw\`: the author's session states a maintainer looked at this before the merge." >/dev/null \
        || echo "  (could not leave the maintainer note on the PR)" >&2
fi

# From here the PR is merged; a failure below is a leftover to do by hand, never a rollback.
leftover=0
git fetch -q origin || { echo "✗ git fetch failed" >&2; leftover=1; }
bash "$(dirname "${BASH_SOURCE[0]}")/update-main-clone.sh" || leftover=1
if [[ "$(git rev-parse --abbrev-ref HEAD)" == "$branch" ]]; then
    # git will not delete a branch that this worktree has checked out
    git checkout -q --detach origin/master || { echo "✗ could not leave branch $branch" >&2; leftover=1; }
fi
if git show-ref --verify --quiet "refs/heads/$branch"; then
    git branch -q -D "$branch" || { echo "✗ could not delete the local branch $branch" >&2; leftover=1; }
fi
if git ls-remote --exit-code --heads origin "$branch" >/dev/null 2>&1; then
    git push -q origin --delete "$branch" || { echo "✗ could not delete $branch on GitHub" >&2; leftover=1; }
fi

if [[ "$leftover" -eq 1 ]]; then
    echo "✗ PR $pr is merged, but a finish step above failed — do it by hand (skill step 9)" >&2
    exit 2
fi
echo "✓ main clone updated, branch $branch deleted"
echo "  Still yours: look at the result (step 8), the card (step 9), the Telegram note if it reached the live wiki (step 10)."
