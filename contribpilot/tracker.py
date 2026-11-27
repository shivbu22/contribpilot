from __future__ import annotations
import json, os
from pathlib import Path

def _path() -> Path:
    return Path(os.environ.get("CONTRIBPILOT_HOME", Path.home() / ".contribpilot.json"))

def list_claims() -> list[dict]:
    p = _path()
    return json.loads(p.read_text()) if p.exists() else []

def add_claim(url: str, note: str = "") -> None:
    claims = list_claims()
    if any(c["url"] == url for c in claims):
        return
    claims.append({"url": url, "note": note, "status": "claimed"})
    _path().write_text(json.dumps(claims, indent=2))
