import json

import pytest

from contribpilot.awesome_entry import (
    MAX_DESCRIPTION_LEN, AwesomeEntry, build_entry, clean_description,
    format_report, load_fixture,
)
from contribpilot.cli import main

REPO = "shivbu22/contribpilot"
URL = "https://github.com/shivbu22/contribpilot"


def fixture(desc="Finds good-first-issues ranked by merge probability.",
            name="contribpilot", html_url=URL):
    return {"repo": {"name": name, "html_url": html_url, "description": desc}}


# --- clean_description -----------------------------------------------------

def test_clean_description_collapses_whitespace_and_newlines():
    assert clean_description("  Finds  issues\nranked\tby stars.  ") == \
        "Finds issues ranked by stars."


def test_clean_description_empty_inputs():
    assert clean_description(None) == ""
    assert clean_description("   ") == ""


# --- build_entry: the happy path -------------------------------------------

def test_entry_line_format():
    e = build_entry(REPO, data=fixture())
    assert e.line == \
        f"- [contribpilot]({URL}) - Finds good-first-issues ranked by merge probability."
    assert e.passed


def test_entry_uses_repo_name_and_url_from_fixture():
    e = build_entry("owner/my-tool", data={
        "repo": {"name": "my-tool",
                 "html_url": "https://github.com/owner/my-tool",
                 "description": "Does the thing."}})
    assert e.name == "my-tool"
    assert e.url == "https://github.com/owner/my-tool"
    assert e.repo == "owner/my-tool"


def test_name_override():
    e = build_entry(REPO, data=fixture(), name="ContribPilot")
    assert e.name == "ContribPilot"
    assert e.line.startswith("- [ContribPilot](https://github.com/shivbu22/contribpilot) - ")


def test_description_override_beats_repo_description():
    e = build_entry(REPO, data=fixture(), description="Custom one-liner.")
    assert e.description == "Custom one-liner."
    assert "Custom one-liner." in e.line


def test_category_adds_section_heading_to_markdown():
    e = build_entry(REPO, data=fixture(), category="Developer Tools")
    assert e.as_markdown() == \
        "### Developer Tools\n\n" + e.line
    assert e.category == "Developer Tools"


def test_category_none_leaves_plain_line():
    e = build_entry(REPO, data=fixture())
    assert e.as_markdown() == e.line


# --- auto-fixes ------------------------------------------------------------

def test_missing_period_added_and_noted():
    e = build_entry(REPO, data=fixture("Finds good-first-issues"))
    assert e.description == "Finds good-first-issues."
    assert e.line.endswith("Finds good-first-issues.")
    assert "added missing trailing period" in e.notes
    assert e.passed


def test_question_mark_and_exclamation_kept():
    assert build_entry(REPO, data=fixture("Does it work?")).description == "Does it work?"
    assert build_entry(REPO, data=fixture("It works!")).description == "It works!"


def test_newlines_collapsed_and_noted():
    e = build_entry(REPO, data=fixture("Finds issues\nranked by stars."))
    assert e.description == "Finds issues ranked by stars."
    assert "description collapsed to a single line" in e.notes


# --- rule failures ---------------------------------------------------------

def test_missing_description_fails_and_line_is_empty():
    e = build_entry(REPO, data=fixture(None))
    assert not e.passed
    assert e.description == ""
    assert e.line == f"- [contribpilot]({URL}) - "
    failed = [c.rule for c in e.checks if not c.passed]
    assert "description present" in failed


def test_leading_article_fails():
    e = build_entry(REPO, data=fixture("A tool that finds good-first-issues."))
    assert not e.passed
    failed = {c.rule: c.detail for c in e.checks if not c.passed}
    assert "no leading A/An" in failed
    assert "article" in failed["no leading A/An"]


def test_leading_an_fails_too():
    e = build_entry(REPO, data=fixture("An open-source finder for beginners."))
    assert not e.passed
    assert any(c.rule == "no leading A/An" for c in e.checks if not c.passed)


def test_awesome_word_fails():
    e = build_entry(REPO, data=fixture("An awesome tool for finding issues."))
    assert not e.passed
    assert any(c.rule == "no 'awesome' in description"
               for c in e.checks if not c.passed)


def test_too_long_description_fails_with_char_count():
    long_desc = "Finds issues " + "x" * 200 + "."
    e = build_entry(REPO, data=fixture(long_desc))
    assert not e.passed
    failed = {c.rule: c.detail for c in e.checks if not c.passed}
    assert f"description <= {MAX_DESCRIPTION_LEN} chars" in failed
    assert str(len(e.description)) in failed[f"description <= {MAX_DESCRIPTION_LEN} chars"]


def test_description_at_limit_passes():
    desc = "x" * (MAX_DESCRIPTION_LEN - 1) + "."
    e = build_entry(REPO, data=fixture(desc))
    assert e.passed


def test_description_repeating_name_fails():
    e = build_entry(REPO, data=fixture("ContribPilot finds good-first-issues."))
    assert not e.passed
    assert any(c.rule == "doesn't just repeat the name"
               for c in e.checks if not c.passed)


def test_multiple_failures_all_reported():
    e = build_entry(REPO, data=fixture("An awesome ContribPilot tool " + "y" * 150))
    failed = [c.rule for c in e.checks if not c.passed]
    assert "no leading A/An" in failed
    assert "no 'awesome' in description" in failed
    assert f"description <= {MAX_DESCRIPTION_LEN} chars" in failed


# --- as_dict / format_report ----------------------------------------------

def test_as_dict_round_trips():
    e = build_entry(REPO, data=fixture(), category="Tools")
    d = e.as_dict()
    assert d["repo"] == REPO
    assert d["line"] == e.line
    assert d["passed"] is True
    assert d["category"] == "Tools"
    assert all("rule" in c and "passed" in c for c in d["checks"])


def test_format_report_shows_line_and_checks():
    text = format_report(build_entry(REPO, data=fixture()))
    assert "- [contribpilot](https://github.com/shivbu22/contribpilot) - " in text
    assert "[pass] description present" in text


def test_format_report_missing_description_warns_to_fix():
    text = format_report(build_entry(REPO, data=fixture(None)))
    assert "[FAIL] description present" in text
    assert "Fix the FAIL lines" in text


# --- load_fixture ----------------------------------------------------------

def test_load_fixture_rejects_bad_shape(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"name": "x"}))
    with pytest.raises(ValueError, match="repo"):
        load_fixture(str(bad))


def test_load_fixture_accepts_good_shape(tmp_path):
    good = tmp_path / "good.json"
    good.write_text(json.dumps(fixture()))
    assert load_fixture(str(good))["repo"]["name"] == "contribpilot"


# --- CLI -------------------------------------------------------------------

def test_cli_fixture_outputs_entry_line(capsys):
    import tempfile, os
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(fixture(), f)
        path = f.name
    try:
        assert main(["awesome-entry", REPO, "--fixture", path]) == 0
        out = capsys.readouterr().out
        assert "- [contribpilot](https://github.com/shivbu22/contribpilot) - " in out
    finally:
        os.unlink(path)


def test_cli_json_output(capsys):
    import tempfile, os
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(fixture(), f)
        path = f.name
    try:
        assert main(["awesome-entry", REPO, "--fixture", path, "--json"]) == 0
        data = json.loads(capsys.readouterr().out)
        assert data["line"].startswith("- [contribpilot]")
        assert data["passed"] is True
    finally:
        os.unlink(path)


def test_cli_missing_description_exits_1(capsys):
    import tempfile, os
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(fixture(None), f)
        path = f.name
    try:
        assert main(["awesome-entry", REPO, "--fixture", path]) == 1
        assert "FAIL" in capsys.readouterr().out
    finally:
        os.unlink(path)


def test_cli_live_repo_uses_real_description(capsys):
    # ContribPilot's own repo: hits the public GitHub API, no token needed.
    assert main(["awesome-entry", REPO]) == 0
    out = capsys.readouterr().out
    assert "- [contribpilot](https://github.com/shivbu22/contribpilot) - " in out
