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
            state) echo "${FAKE_STATE:-OPEN}" ;;
            isDraft) echo "${FAKE_DRAFT:-false}" ;;
            baseRefName) echo "${FAKE_BASE:-master}" ;;
            mergeStateStatus) echo "${FAKE_MERGE_STATE:-CLEAN}" ;;
            headRefOid) echo "abc1234def" ;;
            headRefName) echo "dev/some-branch" ;;
        esac ;;
    "api repos/{owner}/{repo}/pulls/7/files") printf '%s' "${FAKE_FILES-docs/readme.md}" ;;
    "api repos/{owner}/{repo}/commits/abc1234def/check-runs") printf '%s' "${FAKE_RUNS-completed success test}" ;;
    "pr merge") exit 99 ;;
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

    def _run(*args, **scenario):
        env = {**os.environ, "PATH": f"{fake.parent}:{os.environ['PATH']}", "FAKE_GH_LOG": str(log),
               "MERGE_PR_POLL_SECONDS": "0", "MERGE_PR_NO_RUN_WAIT_SECONDS": "0",
               "MERGE_PR_CI_WAIT_SECONDS": "0", **scenario}
        result = subprocess.run(["bash", str(SCRIPT), "7", *args], env=env, capture_output=True, text=True)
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
    "packages/maccabipediabot/tests/test_uploader.py",
    "packages/maccabistats/src/maccabistats/stats.py",
    ".claude/skills/maccabipedia-add-feature/SKILL.md",
])
def test_other_paths_need_no_maintainer(run, path):
    code, out, log = run("--check", FAKE_FILES=path)
    assert code == 0


def test_a_failed_merge_command_is_a_refusal(run):
    code, out, log = run()
    assert code == 1 and "GitHub refused the merge" in out
    assert "pr merge 7 --squash --match-head-commit abc1234def" in log
