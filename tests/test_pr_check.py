import json
import pytest
from contribpilot.pr_check import check_pr, format_report, PrCheckResult

GOOD_TITLE = "Fix crash on empty search query"
GOOD_BODY = """Closes #42

Fixes a crash when the search box is submitted empty.

## How tested
Ran `pytest` — all 24 tests pass. Also tried an empty query by hand.
"""

BAD_BODY_NO_LINK = """Fixes a crash when the search box is submitted empty.

## How tested
Ran `pytest`.
"""


def _names(result):
    return {r.name: r for r in result.rules}


def test_good_pr_passes_all():
    r = check_pr(GOOD_TITLE, GOOD_BODY)
    assert r.passed
    assert all(rule.passed for rule in r.rules)
    assert len(r.rules) == 7


def test_empty_title_fails_title_rules():
    r = check_pr("", GOOD_BODY)
    assert not r.passed
    assert not _names(r)["Title present"].passed
    assert not _names(r)["Title length"].passed


def test_long_title_fails_length_only():
    r = check_pr("x" * 73, GOOD_BODY)
    assert not r.passed
    assert not _names(r)["Title length"].passed
    assert _names(r)["Title present"].passed
    assert _names(r)["Closes link"].passed


def test_title_exactly_72_chars_passes():
    r = check_pr("x" * 72, GOOD_BODY)
    assert _names(r)["Title length"].passed


def test_missing_closes_link_fails():
    r = check_pr(GOOD_TITLE, BAD_BODY_NO_LINK)
    assert not r.passed
    assert not _names(r)["Closes link"].passed


def test_fixes_and_resolves_variants_accepted():
    for word in ("Fixes #7", "fixes #7", "Resolved #7", "CLOSES #7", "Fixed #7"):
        r = check_pr(GOOD_TITLE, f"{word}\n\n## How tested\npytest\n" + "x" * 50)
        assert _names(r)["Closes link"].passed, word


def test_closes_without_number_rejected():
    r = check_pr(GOOD_TITLE, "Closes the issue\n\n## How tested\npytest\n" + "x" * 50)
    assert not _names(r)["Closes link"].passed


def test_missing_how_tested_fails():
    body = "Closes #42\n\n" + "Some description. " * 5
    r = check_pr(GOOD_TITLE, body)
    assert not _names(r)["How-tested section"].passed


def test_testing_heading_variants_accepted():
    for heading in ("## Testing", "### Test plan", "How Tested", "## Verification"):
        body = f"Closes #42\n\n{heading}\npytest passes.\n" + "x" * 50
        assert _names(check_pr(GOOD_TITLE, body))["How-tested section"].passed, heading


def test_thin_body_fails_substance():
    r = check_pr(GOOD_TITLE, "Closes #1\n\n## How tested\nok")
    assert not _names(r)["Body substance"].passed


def test_huge_body_fails_length():
    body = "Closes #1\n\n## How tested\n" + "x" * 9000
    r = check_pr(GOOD_TITLE, body)
    assert not _names(r)["Body length"].passed


def test_placeholders_fail():
    for marker in ("WIP", "TODO", "TBD", "FIXME"):
        r = check_pr(f"{GOOD_TITLE} [{marker}]", GOOD_BODY)
        assert not _names(r)["No placeholders"].passed, marker
    r = check_pr(GOOD_TITLE, GOOD_BODY + "\nTODO: add screenshots\n")
    assert not _names(r)["No placeholders"].passed


def test_format_report_shows_pass_fail():
    report = format_report(check_pr(GOOD_TITLE, GOOD_BODY), GOOD_TITLE)
    assert "PASS" in report
    assert "✓" in report
    report = format_report(check_pr("", ""), "")
    assert "FAIL" in report
    assert "✗" in report


def test_as_dict_roundtrip():
    r = check_pr(GOOD_TITLE, GOOD_BODY)
    d = r.as_dict()
    assert d["passed"] is True
    assert len(d["rules"]) == 7
    assert all(set(rule) == {"name", "passed", "detail"} for rule in d["rules"])
    assert json.loads(json.dumps(d)) == d


def test_cli_exit_codes(tmp_path, monkeypatch):
    from contribpilot.cli import main
    body_file = tmp_path / "body.md"
    body_file.write_text(GOOD_BODY)
    assert main(["pr-check", "--title", GOOD_TITLE, "--body-file", str(body_file)]) == 0
    assert main(["pr-check", "--title", "", "--body", ""]) == 1
    assert main(["pr-check", "--title", GOOD_TITLE, "--body", "no link here"]) == 1
    assert main(["pr-check", "--title", GOOD_TITLE, "--body", GOOD_BODY,
                 "--json"]) == 0
