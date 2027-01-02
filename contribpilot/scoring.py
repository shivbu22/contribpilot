"""Merge-probability scoring. Pure functions, no network, fully testable.

Most finders rank by stars. That sends beginners into mega-repos where
their PR competes with 10 others. This scores *can I actually get merged?*
"""
from __future__ import annotations
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

# Beginner labels in normalised form (see beginner_labels). Repos spell
# the same welcome many ways — "help-wanted", "beginner-friendly",
# "first-timers-only", "difficulty: easy", "good first issue 🌱" — and
# exact string matching silently scored all of those as unwelcoming.
# Kept tight to unambiguous welcomes: "easy" counts, "difficulty: hard"
# and "not beginner friendly" do not.
GOOD_LABELS = {"good first issue", "help wanted", "beginner friendly",
               "beginner", "first timers only", "first timer only",
               "up for grabs", "easy", "documentation"}

def _normalise_label(label: str) -> str:
    text = str(label or "").lower()
    text = re.sub(r"[-_/]+", " ", text)
    text = re.sub(r"[^a-z0-9 ]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    # "type: good first issue" / "difficulty: easy" style prefixes.
    return re.sub(r"^(type|kind|status|label|difficulty) ", "", text)

def beginner_labels(labels) -> list[str]:
    """Original labels that welcome a first-timer, spelling-insensitive."""
    return [str(label) for label in labels or []
            if _normalise_label(label) in GOOD_LABELS]

@dataclass
class Issue:
    title: str
    url: str
    repo: str
    labels: list[str] = field(default_factory=list)
    assignees: int = 0
    comments: int = 0
    created_at: str = ""
    updated_at: str = ""
    repo_stars: int = 0
    body: str = ""
    linked_prs: int = 0
    # Median hours to a maintainer's first response in this repo, when
    # known (see median_response_hours). None = unknown, no effect.
    maintainer_response_hours: float | None = None
    # Comments where someone claims the issue ("I'd like to work on
    # this") while it stays unassigned — hidden competition the
    # assignee count misses. See find_claim_comments.
    claim_comments: int = 0
    # Locked by a maintainer: no new comments, so it cannot be claimed
    # in the thread at all. See filters.filter_issues / triage verdict.
    locked: bool = False
    # "open" / "closed" from the API or a triage export. Search asks for
    # is:open, but a triage export (or a stale digest entry re-checked
    # later) can be closed — and a closed issue scored exactly like an
    # open one. See filters.filter_issues / triage verdict.
    state: str = "open"

def _age_days(iso: str, now: datetime) -> float | None:
    if not iso:
        return None
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return None
    return max(0.0, (now - dt).total_seconds() / 86400)

# A translation issue is only claimable if you actually read/write the
# target language — machine-translated docs PRs get closed or sit in
# review needing a native reader (2026-12-29: "Translate the
# installation guide into Portuguese" topped the digest at 90 for a
# Hindi/English speaker). Detection is title-only and language-list
# bound, so code work like "Fix translation cache key" or "Translate
# coordinates to screen space" never matches.
_LANGUAGES = {
    "arabic", "bengali", "bulgarian", "catalan", "chinese", "croatian",
    "czech", "danish", "dutch", "english", "estonian", "farsi",
    "finnish", "french", "german", "greek", "gujarati", "hebrew",
    "hindi", "hungarian", "indonesian", "italian", "japanese",
    "kannada", "korean", "latvian", "lithuanian", "malay", "malayalam",
    "marathi", "nepali", "norwegian", "persian", "polish", "portuguese",
    "punjabi", "romanian", "russian", "serbian", "slovak", "slovenian",
    "spanish", "swahili", "swedish", "tamil", "telugu", "thai",
    "turkish", "ukrainian", "urdu", "vietnamese",
}
_LANG_ALT = "|".join(sorted(_LANGUAGES))
_TRANSLATION_RX = [
    re.compile(rf"\btranslat\w*\b[^.!?]{{0,60}}\b(?:into|to)\s+({_LANG_ALT})\b", re.I),
    re.compile(rf"\b(?:add|create|write|provide)\b[^.!?]{{0,30}}\b({_LANG_ALT})\s+(?:translation|locale|locali[sz]ation)\b", re.I),
    re.compile(rf"\b({_LANG_ALT})\s+translation\b", re.I),
    re.compile(rf"\btranslat\w*\b[^.!?]{{0,30}}\b({_LANG_ALT})\s+(?:version|docs?|documentation|guide|readme)\b", re.I),
]

def translation_language(title: str) -> str | None:
    """Target language of a translation issue, from its title, or None."""
    for rx in _TRANSLATION_RX:
        m = rx.search(title or "")
        if m:
            return m.group(1).lower()
    return None

# Language-content work that never says "translate" needs the same
# fluency (2026-12-31 digest: "[Docs/Corpus] Add Chinese
# prompt-injection heuristics, README_ZH.md, and benign Chinese resume
# controls" scored 80 with no penalty). Kept tight: an add/write verb,
# a named language, and a content noun (heuristics, corpus, docs,
# examples...) must all appear, or the title names a localised README
# file (README_ZH.md, README.pt-BR.md). Code work that merely touches
# a language still passes: "Fix Chinese character encoding",
# "Add Japanese date formatting".
_CONTENT_NOUNS = (
    r"heuristics|corpus|documentation|docs|guide|readme|examples?|"
    r"dataset|prompts?|controls?|content|phrases?|vocabulary|wordlist|"
    r"language pack|locale|locali[sz]ation|translation"
)
_LANGUAGE_CONTENT_RX = [
    re.compile(rf"\b(?:add|create|write|provide|expand|improve)\b[^.!?]{{0,40}}"
               rf"\b({_LANG_ALT})\b[^.!?]{{0,40}}\b(?:{_CONTENT_NOUNS})\b", re.I),
    re.compile(rf"\b(?:add|create|write|provide)\b[^.!?]{{0,30}}"
               rf"\b({_LANG_ALT})\s+language\s+support\b", re.I),
    re.compile(rf"\b(?:add|create|write|provide)\b[^.!?]{{0,30}}"
               rf"\bsupport\s+for\s+({_LANG_ALT})\b", re.I),
]
_README_LANG_CODES = {
    "ar": "arabic", "bn": "bengali", "de": "german", "es": "spanish",
    "fa": "persian", "fr": "french", "gu": "gujarati", "hi": "hindi",
    "id": "indonesian", "it": "italian", "ja": "japanese",
    "kn": "kannada", "ko": "korean", "ml": "malayalam", "mr": "marathi",
    "ne": "nepali", "nl": "dutch", "pa": "punjabi", "pl": "polish",
    "pt": "portuguese", "ru": "russian", "ta": "tamil", "te": "telugu",
    "th": "thai", "tr": "turkish", "uk": "ukrainian", "ur": "urdu",
    "vi": "vietnamese", "zh": "chinese",
}
_README_RX = re.compile(
    r"\breadme[._-]([a-z]{2})(?:[-_][a-z]{2,4})?\.(?:md|markdown|rst|txt)\b",
    re.I)

def required_language(title: str) -> str | None:
    """Language an issue needs fluency in, from its title, or None.

    Covers translation issues (see translation_language) plus
    language-content work: "Add Chinese ... heuristics",
    "Add support for Japanese", "README_ZH.md".
    """
    lang = translation_language(title)
    if lang:
        return lang
    for rx in _LANGUAGE_CONTENT_RX:
        m = rx.search(title or "")
        if m:
            return m.group(1).lower()
    m = _README_RX.search(title or "")
    if m:
        return _README_LANG_CODES.get(m.group(1).lower())
    return None

# Some "good first issues" are only claimable by a domain expert, however
# clear the scope (2027-01-02 digest top pick at 90: "`nextflow`: review
# its 5 test prompts" — body: "until a person who knows bioinformatics
# pipelines has read them. No code needed."). A generalist PR there gets
# closed or, worse, merged wrong. Detection is body+title and anchored
# on an explicit expert/knowledge requirement, so ordinary code work
# ("Fix expert-system rule parser", "Add domain model validation")
# never matches.
_DOMAIN_RX = [
    re.compile(r"\b(?:a\s+)?(?:person|someone|contributor|reviewer|"
               r"maintainer)\s+who\s+knows\s+"
               r"([a-z][a-z0-9 /&+\-]{2,50}?)(?=\s+has\b|\s+to\b|[.,;:)])",
               re.I),
    re.compile(r"\bdomain\s+expert(?:ise)?\s+(?:in|on)\s+"
               r"([a-z][a-z0-9 /&+\-]{2,50}?)(?=[.,;:)])", re.I),
    re.compile(r"\bexpertise\s+in\s+([a-z][a-z0-9 /&+\-]{2,50}?)"
               r"\s+(?:is\s+)?(?:required|needed|essential)\b", re.I),
    re.compile(r"\b(?:needs?|requires?|looking\s+for)\s+an?\s+"
               r"([a-z][a-z0-9 /&+\-]{2,40}?)\s+expert\b", re.I),
]

def domain_expert_requirement(title: str, body: str = "") -> str | None:
    """Domain an issue explicitly needs an expert in, or None.

    Covers "a person who knows bioinformatics pipelines has read
    them", "domain expert in tax law", "expertise in X is required",
    and "needs a kubernetes expert".
    """
    text = f"{title or ''}\n{body or ''}"
    for rx in _DOMAIN_RX:
        m = rx.search(text)
        if m:
            domain = re.sub(r"\s+", " ", m.group(1)).strip(" -/").lower()
            # Trim trailing filler the lazy match can keep.
            domain = re.sub(r"\s+(?:well|deeply|properly)$", "", domain)
            if len(domain) >= 3:
                return domain
    return None


def score_issue(issue: Issue, now: datetime | None = None,
                known_languages=("english", "hindi"),
                known_domains=()) -> tuple[int, list[str]]:
    """Score merge probability. ``known_languages`` are the languages
    the contributor can write docs in; a translation or
    language-content issue needing any other language takes -20.
    Pass None to disable that check. ``known_domains`` are domains the
    contributor is expert in; an issue explicitly needing a domain
    expert outside them takes -20. Pass None to disable that check."""
    now = now or datetime.now(timezone.utc)
    score, reasons = 0, []
    if issue.assignees == 0:
        score += 20; reasons.append("unassigned (+20)")
    if beginner_labels(issue.labels):
        score += 20; reasons.append("beginner label (+20)")
    if issue.comments <= 3:
        score += 15; reasons.append("low competition, <=3 comments (+15)")
    elif issue.comments <= 7:
        score += 8; reasons.append("some discussion (+8)")
    upd = _age_days(issue.updated_at, now)
    if upd is not None:
        if upd <= 7: score += 15; reasons.append("active in last 7d (+15)")
        elif upd <= 30: score += 8; reasons.append("active in last 30d (+8)")
    age = _age_days(issue.created_at, now)
    if age is not None and 2 <= age <= 60:
        score += 10; reasons.append("fresh but settled, 2-60d old (+10)")
    if 100 <= issue.repo_stars <= 10000:
        score += 10; reasons.append("repo sweet spot 100-10k stars (+10)")
    elif issue.repo_stars > 10000:
        score += 4; reasons.append("big repo, more competition (+4)")
    if issue.body and len(issue.body) >= 200:
        score += 10; reasons.append("detailed description (+10)")
    resp = issue.maintainer_response_hours
    if resp is not None and resp >= 0:
        if resp <= 24:
            score += 5; reasons.append("maintainer responds within a day (+5)")
        elif resp <= 72:
            score += 3; reasons.append("maintainer responds within 3 days (+3)")
        elif resp > 336:
            score -= 10; reasons.append("maintainer response over 2 weeks (-10)")
        elif resp > 168:
            score -= 5; reasons.append("maintainer response over a week (-5)")
    if issue.claim_comments == 1:
        score -= 15; reasons.append("claimed in comments (-15)")
    elif issue.claim_comments >= 2:
        score -= 25; reasons.append(f"claimed by {issue.claim_comments} commenters (-25)")
    if issue.linked_prs == 1:
        score -= 10; reasons.append("1 competing PR (-10)")
    elif issue.linked_prs >= 2:
        score -= 20; reasons.append(f"{issue.linked_prs} competing PRs (-20)")
    if known_languages is not None:
        lang = required_language(issue.title)
        known = {str(x).lower() for x in known_languages}
        if lang and lang not in known:
            score -= 20
            reasons.append(f"needs {lang}, not a known language (-20)")
    if known_domains is not None:
        domain = domain_expert_requirement(issue.title, issue.body)
        known = {str(x).lower() for x in known_domains}
        if domain and not any(k and (k in domain or domain in k)
                              for k in known):
            score -= 20
            reasons.append(f"needs a {domain} expert (-20)")
    return max(0, min(score, 100)), reasons

_STOPWORDS = {"with", "from", "that", "this", "when", "your", "have", "will",
              "into", "over", "than", "then", "them", "they", "what", "does",
              "not", "add", "fix", "feat", "docs"}

def _significant_words(text: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", (text or "").lower())
    return {w for w in words if len(w) >= 4 and w not in _STOPWORDS}

def find_competing_prs(issue_title: str, pr_titles, issue_number=None,
                       min_overlap: int = 2) -> list[str]:
    """Flag open PRs that appear to address the same issue.

    A PR counts as competing when it either references the issue number
    (``#123`` in the title) or shares at least ``min_overlap`` significant
    words (lowercase tokens of length >= 4, stopwords excluded) with the
    issue title. Pure and offline: feed it titles fetched however you like
    (e.g. the repo's open-PR list) and set ``Issue.linked_prs`` to the
    length of the result so scoring applies its penalty.
    """
    issue_words = _significant_words(issue_title)
    hits = []
    for title in pr_titles or []:
        title = str(title)
        if issue_number is not None and re.search(
                rf"#{int(issue_number)}\b", title):
            hits.append(title)
        elif len(issue_words & _significant_words(title)) >= min_overlap:
            hits.append(title)
    return hits

def rank(issues: list[Issue], now: datetime | None = None,
         known_languages=("english", "hindi"), known_domains=()) -> list[tuple[Issue, int, list[str]]]:
    """Rank by score, breaking ties deterministically.

    Scores are coarse (multiples of 5-20), so ties are the norm — the
    2026-12-14 digest had eight issues at 90. Sorting by score alone left
    their order to whatever order the search API happened to return, so
    the Project of the Day was effectively arbitrary among equals. Ties
    now break toward the issue a first-timer can claim fastest: fewer
    comments (less competition/discussion to read), then most recently
    updated (maintainer clearly around), then URL so the order is stable
    regardless of input order.
    """
    now = now or datetime.now(timezone.utc)
    scored = [(i, *score_issue(i, now, known_languages, known_domains)) for i in issues]

    def key(item: tuple[Issue, int, list[str]]):
        issue, score, _ = item
        upd = _age_days(issue.updated_at, now)
        return (-score, issue.comments,
                upd if upd is not None else float("inf"), issue.url)

    return sorted(scored, key=key)

def select_diverse(ranked: list[tuple[Issue, int, list[str]]], limit: int = 10,
                   per_repo: int = 2,
                   per_owner: int | None = 3) -> list[tuple[Issue, int, list[str]]]:
    """Pick the digest list: at most ``per_repo`` issues from any one repo
    and at most ``per_owner`` from any one owner (``None`` disables the
    owner cap).

    A single repo that files a batch of beginner issues can otherwise fill
    most of the top 10 (2026-12-13: 4 of 10 from one repo), hiding better
    variety further down the ranking. The per-repo cap alone misses an
    owner filing across many repos (2026-12-24: 5 of 10 from neul-labs,
    spread over four repos, each within the per-repo cap). First pass
    respects both caps; if that leaves the list short (few repos/owners
    in the pool), the skipped issues backfill in rank order so a quiet
    day still gets a full list. Rank order is preserved overall, so the
    top pick never changes. An explicit ``per_repo`` above ``per_owner``
    wins, so raising the repo cap is never silently overridden.
    """
    owner_cap = None if per_owner is None else max(per_owner, per_repo)
    picked, skipped, counts, owner_counts = [], [], {}, {}
    for item in ranked:
        repo = item[0].repo
        owner = repo.split("/", 1)[0].lower()
        if (counts.get(repo, 0) < per_repo
                and (owner_cap is None
                     or owner_counts.get(owner, 0) < owner_cap)
                and len(picked) < limit):
            picked.append(item)
            counts[repo] = counts.get(repo, 0) + 1
            owner_counts[owner] = owner_counts.get(owner, 0) + 1
        else:
            skipped.append(item)
    for item in skipped:
        if len(picked) >= limit:
            break
        picked.append(item)
    order = {id(item): n for n, item in enumerate(ranked)}
    return sorted(picked, key=lambda item: order[id(item)])


def median_response_hours(samples) -> float | None:
    """Median maintainer first-response time, in hours.

    ``samples`` is an iterable of ``(created_at, first_response_at)``
    ISO-8601 pairs, e.g. recent issues/PRs in a repo and when a
    maintainer first replied. Invalid, missing, or negative pairs are
    ignored; returns None when nothing usable remains, so callers can
    leave ``Issue.maintainer_response_hours`` unset instead of guessing.
    Median (not mean) so one long-abandoned thread cannot make an
    otherwise responsive repo look dead.
    """
    hours = []
    for sample in samples or []:
        try:
            created, responded = sample
            start = datetime.fromisoformat(str(created).replace("Z", "+00:00"))
            end = datetime.fromisoformat(str(responded).replace("Z", "+00:00"))
        except (TypeError, ValueError):
            continue
        delta = (end - start).total_seconds() / 3600
        if delta >= 0:
            hours.append(delta)
    if not hours:
        return None
    hours.sort()
    mid = len(hours) // 2
    if len(hours) % 2:
        return hours[mid]
    return (hours[mid - 1] + hours[mid]) / 2


# Phrases that claim an issue in a comment while it stays unassigned.
# Anchored to first-person intent so questions ("is anyone working on
# this?"), maintainer prompts ("anyone want to take this?") and
# withdrawals ("no longer working on this") do not count.
_CLAIM_PATTERNS = [
    r"\bi(?:'d| would) like to (work on|take|pick up|handle) (this|it)( one)?\b",
    r"\bi(?:'ll| will| can| am going to|'m going to) (work on|take|pick up|handle|fix) (this|it)( one| on)?\b",
    r"\bi(?:'ll| will| can) pick (this|it) up\b",
    r"\bi(?:'m| am) (working on|taking|picking up) (this|it)( one)?\b",
    r"\bcan i (work on|take|pick up|handle) (this|it)( one)?\b",
    r"\blet me (work on|take|pick up|handle) (this|it)( one| on)?\b",
    r"\b(happy|glad) to (work on|take|handle) (this|it)( one| on)?\b",
    r"^\s*working on (this|it)( one)?\b",
    r"\b(please )?assign (this|it) to me\b",
    r"\bassign to me\b",
    r"\bassign me\b",
    r"^\s*/assign\b",
    r"^\s*\.take\b",
]
_CLAIM_RX = [re.compile(p, re.I | re.M) for p in _CLAIM_PATTERNS]
# Withdrawal phrases, kept tight: a bare "not"/"cannot" anywhere near a
# claim verb used to suppress real claims ("Not sure yet, but I'll work
# on this", "I cannot reproduce it, but I can take this", "No longer
# blocked - I will take this" all read as withdrawals under the old
# any-negation-within-40-chars rule, verified 2026-12-23).
_WITHDRAW_RX = re.compile(
    r"\b(no longer (working|taking|on this)|not working on|"
    r"won'?t be (working|taking)|"
    r"(can'?t|cannot|unable to) (work|take|handle|continue)|"
    r"stopped working|dropping this|drop this|give up|giving up|"
    r"unassign)\b", re.I)

def find_claim_comments(comment_bodies) -> list[str]:
    """Return comment bodies that claim the issue.

    An unassigned issue with a "I'd like to work on this" comment is
    not actually free — the claimer may already have a branch open,
    so a competing PR risks being closed as a duplicate. Pure and
    offline: feed it comment bodies fetched however you like and set
    ``Issue.claim_comments`` to the length of the result so scoring
    applies its penalty. Withdrawals ("no longer working on this")
    and questions about whether anyone is on it do not count.
    """
    hits = []
    for body in comment_bodies or []:
        text = str(body or "")
        if _WITHDRAW_RX.search(text):
            continue
        if any(rx.search(text) for rx in _CLAIM_RX):
            hits.append(text)
    return hits
