import pytest
from contribpilot.prep import parse_issue_url, branch_name, prep_pack

def test_parse():
    assert parse_issue_url("https://github.com/Arce33/star-tools-curator/issues/4") == ("Arce33", "star-tools-curator", 4)

def test_parse_rejects_non_issue():
    with pytest.raises(ValueError):
        parse_issue_url("https://github.com/Arce33/star-tools-curator/pull/4")

def test_branch_name():
    assert branch_name("fetch_stars.py: add --topic to collect repos by GitHub topic", 4).startswith("fix/4-fetch-stars-py-add-topic")

def test_pack_contents():
    pack = prep_pack("https://github.com/a/b/issues/7", "Fix bug")
    assert "fix/7-fix-bug" in pack and "Closes #7" in pack and "CONTRIBUTING.md" in pack
