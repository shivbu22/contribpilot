"""badges: print README badge markdown (CI, license, python version) for a repo.

A README's badges are its first impression: CI green means the project is
alive, a license badge says you may legally use it, and the Python version
badge tells a contributor whether their interpreter will even run it. This
module builds the three standard shields.io badges from live GitHub data:

    CI ............. GitHub Actions workflow status (first active workflow,
                     preferring one named ci / test / tests / build / check)
    License ........ repo license from the repo endpoint (SPDX id)
    Python ......... ``requires-python`` parsed out of pyproject.toml
                     (or ``python_requires`` from setup.cfg)

Any badge whose source data is missing is left out and reported as a note
instead of being guessed — a wrong badge is worse than a missing one.

Fully testable offline: pass a fixture dict (same shape as the API
payloads) and no network is touched. The CLI accepts ``--fixture file.json``
for exactly that::

    contribpilot badges shivbu22/contribpilot
    contribpilot badges shivbu22/contribpilot --workflow daily-digest.yml
    contribpilot badges shivbu22/contribpilot --fixture repo.json --json
"""
from __future__ import annotations
import base64
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field

from .repo_vet import parse_repo

API = "https://api.github.com"

# Workflow names preferred for the CI badge, in order. Anything else is
# still usable — it just loses the tie-break to these.
_PREFERRED_WORKFLOWS = ("ci", "test", "tests", "build", "check")

_REQUIRES_PYTHON_RE = re.compile(
    r"""requires-python\s*=\s*["']([^"']+)["']""")
_PYTHON_REQUIRES_RE = re.compile(
    r"""^python_requires\s*=\s*(.+)$""", re.MULTILINE)


@dataclass
class Badge:
    label: str
    markdown: str
    target_url: str


@dataclass
class BadgeSet:
    repo: str
    badges: list[Badge] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"repo": self.repo,
                "badges": [{"label": b.label, "markdown": b.markdown,
                            "url": b.target_url} for b in self.badges],
                "notes": list(self.notes)}

    def as_markdown(self) -> str:
        """The ready-to-paste README block (badges on one line)."""
        return " ".join(b.markdown for b in self.badges)


def _token() -> str | None:
    return os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")


def _get(path: str) -> dict:
    req = urllib.request.Request(
        f"{API}{path}",
        headers={"Accept": "application/vnd.github+json",
                 "User-Agent": "contribpilot/0.1"})
    tok = _token()
    if tok:
        req.add_header("Authorization", f"Bearer {tok}")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise ValueError(f"not found on GitHub: {path}") from e
        if e.code == 403:
            raise RuntimeError("GitHub rate limit hit (403). Set GITHUB_TOKEN and retry.") from e
        raise


def _get_text(path: str) -> str | None:
    """Fetch a repo file's decoded text; None when the file does not exist."""
    try:
        data = _get(path)
    except ValueError:
        return None
    content = data.get("content", "")
    encoding = data.get("encoding", "")
    if encoding == "base64" and content:
        try:
            return base64.b64decode("".join(content.split())).decode("utf-8", "replace")
        except (ValueError, UnicodeDecodeError):
            return None
    return content or None


def fetch_repo_data(owner_repo: str) -> dict:
    """Fetch the API payloads badges need. Returns {"repo", "workflows",
    "pyproject", "setup_cfg"}; file payloads are None when absent."""
    owner, repo = parse_repo(owner_repo)
    data = {"repo": _get(f"/repos/{owner}/{repo}")}
    try:
        data["workflows"] = _get(f"/repos/{owner}/{repo}/actions/workflows")
    except ValueError:
        data["workflows"] = {"workflows": []}
    data["pyproject"] = _get_text(f"/repos/{owner}/{repo}/contents/pyproject.toml")
    if data["pyproject"] is None:
        data["setup_cfg"] = _get_text(f"/repos/{owner}/{repo}/contents/setup.cfg")
    else:
        data["setup_cfg"] = None
    return data


def parse_python_requires(pyproject: str | None,
                          setup_cfg: str | None = None) -> str | None:
    """Extract the Python version spec, e.g. ">=3.10" or ">=3.9,<4".

    pyproject.toml's ``requires-python`` wins; setup.cfg's
    ``python_requires`` is the fallback. Returns None when neither is found.
    """
    if pyproject:
        m = _REQUIRES_PYTHON_RE.search(pyproject)
        if m:
            return m.group(1).strip()
    if setup_cfg:
        m = _PYTHON_REQUIRES_RE.search(setup_cfg)
        if m:
            return m.group(1).strip()
    return None


def pick_workflow(workflows: list[dict]) -> dict | None:
    """Pick the workflow for the CI badge from the actions/workflows list.

    Active workflows only; prefer a name in _PREFERRED_WORKFLOWS, else the
    first workflow alphabetically by name.
    """
    active = [w for w in (workflows or []) if w.get("state") == "active"]
    if not active:
        return None
    active.sort(key=lambda w: (w.get("name") or "").lower())
    for preferred in _PREFERRED_WORKFLOWS:
        for w in active:
            if (w.get("name") or "").lower() == preferred:
                return w
    return active[0]


def _workflow_file(workflow: dict) -> str:
    path = workflow.get("path") or ""
    return path.rsplit("/", 1)[-1] if path else (workflow.get("name") or "")


def badges_for(owner_repo: str, data: dict | None = None,
               workflow: str | None = None) -> BadgeSet:
    """Build the badge set. ``data`` is a fixture ({"repo", "workflows",
    "pyproject", "setup_cfg"}) for offline use; without it, the GitHub API
    is called. ``workflow`` forces a specific workflow file for the CI badge.
    """
    owner, repo = parse_repo(owner_repo)
    if data is None:
        data = fetch_repo_data(owner_repo)
    repo_data = data.get("repo") or {}
    branch = repo_data.get("default_branch") or "main"
    result = BadgeSet(repo=f"{owner}/{repo}")

    # --- CI badge ---
    chosen = None
    if workflow:
        chosen = {"name": workflow, "path": f".github/workflows/{workflow}"}
    else:
        chosen = pick_workflow((data.get("workflows") or {}).get("workflows"))
    if chosen:
        wf_file = _workflow_file(chosen)
        img = ("https://img.shields.io/github/actions/workflow/status/"
               f"{owner}/{repo}/{urllib.parse.quote(wf_file, safe='')}"
               f"?branch={urllib.parse.quote(branch, safe='')}")
        target = (f"https://github.com/{owner}/{repo}/actions/workflows/{wf_file}")
        result.badges.append(Badge("CI", f"[![CI]({img})]({target})", target))
    else:
        result.notes.append("no active GitHub Actions workflow found — no CI badge")

    # --- License badge ---
    lic = (repo_data.get("license") or {}).get("spdx_id")
    if lic and lic != "NOASSERTION":
        img = f"https://img.shields.io/github/license/{owner}/{repo}"
        target = f"https://github.com/{owner}/{repo}/blob/{branch}/LICENSE"
        result.badges.append(Badge("License", f"[![License]({img})]({target})", target))
    else:
        result.notes.append("no license detected on the repo — no license badge")

    # --- Python version badge ---
    spec = parse_python_requires(data.get("pyproject"), data.get("setup_cfg"))
    if spec:
        label = urllib.parse.quote(f"python {spec}", safe="")
        img = f"https://img.shields.io/badge/{label}-blue"
        target = "https://www.python.org/"
        result.badges.append(
            Badge("Python", f"[![Python {spec}]({img})]({target})", target))
    else:
        result.notes.append(
            "no requires-python found (pyproject.toml / setup.cfg) — no Python badge")

    return result


def load_fixture(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict) or "repo" not in data:
        raise ValueError("fixture must be a JSON object with a 'repo' key")
    return data


def format_report(result: BadgeSet) -> str:
    lines = [f"badges: {result.repo}", ""]
    if result.badges:
        lines.append("Paste into your README:")
        lines.append("")
        lines.append(result.as_markdown())
        lines.append("")
        for b in result.badges:
            lines.append(f"  {b.label:<8} {b.markdown}")
    else:
        lines.append("No badges could be built for this repo.")
    for note in result.notes:
        lines.append(f"  note: {note}")
    return "\n".join(lines)
