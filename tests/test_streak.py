import json
from datetime import date

import pytest

from contribpilot.cli import main
from contribpilot.streak import (
    StreakReport, _claim_date, build_report, compute_streaks, format_report,
    load_claims,
)
from contribpilot.tracker import add_claim, list_claims

TODAY = date(2026, 12, 6)


def claim(url, **kw):
    c = {"url": url, "status": "claimed"}
    c.update(kw)
    return c


# --- _claim_date -----------------------------------------------------------

def test_claim_date_reads_claimed_at():
    assert _claim_date(claim("u", claimed_at="2026-12-05")) == date(2026, 12, 5)


def test_claim_date_falls_back_to_date_field():
    assert _claim_date(claim("u", date="2026-11-30")) == date(2026, 11, 30)


def test_claim_date_accepts_iso_datetime():
    assert _claim_date(claim("u", claimed_at="2026-12-05T10:30:00Z")) == date(2026, 12, 5)


def test_claim_date_rejects_garbage_and_missing():
    assert _claim_date(claim("u", claimed_at="not-a-date")) is None
    assert _claim_date(claim("u")) is None
    assert _claim_date(claim("u", claimed_at=20261205)) is None


# --- compute_streaks -------------------------------------------------------

def test_streaks_empty():
    assert compute_streaks(set(), TODAY) == (0, 0)


def test_streaks_run_ending_today():
    days = {date(2026, 12, 4), date(2026, 12, 5), date(2026, 12, 6)}
    assert compute_streaks(days, TODAY) == (3, 3)


def test_streaks_run_ending_yesterday_still_current():
    days = {date(2026, 12, 4), date(2026, 12, 5)}
    assert compute_streaks(days, TODAY) == (2, 2)


def test_streaks_gap_resets_current_but_keeps_longest():
    days = {date(2026, 12, 1), date(2026, 12, 2), date(2026, 12, 3),
            date(2026, 12, 4)}
    assert compute_streaks(days, TODAY) == (0, 4)


def test_streaks_yesterday_only_counts_as_current_one():
    days = {date(2026, 12, 1), date(2026, 12, 2), date(2026, 12, 3),
            date(2026, 12, 5)}
    assert compute_streaks(days, TODAY) == (1, 3)


def test_streaks_longest_beats_current():
    days = {date(2026, 11, 28), date(2026, 11, 29), date(2026, 11, 30),
            date(2026, 12, 1), date(2026, 12, 6)}
    assert compute_streaks(days, TODAY) == (1, 4)


def test_streaks_single_day_today():
    assert compute_streaks({TODAY}, TODAY) == (1, 1)


# --- build_report ----------------------------------------------------------

def test_report_totals_by_status_and_dates():
    claims = [
        claim("a", claimed_at="2026-12-04"),
        claim("b", claimed_at="2026-12-05", status="merged"),
        claim("c", claimed_at="2026-12-06"),
    ]
    r = build_report(claims, TODAY)
    assert r.total == 3
    assert r.by_status == {"claimed": 2, "merged": 1}
    assert (r.current_streak, r.longest_streak) == (3, 3)
    assert r.active_days == 3
    assert r.first_date == "2026-12-04" and r.last_date == "2026-12-06"
    assert r.dated == 3 and r.undated == 0


def test_report_undated_claims_count_in_totals_not_streaks():
    claims = [claim("a"), claim("b", claimed_at="2026-12-06")]
    r = build_report(claims, TODAY)
    assert r.total == 2 and r.undated == 1 and r.dated == 1
    assert (r.current_streak, r.longest_streak) == (1, 1)


def test_report_status_normalised_and_missing_defaults_to_claimed():
    claims = [{"url": "a", "status": "Merged", "claimed_at": "2026-12-06"},
              {"url": "b", "claimed_at": "2026-12-06"}]
    r = build_report(claims, TODAY)
    assert r.by_status == {"merged": 1, "claimed": 1}


def test_report_empty():
    r = build_report([], TODAY)
    assert r.total == 0 and r.current_streak == 0 and r.longest_streak == 0
    assert r.first_date is None and r.last_date is None


def test_report_same_day_twice_counts_once_for_streak():
    claims = [claim("a", claimed_at="2026-12-06"),
              claim("b", claimed_at="2026-12-06")]
    r = build_report(claims, TODAY)
    assert r.total == 2 and r.active_days == 1
    assert (r.current_streak, r.longest_streak) == (1, 1)


# --- load_claims -----------------------------------------------------------

def test_load_claims_missing_file_is_empty(tmp_path):
    assert load_claims(tmp_path / "nope.json") == []


def test_load_claims_round_trip_and_skips_non_dicts(tmp_path):
    p = tmp_path / "claims.json"
    p.write_text(json.dumps([claim("a", claimed_at="2026-12-06"), "junk", 7]))
    assert load_claims(p) == [claim("a", claimed_at="2026-12-06")]


def test_load_claims_rejects_non_list(tmp_path):
    p = tmp_path / "claims.json"
    p.write_text(json.dumps({"url": "a"}))
    with pytest.raises(ValueError):
        load_claims(p)


# --- format_report ---------------------------------------------------------

def test_format_report_empty_points_at_find():
    assert "No claims yet" in format_report(StreakReport())


def test_format_report_shows_totals_streaks_and_undated_note():
    r = build_report([claim("a"), claim("b", claimed_at="2026-12-06")], TODAY)
    text = format_report(r)
    assert "Claims: 2 total" in text
    assert "Current streak: 1 day(s)" in text
    assert "Longest streak: 1 day(s)" in text
    assert "1 claim(s) have no date recorded" in text


# --- tracker date stamping -------------------------------------------------

def test_add_claim_stamps_today(monkeypatch, tmp_path):
    monkeypatch.setenv("CONTRIBPILOT_HOME", str(tmp_path / "claims.json"))
    add_claim("https://github.com/example/x/issues/1", note="first")
    stored = list_claims()
    assert len(stored) == 1
    assert stored[0]["claimed_at"] == date.today().isoformat()
    assert stored[0]["status"] == "claimed"


# --- CLI -------------------------------------------------------------------

def test_cli_streak_json_from_file(tmp_path, capsys):
    p = tmp_path / "claims.json"
    p.write_text(json.dumps([
        claim("a", claimed_at="2026-12-05"),
        claim("b", claimed_at="2026-12-06"),
    ]))
    assert main(["streak", "--file", str(p), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["total"] == 2 and data["active_days"] == 2


def test_cli_streak_missing_tracker_is_not_an_error(capsys):
    assert main(["streak", "--file", "/nonexistent/claims.json"]) == 0
    assert "No claims yet" in capsys.readouterr().out
