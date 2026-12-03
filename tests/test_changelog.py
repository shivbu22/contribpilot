import subprocess
import pytest
from contribpilot.changelog import (
    Commit, Changelog, classify, parse_log, git_log, build_changelog,
)

SAMPLE_LOG = (
    "abc1234def\x1f2026-12-01\x1ffeat: add changelog generator\x1e"
    "def5678abc\x1f2026-11-30\x1ffix(cli): handle empty search results\x1e"
    "1234567890\x1f2026-11-29\x1fdocs: update README roadmap\x1e"
    "fedcba9876\x1f2026-11-28\x1fchore: bump pytest to 8.4\x1e"
)


def test_classify_conventional_prefixes():
    assert classify("feat: add search") == "feat"
    assert classify("feat(cli): add --json flag") == "feat"
    assert classify("fix: crash on empty query") == "fix"
    assert classify("fix(parser): off-by-one") == "fix"
    assert classify("docs: rewrite install steps") == "docs"
    assert classify("docs(readme): add badge") == "docs"


def test_classify_bang_prefix():
    assert classify("feat!: drop python 3.9") == "feat"
    assert classify("fix!: change default output") == "fix"


def test_classify_bare_word_prefix():
    assert classify("Fix login crash") == "fix"
    assert classify("Feature: dark mode") == "feat"
    assert classify("Docs update") == "docs"


def test_classify_other_types_stay_other():
    for subject in ("chore: bump deps", "refactor: split scoring",
                    "test: add filter cases", "style: format code",
                    "perf: cache search", "ci: add workflow",
                    "Merge pull request #12 from foo/bar",
                    "Initial commit", "WIP"):
        assert classify(subject) == "other", subject


def test_parse_log_round_trip():
    commits = parse_log(SAMPLE_LOG)
    assert len(commits) == 4
    assert commits[0] == Commit("abc1234def", "2026-12-01", "feat: add changelog generator")
    assert commits[0].short_hash == "abc1234"
    assert commits[1].group == "fix"
    assert commits[3].group == "other"


def test_parse_log_empty_and_junk():
    assert parse_log("") == []
    assert parse_log("not a record") == []
    assert parse_log("\x1e\x1e") == []


def test_groups_preserve_order_within_group():
    cl = Changelog(commits=parse_log(SAMPLE_LOG))
    groups = cl.groups()
    assert list(groups) == ["feat", "fix", "docs", "other"]
    assert [c.subject for c in groups["feat"]] == ["feat: add changelog generator"]
    assert [c.subject for c in groups["other"]] == ["chore: bump pytest to 8.4"]


def test_as_markdown_sections_and_bullets():
    md = Changelog(commits=parse_log(SAMPLE_LOG)).as_markdown()
    assert md.startswith("# Changelog\n")
    assert "## Features\n\n- feat: add changelog generator (abc1234)" in md
    assert "## Bug fixes\n\n- fix(cli): handle empty search results (def5678)" in md
    assert "## Documentation\n\n- docs: update README roadmap (1234567)" in md
    assert "## Other\n\n- chore: bump pytest to 8.4 (fedcba9)" in md
    # sections appear in feat, fix, docs, other order
    assert md.index("## Features") < md.index("## Bug fixes") < md.index("## Documentation") < md.index("## Other")


def test_as_markdown_skips_empty_sections():
    cl = Changelog(commits=[Commit("a" * 40, "2026-12-01", "fix: one bug")])
    md = cl.as_markdown()
    assert "## Bug fixes" in md
    assert "## Features" not in md
    assert "## Other" not in md


def test_as_markdown_empty_log():
    md = Changelog(commits=[]).as_markdown()
    assert "No commits in range." in md


def test_git_log_reads_real_repo(tmp_path):
    repo = tmp_path / "r"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.email", "t@t.t"], check=True)
    subprocess.run(["git", "-C", str(repo), "config", "user.name", "T"], check=True)
    (repo / "a.txt").write_text("hi")
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-qm", "feat: first commit"], check=True)
    (repo / "b.txt").write_text("yo")
    subprocess.run(["git", "-C", str(repo), "add", "."], check=True)
    subprocess.run(["git", "-C", str(repo), "commit", "-qm", "fix: second commit"], check=True)
    commits = git_log(str(repo))
    assert [c.subject for c in commits] == ["fix: second commit", "feat: first commit"]
    assert all(len(c.hash) == 40 and c.date for c in commits)


def test_git_log_since_filters():
    import os
    repo = os.path.join(os.path.dirname(__file__), "..")
    commits = git_log(repo, since="2026-12-01")
    assert commits, "expected commits since 2026-12-01 in this repo"
    assert all(c.date >= "2026-12-01" for c in commits)


def test_git_log_non_repo_raises(tmp_path):
    with pytest.raises(RuntimeError, match="git log failed"):
        git_log(str(tmp_path))


def test_build_changelog_on_this_repo():
    import os
    repo = os.path.join(os.path.dirname(__file__), "..")
    cl = build_changelog(repo)
    assert cl.commits, "this repo should have commits"
    md = cl.as_markdown()
    assert md.startswith("# Changelog")
    assert "## " in md  # at least one group section


def test_cli_changelog_end_to_end(capsys):
    import os
    from contribpilot.cli import main
    repo = os.path.join(os.path.dirname(__file__), "..")
    rc = main(["changelog", repo])
    assert rc == 0
    out = capsys.readouterr().out
    assert out.startswith("# Changelog")
    assert "## " in out


def test_cli_changelog_output_file(tmp_path, capsys):
    import os
    from contribpilot.cli import main
    repo = os.path.join(os.path.dirname(__file__), "..")
    out_file = tmp_path / "CHANGELOG.md"
    rc = main(["changelog", repo, "--output", str(out_file), "--title", "My Project"])
    assert rc == 0
    text = out_file.read_text()
    assert text.startswith("# My Project")
    assert "## " in text
