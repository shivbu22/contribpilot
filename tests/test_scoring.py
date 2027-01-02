from datetime import datetime, timezone
from contribpilot.scoring import Issue, score_issue, rank
from contribpilot.github_client import DEMO_ISSUES

NOW = datetime(2026, 11, 28, tzinfo=timezone.utc)

def test_beginner_issue_scores_high():
    i = Issue(title="x", url="u", repo="a/b", labels=["good first issue"], comments=1,
              created_at="2026-11-20T10:00:00Z", updated_at="2026-11-27T10:00:00Z",
              repo_stars=2000, body="detailed " * 30)
    s, _ = score_issue(i, NOW)
    assert s >= 80

def test_crowded_assigned_issue_scores_low():
    i = Issue(title="x", url="u", repo="a/b", labels=[], assignees=2, comments=40,
              created_at="2025-01-01T10:00:00Z", updated_at="2026-01-01T10:00:00Z", repo_stars=90000, body="x")
    s, _ = score_issue(i, NOW)
    assert s < 30

def test_demo_ranking_puts_easiest_first():
    ranked = rank(DEMO_ISSUES, NOW)
    assert ranked[0][0].title.startswith("Fix typo")
    assert ranked[-1][0].title.startswith("Refactor")

def test_score_capped_at_100():
    i = Issue(title="x", url="u", repo="a/b", labels=["good first issue"], comments=0,
              created_at="2026-11-20T10:00:00Z", updated_at="2026-11-27T10:00:00Z",
              repo_stars=500, body="detailed " * 50)
    s, _ = score_issue(i, NOW)
    assert s <= 100

from contribpilot.scoring import select_diverse

def _ranked(specs):
    # specs: list of (repo, score) already in rank order
    return [(Issue(title=f"t{n}", url=f"u{n}", repo=repo), score, [])
            for n, (repo, score) in enumerate(specs)]

def test_select_diverse_caps_one_repo_flooding_the_list():
    ranked = _ranked([("a/a", 90)] + [("b/b", 80)] * 5 +
                     [(f"r{n}/r{n}", 70) for n in range(7)])
    picked = select_diverse(ranked, limit=10, per_repo=2)
    assert len(picked) == 10
    assert sum(1 for i, _, _ in picked if i.repo == "b/b") == 2
    assert picked[0][0].repo == "a/a"  # top pick never changes

def test_select_diverse_backfills_when_pool_has_few_repos():
    ranked = _ranked([("a/a", 90), ("a/a", 85), ("a/a", 80), ("b/b", 70)])
    picked = select_diverse(ranked, limit=4, per_repo=2)
    assert [s for _, s, _ in picked] == [90, 85, 80, 70]

def test_select_diverse_preserves_rank_order_and_limit():
    ranked = _ranked([(f"r{n}/r{n}", 100 - n) for n in range(15)])
    picked = select_diverse(ranked, limit=10, per_repo=2)
    assert [s for _, s, _ in picked] == list(range(100, 90, -1))

# --- per-owner cap (2026-12-24: 5 of 10 from neul-labs across 4 repos) ---

def test_select_diverse_caps_one_owner_across_repos():
    # Each repo is within per_repo=2, but one owner still floods the list.
    ranked = _ranked([("org/a", 90), ("org/a", 89), ("org/b", 88),
                      ("org/c", 87), ("org/d", 86)] +
                     [(f"r{n}/r{n}", 80 - n) for n in range(7)])
    picked = select_diverse(ranked, limit=10, per_repo=2)
    assert len(picked) == 10
    assert sum(1 for i, _, _ in picked
               if i.repo.startswith("org/")) == 3
    assert picked[0][0].repo == "org/a"  # top pick never changes

def test_select_diverse_owner_cap_backfills_on_quiet_day():
    ranked = _ranked([("org/a", 90), ("org/b", 89), ("org/c", 88),
                      ("org/d", 87), ("org/e", 86)])
    picked = select_diverse(ranked, limit=5, per_repo=2)
    assert [s for _, s, _ in picked] == [90, 89, 88, 87, 86]

def test_select_diverse_owner_cap_can_be_disabled():
    ranked = _ranked([(f"org/{c}", 90 - n) for n, c in enumerate("abcde")] +
                     [(f"r{n}/r{n}", 80 - n) for n in range(5)])
    picked = select_diverse(ranked, limit=10, per_repo=2, per_owner=None)
    assert sum(1 for i, _, _ in picked
               if i.repo.startswith("org/")) == 5

def test_select_diverse_owner_match_is_case_insensitive():
    ranked = _ranked([("Org/a", 90), ("org/b", 89), ("ORG/c", 88),
                      ("oRg/d", 87)] +
                     [(f"r{n}/r{n}", 80 - n) for n in range(7)])
    picked = select_diverse(ranked, limit=10, per_repo=2)
    assert sum(1 for i, _, _ in picked
               if i.repo.lower().startswith("org/")) == 3

def _tied(url, comments=1, updated="2026-11-27T10:00:00Z"):
    # Every variant scores the same: unassigned, beginner label,
    # <=3 comments, active <=7d, 2-60d old, detailed body.
    return Issue(title=url, url=url, repo="a/b", labels=["good first issue"],
                 comments=comments, created_at="2026-11-20T10:00:00Z",
                 updated_at=updated, body="detailed " * 30)

def test_rank_tie_breaks_toward_fewer_comments():
    busy, quiet = _tied("u-busy", comments=3), _tied("u-quiet", comments=0)
    assert score_issue(busy, NOW)[0] == score_issue(quiet, NOW)[0]
    assert [i.url for i, _, _ in rank([busy, quiet], NOW)] == ["u-quiet", "u-busy"]

def test_rank_tie_breaks_toward_recently_updated():
    stale = _tied("u-stale", updated="2026-11-22T10:00:00Z")
    fresh = _tied("u-fresh", updated="2026-11-27T10:00:00Z")
    assert score_issue(stale, NOW)[0] == score_issue(fresh, NOW)[0]
    assert [i.url for i, _, _ in rank([stale, fresh], NOW)] == ["u-fresh", "u-stale"]

def test_rank_fully_tied_is_input_order_independent():
    a, b = _tied("u-a"), _tied("u-b")
    forward = [i.url for i, _, _ in rank([a, b], NOW)]
    backward = [i.url for i, _, _ in rank([b, a], NOW)]
    assert forward == backward == ["u-a", "u-b"]

from contribpilot.scoring import find_competing_prs

def _strong(linked_prs=0):
    return Issue(title="Add dark mode toggle", url="u", repo="a/b",
                 labels=["good first issue"], comments=1,
                 created_at="2026-11-20T10:00:00Z",
                 updated_at="2026-11-27T10:00:00Z", repo_stars=500,
                 body="detailed " * 30, linked_prs=linked_prs)

def test_linked_prs_penalise_score():
    base, _ = score_issue(_strong(0), NOW)
    one, reasons1 = score_issue(_strong(1), NOW)
    two, reasons2 = score_issue(_strong(2), NOW)
    assert one == base - 10 and "1 competing PR (-10)" in reasons1
    assert two == base - 20 and "2 competing PRs (-20)" in reasons2

def test_linked_prs_penalty_never_below_zero():
    i = Issue(title="x", url="u", repo="a/b", assignees=2, comments=40,
              created_at="2025-01-01T10:00:00Z", updated_at="2026-01-01T10:00:00Z",
              repo_stars=90000, body="x", linked_prs=5)
    s, _ = score_issue(i, NOW)
    assert 0 <= s < 30

def test_find_competing_prs_word_overlap():
    prs = ["Add dark mode toggle to settings", "Fix typo in README",
           "settings page dark mode styling"]
    hits = find_competing_prs("Add dark mode toggle to settings page", prs)
    assert hits == ["Add dark mode toggle to settings",
                    "settings page dark mode styling"]

def test_find_competing_prs_issue_number_reference():
    prs = ["Fix pose release hard cut #263", "Unrelated cleanup #2630",
           "Pose release transition work"]
    hits = find_competing_prs("Pose release has no transition", prs,
                              issue_number=263)
    assert "Fix pose release hard cut #263" in hits
    assert "Unrelated cleanup #2630" not in hits

def test_find_competing_prs_ignores_stopwords_and_short_words():
    assert find_competing_prs("Fix the bug", ["Fix the bug in parser"]) == []
    assert find_competing_prs("Add dark mode", []) == []
    assert find_competing_prs("Add dark mode", None) == []

from contribpilot.scoring import median_response_hours

def test_fast_maintainer_response_boosts_score():
    base, _ = score_issue(_strong(0), NOW)
    fast = _strong(0); fast.maintainer_response_hours = 12
    score, reasons = score_issue(fast, NOW)
    assert score == min(100, base + 5)
    assert "maintainer responds within a day (+5)" in reasons

def test_slow_maintainer_response_penalises_score():
    base, _ = score_issue(_strong(0), NOW)
    slow = _strong(0); slow.maintainer_response_hours = 24 * 20
    score, reasons = score_issue(slow, NOW)
    assert score == base - 10
    assert "maintainer response over 2 weeks (-10)" in reasons
    unknown = _strong(0)
    assert score_issue(unknown, NOW)[0] == base  # unknown = no effect

def test_median_response_hours_ignores_bad_pairs():
    samples = [("2026-11-20T10:00:00Z", "2026-11-20T22:00:00Z"),   # 12h
               ("2026-11-20T10:00:00Z", "2026-11-22T10:00:00Z"),   # 48h
               ("2026-11-20T10:00:00Z", "2026-11-21T10:00:00Z"),   # 24h
               ("bogus", "2026-11-21T10:00:00Z"),
               ("2026-11-21T10:00:00Z", "2026-11-20T10:00:00Z")]   # negative
    assert median_response_hours(samples) == 24
    assert median_response_hours([]) is None
    assert median_response_hours(None) is None

from contribpilot.scoring import find_claim_comments

def test_find_claim_comments_matches_claims():
    bodies = ["Hi, I'd like to work on this. I'll open a draft PR shortly.",
              "I'm working on this now",
              "Can I take this?",
              "Please assign this to me",
              "/assign",
              "Thanks, this looks like a good first issue!"]
    hits = find_claim_comments(bodies)
    assert len(hits) == 5
    assert bodies[-1] not in hits

def test_find_claim_comments_ignores_questions_and_withdrawals():
    bodies = ["Is anyone working on this?",
              "Anyone want to take this?",
              "Sorry, I'm no longer working on this — unassign me please",
              "I can't work on this after all"]
    assert find_claim_comments(bodies) == []
    assert find_claim_comments(None) == []

def test_claim_comments_penalise_score():
    base, _ = score_issue(_strong(0), NOW)
    one = _strong(0); one.claim_comments = 1
    score, reasons = score_issue(one, NOW)
    assert score == base - 15 and "claimed in comments (-15)" in reasons
    two = _strong(0); two.claim_comments = 3
    score, reasons = score_issue(two, NOW)
    assert score == base - 25
    assert "claimed by 3 commenters (-25)" in reasons

def test_find_claim_comments_matches_more_phrasings():
    bodies = ["Let me take this",
              "Assign to me please",
              "Working on this now!",
              "I will pick this up",
              "Happy to take this on",
              "I can take this one"]
    assert find_claim_comments(bodies) == bodies

def test_find_claim_comments_negation_elsewhere_is_not_withdrawal():
    # A negation about something else must not suppress a real claim.
    bodies = ["Not sure yet, but I'll work on this",
              "I cannot reproduce it, but I can take this",
              "No longer blocked - I will take this"]
    assert find_claim_comments(bodies) == bodies

def test_find_claim_comments_still_ignores_real_withdrawals():
    bodies = ["I stopped working on this, sorry",
              "Dropping this one - no time this week",
              "Unable to continue with this, please unassign"]
    assert find_claim_comments(bodies) == []

def test_find_claim_comments_ignores_prompts_and_lookalikes():
    bodies = ["Anyone want to take this?",
              "Let me know if this needs work",
              "Happy to review a PR for this"]
    assert find_claim_comments(bodies) == []

def test_new_claim_phrasing_penalises_score():
    base, _ = score_issue(_strong(0), NOW)
    issue = _strong(0)
    issue.claim_comments = len(find_claim_comments(["Let me take this"]))
    score, reasons = score_issue(issue, NOW)
    assert score == base - 15 and "claimed in comments (-15)" in reasons

# --- beginner-label normalisation (2026-12-27) ---
from contribpilot.scoring import beginner_labels

def test_beginner_labels_recognise_spelling_variants():
    labels = ["help-wanted", "Beginner-Friendly", "first-timers-only",
              "up_for_grabs", "difficulty: easy", "good first issue 🌱",
              "type: good first issue", "bug"]
    assert beginner_labels(labels) == labels[:-1]

def test_beginner_labels_reject_lookalikes():
    assert beginner_labels(["difficulty: hard", "not beginner friendly",
                            "good first issue discussion",
                            "help wanted: urgent"]) == []

def test_beginner_label_variant_scores_the_bonus():
    plain = Issue(title="x", url="u", repo="a/b", labels=["bug"],
                  comments=1, created_at="2026-11-20T10:00:00Z",
                  updated_at="2026-11-27T10:00:00Z", body="detailed " * 30)
    variant = Issue(title="x", url="u", repo="a/b",
                    labels=["first-timers-only"], comments=1,
                    created_at="2026-11-20T10:00:00Z",
                    updated_at="2026-11-27T10:00:00Z", body="detailed " * 30)
    base, _ = score_issue(plain, NOW)
    score, reasons = score_issue(variant, NOW)
    assert score == base + 20 and "beginner label (+20)" in reasons


# --- translation-language penalty (2026-12-29) ---
from contribpilot.scoring import translation_language

def test_translation_language_detects_target():
    assert translation_language(
        "Translate the installation guide into Portuguese") == "portuguese"
    assert translation_language("Add Japanese translation for README") == "japanese"
    assert translation_language("[i18n] Spanish translation of the docs") == "spanish"
    assert translation_language("Translate README to Hindi") == "hindi"

def test_translation_language_ignores_code_work():
    assert translation_language("Fix translation cache key collision") is None
    assert translation_language("Translate coordinates to screen space") is None
    assert translation_language("Add dark mode toggle") is None

def test_unknown_language_translation_penalised():
    base, _ = score_issue(_strong(0), NOW)
    issue = _strong(0)
    issue.title = "Translate the installation guide into Portuguese"
    score, reasons = score_issue(issue, NOW)
    assert score == base - 20
    assert any("portuguese" in r and "-20" in r for r in reasons)

def test_known_language_and_opt_out_not_penalised():
    base, _ = score_issue(_strong(0), NOW)
    hindi = _strong(0); hindi.title = "Translate README into Hindi"
    assert score_issue(hindi, NOW)[0] == base
    pt = _strong(0); pt.title = "Translate README into Portuguese"
    assert score_issue(pt, NOW, known_languages=("english", "portuguese"))[0] == base
    assert score_issue(pt, NOW, known_languages=None)[0] == base


# --- required-language penalty (2026-12-31) ---
from contribpilot.scoring import required_language

def test_required_language_detects_language_content():
    assert required_language(
        "[Docs/Corpus] Add Chinese prompt-injection heuristics, "
        "README_ZH.md, and benign Chinese resume controls") == "chinese"
    assert required_language("Add Japanese examples to the guide") == "japanese"
    assert required_language("Add support for Korean") == "korean"
    assert required_language("Write a Spanish user guide") == "spanish"

def test_required_language_detects_localised_readme():
    assert required_language("Create README_ZH.md") == "chinese"
    assert required_language("Add README.pt-BR.md") == "portuguese"
    assert required_language("Update README.md screenshots") is None

def test_required_language_ignores_code_work():
    assert required_language("Fix Chinese character encoding bug") is None
    assert required_language("Add Japanese date formatting") is None
    assert required_language("Add dark mode toggle") is None

def test_unknown_language_content_penalised():
    base, _ = score_issue(_strong(0), NOW)
    issue = _strong(0)
    issue.title = "Add Chinese prompt-injection heuristics and README_ZH.md"
    score, reasons = score_issue(issue, NOW)
    assert score == base - 20
    assert any("chinese" in r and "-20" in r for r in reasons)
    hindi = _strong(0); hindi.title = "Add Hindi examples to the guide"
    assert score_issue(hindi, NOW)[0] == base


# --- domain-expert penalty (2027-01-02) ---
from contribpilot.scoring import domain_expert_requirement

def test_domain_expert_requirement_detects_explicit_need():
    assert domain_expert_requirement(
        "`nextflow`: review its 5 test prompts",
        "they stay out until a person who knows bioinformatics "
        "pipelines has read them. No code needed."
    ) == "bioinformatics pipelines"
    assert domain_expert_requirement(
        "Review the rules", "We need a domain expert in tax law.") == "tax law"
    assert domain_expert_requirement(
        "x", "Expertise in signal processing is required.") == "signal processing"
    assert domain_expert_requirement(
        "x", "This needs a kubernetes expert to review.") == "kubernetes"

def test_domain_expert_requirement_ignores_code_work():
    assert domain_expert_requirement("Fix expert-system rule parser") is None
    assert domain_expert_requirement("Add domain model validation") is None
    assert domain_expert_requirement(
        "Give a clear message when a planet can't be written",
        "If the output folder can't be made, it ends in a traceback.") is None

def test_domain_expert_issue_penalised():
    base, _ = score_issue(_strong(0), NOW)
    issue = _strong(0)
    issue.body = ("detailed " * 30 +
                  "until a person who knows bioinformatics pipelines "
                  "has read them.")
    score, reasons = score_issue(issue, NOW)
    assert score == base - 20
    assert any("bioinformatics pipelines expert" in r and "-20" in r
               for r in reasons)

def test_known_domain_and_opt_out_not_penalised():
    base, _ = score_issue(_strong(0), NOW)
    issue = _strong(0)
    issue.body = ("detailed " * 30 +
                  "until a person who knows bioinformatics pipelines "
                  "has read them.")
    assert score_issue(issue, NOW,
                       known_domains=("bioinformatics",))[0] == base
    assert score_issue(issue, NOW, known_domains=None)[0] == base
