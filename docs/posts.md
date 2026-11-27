# Launch post templates (edit into your own voice before posting — do not copy-paste as-is)

## Show HN
Title: Show HN: ContribPilot – find GitHub issues ranked by merge probability, not stars
Body: I kept picking "good first issues" in huge repos and never getting merged — someone else was always already on it. So I built a tiny stdlib-only CLI that scores issues by whether they're unassigned, low-comment, recently active, and in a repo sized 100-10k stars, and explains the score. It also runs as a daily GitHub Action digest. Demo runs with no token: `python -m contribpilot find --demo`. Feedback welcome, especially on the scoring weights.

## Reddit r/SideProject
Title: I built a CLI that ranks open-source issues by "can I actually get this merged?"
Body: story version of the above + screenshot of demo output + what you learned building it.

## dev.to article outline
Title: GitHub ranks good first issues by stars. That's why your PRs don't get merged.
Sections: the 3 failed PR attempts (use your real ones), the signals that actually predict a merge, the scoring table, how to run it, what merged after switching.
