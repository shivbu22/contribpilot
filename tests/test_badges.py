import json
import pytest
from contribpilot.badges import (
    BadgeSet, badges_for, format_report, load_fixture, parse_python_requires,
    pick_workflow,
)

FULL = {
    "repo": {"default_branch": "main",
             "license": {"spdx_id": "MIT"}},
    "workflows": {"workflows": [
        {"name": "daily-digest", "path": ".github/workflows/daily-digest.yml", "state": "active"},
        {"name": "ci", "path": ".github/workflows/ci.yml", "state": "active"},
        {"name": "old", "path": ".github/workflows/old.yml", "state": "disabled"},
    ]},
    "pyproject": '[project]\nname = "x"\nrequires-python = ">=3.10"\n',
    "setup_cfg": None,
}

BARE = {
    "repo": {"default_branch": "main", "license": None},
    "workflows": {"workflows": []},
    "pyproject": None,
    "setup_cfg": None,
}


def test_full_repo_builds_all_three_badges():
    r = badges_for("shivbu22/contribpilot", data=FULL)
    assert [b.label for b in r.badges] == ["CI", "License", "Python"]
    assert r.notes == []


def test_ci_badge_prefers_ci_workflow_over_alphabetical_first():
    r = badges_for("a/b", data=FULL)
    ci = r.badges[0]
    assert "ci.yml" in ci.markdown
    assert "daily-digest.yml" not in ci.markdown
    assert ci.target_url == "https://github.com/a/b/actions/workflows/ci.yml"


def test_ci_badge_links_branch():
    r = badges_for("a/b", data=FULL)
    assert "branch=main" in r.badges[0].markdown


def test_license_badge_uses_repo_link():
    r = badges_for("a/b", data=FULL)
    lic = r.badges[1]
    assert "img.shields.io/github/license/a/b" in lic.markdown
    assert lic.target_url == "https://github.com/a/b/blob/main/LICENSE"


def test_python_badge_encodes_spec():
    r = badges_for("a/b", data=FULL)
    py = r.badges[2]
    assert py.label == "Python"
    assert "%3E%3D3.10" in py.markdown  # >= URL-encoded
    assert "Python >=3.10" in py.markdown


def test_bare_repo_builds_no_badges_and_notes_each_gap():
    r = badges_for("a/b", data=BARE)
    assert r.badges == []
    assert len(r.notes) == 3
    assert any("workflow" in n for n in r.notes)
    assert any("license" in n for n in r.notes)
    assert any("requires-python" in n for n in r.notes)


def test_license_noassertion_is_treated_as_missing():
    data = {"repo": {"default_branch": "main",
                     "license": {"spdx_id": "NOASSERTION"}},
            "workflows": {"workflows": []}, "pyproject": None, "setup_cfg": None}
    r = badges_for("a/b", data=data)
    assert [b.label for b in r.badges] == []
    assert any("license" in n for n in r.notes)


def test_parse_python_requires_from_pyproject():
    assert parse_python_requires('[project]\nrequires-python = ">=3.9,<4"\n') == ">=3.9,<4"
    assert parse_python_requires("[project]\nrequires-python = '>=3.12'\n") == ">=3.12"
    assert parse_python_requires('[project]\nname = "x"\n') is None


def test_parse_python_requires_falls_back_to_setup_cfg():
    assert parse_python_requires(None, "[options]\npython_requires = >=3.10\n") == ">=3.10"
    assert parse_python_requires(None, "[options]\nname = x\n") is None


def test_pyproject_beats_setup_cfg():
    assert parse_python_requires('requires-python = ">=3.11"',
                                 "python_requires = >=3.8") == ">=3.11"


def test_pick_workflow_prefers_ci_names():
    wfs = [{"name": "release", "path": "r.yml", "state": "active"},
           {"name": "tests", "path": "t.yml", "state": "active"},
           {"name": "ci", "path": "c.yml", "state": "active"}]
    assert pick_workflow(wfs)["name"] == "ci"


def test_pick_workflow_skips_disabled_and_falls_back_alphabetical():
    wfs = [{"name": "zeta", "path": "z.yml", "state": "active"},
           {"name": "alpha", "path": "a.yml", "state": "active"},
           {"name": "ci", "path": "c.yml", "state": "disabled"}]
    assert pick_workflow(wfs)["name"] == "alpha"
    assert pick_workflow([{"name": "ci", "path": "c.yml", "state": "disabled"}]) is None
    assert pick_workflow([]) is None


def test_forced_workflow_overrides_discovery():
    r = badges_for("a/b", data=FULL, workflow="nightly.yml")
    assert "nightly.yml" in r.badges[0].markdown
    assert "ci.yml" not in r.badges[0].markdown


def test_bad_repo_name_rejected():
    with pytest.raises(ValueError):
        badges_for("not-a-repo", data=FULL)
    with pytest.raises(ValueError):
        badges_for("a/b/c", data=FULL)


def test_as_markdown_joins_badges_on_one_line():
    r = badges_for("a/b", data=FULL)
    md = r.as_markdown()
    assert md.count("[![") == 3
    assert "\n" not in md


def test_as_dict_round_trip():
    r = badges_for("a/b", data=FULL)
    d = r.as_dict()
    assert d["repo"] == "a/b"
    assert [b["label"] for b in d["badges"]] == ["CI", "License", "Python"]
    assert json.loads(json.dumps(d)) == d


def test_format_report_shows_paste_block_and_notes():
    out = format_report(badges_for("a/b", data=FULL))
    assert "Paste into your README:" in out
    assert "[![CI]" in out
    bare = format_report(badges_for("a/b", data=BARE))
    assert "No badges could be built" in bare
    assert "note: no active GitHub Actions workflow" in bare


def test_load_fixture_requires_repo_key(tmp_path):
    good = tmp_path / "f.json"
    good.write_text(json.dumps(FULL))
    assert load_fixture(str(good))["repo"]["license"]["spdx_id"] == "MIT"
    bad = tmp_path / "b.json"
    bad.write_text(json.dumps({"workflows": {}}))
    with pytest.raises(ValueError):
        load_fixture(str(bad))


def test_cli_badges_with_fixture(tmp_path, capsys):
    from contribpilot.cli import main
    fixture = tmp_path / "f.json"
    fixture.write_text(json.dumps(FULL))
    assert main(["badges", "shivbu22/contribpilot", "--fixture", str(fixture)]) == 0
    out = capsys.readouterr().out
    assert "[![CI]" in out and "[![License]" in out and "[![Python" in out


def test_cli_badges_json_flag(tmp_path, capsys):
    from contribpilot.cli import main
    fixture = tmp_path / "f.json"
    fixture.write_text(json.dumps(FULL))
    assert main(["badges", "a/b", "--fixture", str(fixture), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["repo"] == "a/b"
    assert len(data["badges"]) == 3
