import json
import re
import pytest
from contribpilot.license_add import (
    APACHE_TEMPLATE,
    MIT_TEMPLATE,
    SUPPORTED,
    default_year,
    detect_license,
    format_report,
    normalize_license,
    render_license,
    write_license,
)


def test_supported_lists_both_licenses():
    assert SUPPORTED == ("mit", "apache-2.0")


def test_normalize_accepts_aliases_case_insensitively():
    assert normalize_license("MIT") == "mit"
    assert normalize_license("  Mit ") == "mit"
    assert normalize_license("Apache-2.0") == "apache-2.0"
    assert normalize_license("apache") == "apache-2.0"
    assert normalize_license("APACHE2") == "apache-2.0"
    assert normalize_license("Apache 2.0") == "apache-2.0"


def test_normalize_rejects_unknown_license():
    with pytest.raises(ValueError, match="supported"):
        normalize_license("gpl-3.0")
    with pytest.raises(ValueError, match="supported"):
        normalize_license("")


def test_mit_matches_repo_license_word_for_word():
    repo_license = open("LICENSE", encoding="utf-8").read().strip()
    assert render_license("mit", "Shivam Yadav", 2026).strip() == repo_license


def test_mit_fills_holder_and_year():
    text = render_license("mit", "Ada Lovelace", 2031)
    assert "Copyright (c) 2031 Ada Lovelace" in text
    assert "[yyyy]" not in text and "Shivam Yadav" not in text
    assert "Permission is hereby granted, free of charge" in text
    assert text.endswith("\n") and not text.endswith("\n\n")


def test_apache_fills_holder_and_year_in_appendix():
    text = render_license("apache-2.0", "Ada Lovelace", 2031)
    assert "Copyright 2031 Ada Lovelace" in text
    assert "[yyyy]" not in text and "[name of copyright owner]" not in text
    assert "Apache License" in text
    assert "Version 2.0, January 2004" in text
    assert "TERMS AND CONDITIONS FOR USE, REPRODUCTION, AND DISTRIBUTION" in text
    assert "Grant of Patent License" in text


def test_apache_matches_canonical_text():
    import os
    canonical_path = "/usr/share/common-licenses/Apache-2.0"
    if not os.path.exists(canonical_path):
        pytest.skip("no canonical Apache-2.0 text on this system")
    canonical = open(canonical_path, encoding="utf-8").read().rstrip("\n")
    rendered = render_license("apache-2.0", "Ada Lovelace", 2031).rstrip("\n")
    expected = canonical.replace(
        "Copyright [yyyy] [name of copyright owner]",
        "Copyright 2031 Ada Lovelace")
    assert rendered == expected


def test_no_placeholders_left_in_either_license():
    for lic in SUPPORTED:
        text = render_license(lic, "Someone", 2026)
        assert "__YEAR__" not in text and "__HOLDER__" not in text
        assert "[yyyy]" not in text


def test_default_year_is_current_year():
    from datetime import datetime
    assert default_year() == datetime.now().year
    assert str(default_year()) in render_license("mit", "X")


def test_holder_must_not_be_blank():
    with pytest.raises(ValueError, match="holder is required"):
        render_license("mit", "   ")
    with pytest.raises(ValueError, match="holder is required"):
        render_license("mit", "")


def test_year_must_be_sane():
    for bad in (1899, 2101, "2026"):
        with pytest.raises(ValueError, match="year"):
            render_license("mit", "X", bad)


def test_detect_identifies_both_licenses():
    assert detect_license(render_license("mit", "X", 2026)) == "mit"
    assert detect_license(render_license("apache-2.0", "X", 2026)) == "apache-2.0"
    assert detect_license(open("LICENSE", encoding="utf-8").read()) == "mit"


def test_detect_returns_none_for_unknown_or_truncated():
    assert detect_license("") is None
    assert detect_license("hello world") is None
    # MIT header alone, without the grant sentence, is not enough to claim
    assert detect_license("MIT License\n\nSomething else.") is None


def test_write_creates_file_with_rendered_text(tmp_path):
    target = tmp_path / "LICENSE"
    info = write_license(target, "mit", "Ada Lovelace", 2031)
    assert info == {"path": str(target), "license": "mit",
                    "holder": "Ada Lovelace", "year": 2031, "overwrote": False}
    assert target.read_text() == render_license("mit", "Ada Lovelace", 2031)


def test_write_refuses_to_overwrite_without_force(tmp_path):
    target = tmp_path / "LICENSE"
    write_license(target, "mit", "Ada Lovelace", 2031)
    with pytest.raises(FileExistsError, match="already exists.*MIT"):
        write_license(target, "apache-2.0", "Ada Lovelace", 2031)
    assert target.read_text() == render_license("mit", "Ada Lovelace", 2031)


def test_write_with_force_overwrites_and_reports_it(tmp_path):
    target = tmp_path / "LICENSE"
    write_license(target, "mit", "Ada Lovelace", 2031)
    info = write_license(target, "apache-2.0", "Ada Lovelace", 2031, force=True)
    assert info["overwrote"] is True
    assert target.read_text() == render_license("apache-2.0", "Ada Lovelace", 2031)


def test_write_refuses_overwrite_of_unrecognised_file(tmp_path):
    target = tmp_path / "LICENSE"
    target.write_text("my own custom text\n")
    with pytest.raises(FileExistsError, match="already exists"):
        write_license(target, "mit", "X", 2026)


def test_format_report_shows_header_then_full_text():
    text = render_license("mit", "Ada Lovelace", 2031)
    out = format_report("mit", "Ada Lovelace", 2031, text)
    assert out.startswith("license: MIT\nholder:  Ada Lovelace\nyear:    2031\n")
    assert "Permission is hereby granted" in out


def test_format_report_notes_written_path(tmp_path):
    target = tmp_path / "LICENSE"
    info = write_license(target, "apache-2.0", "X", 2026)
    out = format_report("apache-2.0", "X", 2026,
                        render_license("apache-2.0", "X", 2026),
                        written_to=info["path"])
    assert f"written: {target}" in out


def test_cli_prints_mit_to_stdout(capsys):
    from contribpilot.cli import main
    assert main(["license-add", "mit", "--holder", "Ada Lovelace",
                 "--year", "2031"]) == 0
    out = capsys.readouterr().out
    assert "Copyright (c) 2031 Ada Lovelace" in out
    assert "Permission is hereby granted" in out


def test_cli_apache_alias_and_json(capsys):
    from contribpilot.cli import main
    assert main(["license-add", "apache", "--holder", "Ada Lovelace",
                 "--year", "2031", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["license"] == "apache-2.0"
    assert data["holder"] == "Ada Lovelace"
    assert data["year"] == 2031
    assert "Copyright 2031 Ada Lovelace" in data["text"]
    assert "Apache License" in data["text"]


def test_cli_writes_file_and_refuses_second_write(tmp_path, capsys):
    from contribpilot.cli import main
    target = tmp_path / "LICENSE"
    assert main(["license-add", "mit", "--holder", "X", "--year", "2026",
                 "--output", str(target)]) == 0
    out = capsys.readouterr().out
    assert f"Wrote {target}" in out
    assert "Permission is hereby granted" not in out  # file mode: short confirmation only
    assert target.read_text() == render_license("mit", "X", 2026)
    assert main(["license-add", "mit", "--holder", "X", "--year", "2026",
                 "--output", str(target)]) == 1
    assert "already exists" in capsys.readouterr().err


def test_cli_unknown_license_and_missing_holder_fail(capsys):
    from contribpilot.cli import main
    assert main(["license-add", "gpl-3.0", "--holder", "X"]) == 1
    assert "unknown license" in capsys.readouterr().err
    assert main(["license-add", "mit"]) == 1  # --holder is required
