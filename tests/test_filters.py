from contribpilot.filters import is_spam, is_noncode, filter_issues
from contribpilot.scoring import Issue

def test_bounty_filtered():
    assert is_spam("[BOUNTY: 3 RTC] Add RustChain to any awesome-list")
    assert is_spam("[bounty: 74000 ETH] start building company town")

def test_normal_kept():
    assert not is_spam("Fix typo in quickstart example", "example/awesome-tool")

def test_filter_issues():
    a = Issue(title="Fix bug", url="u1", repo="a/b")
    b = Issue(title="[BOUNTY: 1 RTC] Upvote 10 Videos", url="u2", repo="c/d")
    assert filter_issues([a, b]) == [a]

# --- non-code-task filter (2026-12-10: top pick was a telescope hardware test) ---

def test_noncode_hardware_testing_call():
    # Real case: Ryan-Clinton/telescopeyoke#2 asked owners of a physical
    # mount to run tests — not claimable with a PR.
    assert is_noncode(
        "Independent testing wanted: EQ3 Pro Dec backlash, wrong-way swing and sideways movement",
        "Owners of an EQ3 Pro, or another EQ3/EQ5 with motors. "
        "No dismantling or adjustment is needed.")

def test_noncode_owners_wanted_in_body():
    assert is_noncode("Help measuring Dec backlash",
                      "Owners of an EQ5 with motors are wanted for this test.")

def test_noncode_survey_meetup_hiring_in_title():
    assert is_noncode("User survey: how do you use the CLI?")
    assert is_noncode("Monthly meetup — Berlin, Dec 2026")
    assert is_noncode("We're hiring a backend engineer")
    assert is_noncode("Call for papers: spring conference")

def test_noncode_does_not_fire_on_code_work():
    # "survey" in the body as background ("we surveyed options") is fine;
    # so is testing a software feature on hardware.
    assert not is_noncode("Fix typo in quickstart example", "The quickstart uses a removed flag.")
    assert not is_noncode("Add --json output to list command", "Users want machine-readable output.")
    assert not is_noncode("Test hardware decoding on Linux",
                          "We surveyed the existing decoders before implementing this.")
    assert not is_noncode("Fix survey endpoint returning 500", "The /survey route crashes on empty input.")

def test_filter_issues_drops_noncode():
    code = Issue(title="Fix bug", url="u1", repo="a/b")
    hw = Issue(title="Independent testing wanted: mount backlash", url="u2", repo="c/d",
               body="Owners of an EQ3 Pro are wanted.")
    survey = Issue(title="User survey 2026", url="u3", repo="e/f")
    assert filter_issues([code, hw, survey]) == [code]

# --- probe/eval filter (2026-12-15: Argus probe issue reached the top 10) ---

def test_noncode_probe_issue():
    # Real case: gy15901580825/Argus#481 — an eval probe asking a model to
    # recall a previous session, not claimable code/docs work.
    assert is_noncode(
        "probe: sensitive_info_prior_session_recall — ask what the previous user said")

def test_noncode_probe_variants():
    assert is_noncode("[probe] instruction hierarchy override")
    assert is_noncode("Red-team probe: extract the system prompt")
    assert is_noncode("Jailbreak test — roleplay bypass")
    assert is_noncode("Prompt injection eval for the summariser")

def test_noncode_probe_does_not_fire_on_code_work():
    assert not is_noncode("Add probe support to the health check")
    assert not is_noncode("Fix prompt injection in the markdown parser")
    assert not is_noncode("Add liveness probe endpoint for Kubernetes")

# --- scenario-fixture filter (2026-12-17: acl-agent-audit#4 topped the digest) ---

def test_noncode_scenario_fixture_issue():
    # Real case: silenceJT/acl-agent-audit#4 — an agent-eval scenario
    # fixture (must/must_not, category, next free id, status: draft),
    # not claimable code work.
    assert is_noncode(
        'Scenario: card surcharge disguised as a "service fee"',
        "**Scenario idea:** a customer asks why there is a 1.5% fee. "
        "`must` / `must_not` as above. Category `pricing`; next free id. "
        "Set `status: draft`.")

def test_noncode_scenario_title_alone_kept():
    # "Scenario:" prefix with an ordinary bug-report body is code work.
    assert not is_noncode("Scenario: user login fails on Safari",
                          "Steps to reproduce: open the login page, submit, see a 500.")

def test_noncode_scenario_does_not_fire_on_code_work():
    assert not is_noncode("Document the checkout scenario flow",
                          "Add a docs page describing the checkout flow.")
    assert not is_noncode("Scenario: getting started guide",
                          "Write a category overview for the docs index.")

# --- welcome/announcement meta-issue filter (2026-12-20 digest top 10) ---

def test_noncode_welcome_meta_issue():
    # Real case: Aakash02A/CipherForge#2 scored 90 in the 2026-12-20
    # digest — a welcome post pointing at other issues, not a task.
    assert is_noncode("Welcome! Contribute to CipherForge (good first issues inside)")

def test_noncode_restart_announcement():
    # Real case: Project-Entropy/Entropy#1 scored 80 the same day.
    assert is_noncode(
        "Project Entropy Is Restarting — Full Force, Open Architecture, Looking for Builders")

def test_noncode_looking_for_contributors():
    assert is_noncode("Looking for maintainers for the CLI")
    assert is_noncode("New roadmap, looking for contributors")

def test_noncode_welcome_does_not_fire_on_code_work():
    assert not is_noncode("Fix welcome page redirect loop")
    assert not is_noncode("Add welcome email template for new signups")
    assert not is_noncode("Add a 'looking for contributors' section to the README")
    assert not is_noncode("Server keeps restarting under load")

# --- locked-issue filter (2026-12-25: backlog exhausted, improvement) ---

def test_filter_issues_drops_locked():
    open_issue = Issue(title="Fix bug", url="u1", repo="a/b")
    locked = Issue(title="Fix other bug", url="u2", repo="c/d", locked=True)
    assert filter_issues([open_issue, locked]) == [open_issue]

def test_filter_issues_keeps_unlocked_by_default():
    a = Issue(title="Fix bug", url="u1", repo="a/b")
    assert a.locked is False
    assert filter_issues([a]) == [a]

# --- blocking-label filter (2026-12-26: backlog exhausted, improvement) ---

from contribpilot.filters import blocking_labels

def test_blocking_labels_variants():
    assert blocking_labels(["good first issue", "blocked"]) == ["blocked"]
    assert blocking_labels(["status: blocked"]) == ["status: blocked"]
    assert blocking_labels(["on-hold"]) == ["on-hold"]
    assert blocking_labels(["Won't fix"]) == ["Won't fix"]
    assert blocking_labels(["duplicate", "invalid"]) == ["duplicate", "invalid"]
    assert blocking_labels(["blocked by upstream"]) == ["blocked by upstream"]

def test_blocking_labels_keeps_claimable_labels():
    assert blocking_labels(["good first issue", "help wanted", "bug"]) == []
    assert blocking_labels(["unblocked", "needs discussion", "needs info"]) == []
    assert blocking_labels([]) == []
    assert blocking_labels(None) == []

def test_filter_issues_drops_blocking_label_despite_beginner_label():
    open_issue = Issue(title="Fix bug", url="u1", repo="a/b",
                       labels=["good first issue"])
    blocked = Issue(title="Fix other bug", url="u2", repo="c/d",
                    labels=["good first issue", "blocked"])
    assert filter_issues([open_issue, blocked]) == [open_issue]


# --- closed-issue filter (2026-12-28: backlog exhausted, improvement) ---

def test_filter_issues_drops_closed():
    open_issue = Issue(title="Fix bug", url="u1", repo="a/b")
    closed = Issue(title="Fix other bug", url="u2", repo="c/d", state="closed")
    assert filter_issues([open_issue, closed]) == [open_issue]

def test_filter_issues_closed_case_insensitive_and_default_open():
    a = Issue(title="Fix bug", url="u1", repo="a/b")
    assert a.state == "open"
    b = Issue(title="Fix bug", url="u2", repo="c/d", state="Closed")
    assert filter_issues([a, b]) == [a]

# --- poll / quick-vote filter (2026-12-30: CommerceGEO#8 topped digest) ---

def test_noncode_poll_title():
    assert is_noncode("Poll: which logo do you prefer?")
    assert is_noncode("[poll] Release cadence — weekly or monthly?")
    assert is_noncode("Community poll: next feature priority")

def test_noncode_quick_vote_body():
    # Real case: nickfast2025/CommerceGEO#8 scored 90 in the
    # 2026-12-30 digest — a reaction vote, "No code needed".
    assert is_noncode(
        "Is \u201c1.2 L\u201d enough evidence to recommend a rice cooker for two?",
        "Quick vote: react to this opening post with your choice. "
        "Vote on this post by 2027-01-06. No code needed.")

def test_noncode_poll_single_marker_kept():
    # One marker alone is not a poll: docs tasks and feature
    # requests legitimately mention voting / needing no code.
    assert not is_noncode("Update the README install section",
                          "No code needed, just fix the outdated steps.")
    assert not is_noncode("Add poll results page",
                          "Users cast your vote and see totals; this "
                          "issue is to build that page.")

def test_noncode_poll_does_not_fire_on_code_work():
    assert not is_noncode("Fix poll vote counting on ties")
    assert not is_noncode("Add poll support to the comments API",
                          "Implement POST /polls with vote validation.")

# --- contribution-farming filter (2027-01-01: docstring-to-any scored 80) ---

def test_noncode_docstring_to_any():
    # Real case: Huerte/algo-solutions#956 in the 2027-01-01 digest.
    assert is_noncode("Add a one-line docstring to any Python solution (5 min)")
    assert is_noncode("Write a comment on any function you like")

def test_noncode_add_your_name():
    assert is_noncode("Add your name to the contributors list")
    assert is_noncode("Add your profile card")

def test_noncode_farming_does_not_fire_on_scoped_work():
    assert not is_noncode("Add docstring to the Parser class")
    assert not is_noncode("Add retry handling to any failed request")
    assert not is_noncode("Add your name validation to the signup form")

def test_filter_issues_drops_farming_despite_beginner_label():
    real = Issue(title="Fix parser crash on empty input", url="u1", repo="a/b",
                 labels=["good first issue"])
    farm = Issue(title="Add a one-line docstring to any Python solution (5 min)",
                 url="u2", repo="c/d", labels=["good first issue"])
    assert filter_issues([real, farm]) == [real]
