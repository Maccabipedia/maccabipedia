"""The refusals of `.claude/scripts/merge-pr.sh`, against a fake `gh`. Nothing here merges."""
import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / ".claude" / "scripts" / "merge-pr.sh"

FAKE_GH = r"""#!/usr/bin/env bash
echo "$*" >> "$FAKE_GH_LOG"
case "$1 $2" in
    "pr view")
        case "$5" in
            state) if [[ -e "$FAKE_GH_LOG.merged" ]]; then echo MERGED; else echo "${FAKE_STATE:-OPEN}"; fi ;;
            isDraft) echo "${FAKE_DRAFT:-false}" ;;
            baseRefName) echo "${FAKE_BASE:-master}" ;;
            mergeStateStatus) echo "${FAKE_MERGE_STATE:-CLEAN}" ;;
            headRefOid) echo "abc1234def" ;;
            headRefName) echo "dev/some-branch" ;;
        esac ;;
    "api repos/{owner}/{repo}/pulls/7/files") printf '%s' "${FAKE_FILES-docs/readme.md}" ;;
    "api repos/{owner}/{repo}/commits/abc1234def/check-runs") printf '%s' "${FAKE_RUNS-completed success test}" ;;
    "pr merge")
        case "${FAKE_MERGE:-refused}" in
            ok) touch "$FAKE_GH_LOG.merged" ;;
            merged-then-error) touch "$FAKE_GH_LOG.merged"; exit 1 ;;
            blip) exit 0 ;;
            *) exit 99 ;;
        esac ;;
esac
"""


@pytest.fixture
def run(tmp_path):
    fake = tmp_path / "bin" / "gh"
    fake.parent.mkdir()
    fake.write_text(FAKE_GH)
    fake.chmod(0o755)
    log = tmp_path / "gh.log"
    log.touch()

    def _run(*args, cwd=None, **scenario):
        env = {**os.environ, "PATH": f"{fake.parent}:{os.environ['PATH']}", "FAKE_GH_LOG": str(log),
               "MERGE_PR_POLL_SECONDS": "0", "MERGE_PR_NO_RUN_WAIT_SECONDS": "0",
               "MERGE_PR_CI_WAIT_SECONDS": "0", **scenario}
        result = subprocess.run(["bash", str(SCRIPT), "7", *args], env=env, cwd=cwd, capture_output=True, text=True)
        return result.returncode, result.stdout + result.stderr, log.read_text()

    return _run


def test_check_passes_on_a_green_open_pr_and_never_merges(run):
    code, out, log = run("--check")
    assert code == 0 and "would merge at abc1234 (1 CI checks green)" in out
    assert "pr merge" not in log


@pytest.mark.parametrize("scenario, says", [
    ({"FAKE_STATE": "MERGED"}, "is MERGED, not open"),
    ({"FAKE_DRAFT": "true"}, "is a draft"),
    ({"FAKE_BASE": "dev/other"}, "not aimed at master"),
    ({"FAKE_MERGE_STATE": "DIRTY"}, "conflicts with master"),
    ({"FAKE_RUNS": "completed success test\ncompleted failure lua"}, "CI is red on abc1234"),
    ({"FAKE_RUNS": "completed cancelled test"}, "CI is red on abc1234"),
    ({"FAKE_RUNS": "completed timed_out test"}, "CI is red on abc1234"),
    ({"FAKE_RUNS": "in_progress none test\ncompleted failure lua"}, "CI is red on abc1234"),
    ({"FAKE_RUNS": ""}, "no CI run exists"),
    ({"FAKE_RUNS": "completed success test\nin_progress none lua"}, "still running"),
])
def test_refuses_without_merging(run, scenario, says):
    code, out, log = run(**scenario)
    assert code == 1 and says in out
    assert "pr merge" not in log


@pytest.mark.parametrize("path", [
    "skins/Maccabipedia/screen.less",
    "infra/lua_modules/wiki_pages/Football.lua",
    "infra/season_pages/european_group_tables.py",
    "infra/site_pages/MediaWiki_Common.js",
    "infra/local-wiki/config/LocalSettings.shared.php",
    "packages/maccabipediabot/src/maccabipediabot/uploader.py",
])
def test_a_maintainer_path_needs_the_flag(run, path):
    code, out, log = run("--check", FAKE_FILES=f"docs/readme.md\n{path}")
    assert code == 1 and path in out and "--maintainer-saw" in out
    code, out, log = run("--check", "--maintainer-saw", FAKE_FILES=f"docs/readme.md\n{path}")
    assert code == 0


@pytest.mark.parametrize("path", [
    "infra/lua_modules/tests/test_football.py",
    "infra/lua_modules/fixtures/page.json",
    "packages/maccabipediabot/tests/test_uploader.py",
    "packages/maccabistats/src/maccabistats/stats.py",
    ".claude/skills/maccabipedia-add-feature/SKILL.md",
])
def test_other_paths_need_no_maintainer(run, path):
    code, out, log = run("--check", FAKE_FILES=path)
    assert code == 0


def test_a_file_moved_out_of_a_maintainer_folder_still_needs_the_flag(run):
    # the fake prints what the script's jq prints for a rename: the new name, then the old one
    code, out, log = run("--check", FAKE_FILES="docs/x.less\nskins/Maccabipedia/x.less")
    assert code == 1 and "skins/Maccabipedia/x.less" in out


@pytest.mark.parametrize("args", [("--chek",), ("7",), ()])
def test_bad_arguments_are_refused(run, args):
    code, out, log = run(*args) if args != () else run("abc")
    assert code == 1 and "✗" in out and "pr merge" not in log


@pytest.mark.parametrize("merge, says", [("refused", "is OPEN, not merged"), ("blip", "is OPEN, not merged")])
def test_the_pr_state_decides_not_the_exit_code_of_gh(run, merge, says):
    code, out, log = run(FAKE_MERGE=merge)
    assert code == 1 and says in out
    assert "pr merge 7 --squash --match-head-commit abc1234def" in log


def git(cwd, *args):
    env = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@example.com"}
    return subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True, text=True).stdout


@pytest.fixture
def checkout(tmp_path):
    """A bare origin, a main clone on master, and a worktree whose branch tracks the PR's branch."""
    def _make(local_branch="dev/some-branch"):
        origin, main, tree = tmp_path / "origin.git", tmp_path / "main", tmp_path / "tree"
        git(tmp_path, "init", "-q", "--bare", "-b", "master", str(origin))
        git(tmp_path, "clone", "-q", str(origin), str(main))
        (main / "file.txt").write_text("one\n")
        git(main, "add", "file.txt")
        git(main, "commit", "-q", "-m", "first")
        git(main, "push", "-q", "origin", "HEAD:master")
        git(main, "branch", "-q", "-u", "origin/master")
        git(main, "worktree", "add", "-q", "-b", local_branch, str(tree))
        git(tree, "push", "-q", "-u", "origin", f"{local_branch}:dev/some-branch")
        return origin, main, tree
    return _make


@pytest.mark.parametrize("merge", ["ok", "merged-then-error"])
@pytest.mark.parametrize("local_branch", ["dev/some-branch", "session-name"])
def test_after_the_merge_it_updates_the_main_clone_and_deletes_the_branch(run, checkout, merge, local_branch):
    origin, main, tree = checkout(local_branch)
    code, out, log = run(cwd=tree, FAKE_MERGE=merge)
    assert code == 0, out
    assert "PR 7 merged at abc1234" in out and "branch dev/some-branch deleted" in out
    assert local_branch not in git(main, "branch", "--list")
    assert "dev/some-branch" not in git(main, "ls-remote", "--heads", "origin")


def test_the_maintainer_flag_leaves_a_note_on_the_pr(run, checkout):
    origin, main, tree = checkout()
    code, out, log = run("--maintainer-saw", cwd=tree, FAKE_MERGE="ok", FAKE_FILES="skins/Maccabipedia/x.less")
    assert code == 0, out
    assert "pr comment 7" in log


def test_a_failed_finish_step_exits_2_and_says_the_pr_is_merged(run, checkout):
    origin, main, tree = checkout()
    (main / "file.txt").write_text("edited by hand\n")   # update-main-clone refuses a dirty main clone
    code, out, log = run(cwd=tree, FAKE_MERGE="ok")
    assert code == 2 and "PR 7 is merged, but a finish step above failed" in out
