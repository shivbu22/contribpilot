"""streak: report claim/contribution streaks and totals from the claim tracker.

The claim tracker (``~/.contribpilot.json``, or ``$CONTRIBPILOT_HOME``) is the
record of every issue you claimed with ``contribpilot claim``. This module
turns it into the numbers that keep a contribution habit honest:

- totals: how many claims, broken down by status (claimed / merged / ...)
- current streak: consecutive days with at least one claim, ending today
  (or yesterday, if you haven't claimed anything yet today)
- longest streak: the best consecutive-day run on record

A claim counts toward a streak on the day in its ``claimed_at`` date
(``YYYY-MM-DD``; a ``date`` field or an ISO datetime are also accepted).
Claims recorded before dates were stamped have no date: they still count
in the totals, but they can't count toward a streak, and the report says
so instead of silently dropping them. Fully testable offline — pass a
claims list or a ``--file``::

    contribpilot streak
    contribpilot streak --file claims.json --json
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

from .tracker import _path as _tracker_path


def _claim_date(claim: dict) -> date | None:
    """The day a claim was made, or None when the claim carries no usable date."""
    raw = claim.get("claimed_at") or claim.get("date")
    if not raw or not isinstance(raw, str):
        return None
    try:
        return date.fromisoformat(raw.strip()[:10])
    except ValueError:
        return None


def _runs(sorted_days: list[date]) -> list[int]:
    """Lengths of every run of consecutive days in a sorted day list."""
    runs: list[int] = []
    run = 0
    prev: date | None = None
    for day in sorted_days:
        if prev is not None and day == prev + timedelta(days=1):
            run += 1
        else:
            if run:
                runs.append(run)
            run = 1
        prev = day
    if run:
        runs.append(run)
    return runs


def compute_streaks(days: set[date], today: date | None = None) -> tuple[int, int]:
    """Return (current_streak, longest_streak) for a set of active days.

    Current streak counts back from today; if today has no claim yet, it
    counts back from yesterday. A gap of a day or more resets it to 0.
    """
    today = today or date.today()
    if not days:
        return 0, 0
    ordered = sorted(days)
    longest = max(_runs(ordered), default=0)
    # Walk back from the most recent active day that could still be live.
    anchor = today if today in days else today - timedelta(days=1)
    if anchor not in days:
        return 0, longest
    current = 0
    day = anchor
    while day in days:
        current += 1
        day -= timedelta(days=1)
    return current, longest


@dataclass
class StreakReport:
    total: int = 0
    by_status: dict[str, int] = field(default_factory=dict)
    dated: int = 0
    undated: int = 0
    active_days: int = 0
    current_streak: int = 0
    longest_streak: int = 0
    first_date: str | None = None
    last_date: str | None = None

    def as_dict(self) -> dict:
        return {
            "total": self.total,
            "by_status": dict(self.by_status),
            "dated": self.dated,
            "undated": self.undated,
            "active_days": self.active_days,
            "current_streak": self.current_streak,
            "longest_streak": self.longest_streak,
            "first_date": self.first_date,
            "last_date": self.last_date,
        }


def build_report(claims: list[dict], today: date | None = None) -> StreakReport:
    """Summarise a claims list into totals and streaks."""
    today = today or date.today()
    by_status: dict[str, int] = {}
    days: set[date] = set()
    undated = 0
    for claim in claims:
        status = str(claim.get("status") or "claimed").strip().lower()
        by_status[status] = by_status.get(status, 0) + 1
        day = _claim_date(claim)
        if day is None:
            undated += 1
        else:
            days.add(day)
    current, longest = compute_streaks(days, today)
    ordered = sorted(days)
    return StreakReport(
        total=len(claims),
        by_status=by_status,
        dated=sum(1 for c in claims if _claim_date(c) is not None),
        undated=undated,
        active_days=len(days),
        current_streak=current,
        longest_streak=longest,
        first_date=ordered[0].isoformat() if ordered else None,
        last_date=ordered[-1].isoformat() if ordered else None,
    )


def load_claims(path: str | Path | None = None) -> list[dict]:
    """Load claims from a tracker file (default: the live claim tracker)."""
    p = Path(path) if path else _tracker_path()
    if not p.exists():
        return []
    data = json.loads(p.read_text())
    if not isinstance(data, list):
        raise ValueError(f"{p}: tracker file must hold a JSON list of claims")
    return [c for c in data if isinstance(c, dict)]


def format_report(report: StreakReport) -> str:
    """Human-readable one-screen summary."""
    if report.total == 0:
        return ("No claims yet. Run: contribpilot find, then "
                "contribpilot claim <issue-url> to start your streak.")
    lines = [
        f"Claims: {report.total} total "
        f"({', '.join(f'{n} {s}' for s, n in sorted(report.by_status.items()))})",
        f"Current streak: {report.current_streak} day(s)",
        f"Longest streak: {report.longest_streak} day(s)",
        f"Active days: {report.active_days}"
        + (f" (first {report.first_date}, latest {report.last_date})"
           if report.first_date else ""),
    ]
    if report.undated:
        lines.append(
            f"Note: {report.undated} claim(s) have no date recorded, so they "
            "count in the totals but not in streaks. New claims are dated "
            "automatically.")
    return "\n".join(lines)
