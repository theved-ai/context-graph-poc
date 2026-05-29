from __future__ import annotations

import re
from pathlib import PurePosixPath

_VERBS = r"(?:updated|update|fixes?|fixing|fix|touch(?:ed|es)?|modify|modifies|modified|broke|broken|breaks?|in|at|inside|within)"
_NEAR_RE = re.compile(
    rf"\b{_VERBS}\s+(?:the\s+)?([A-Za-z][A-Za-z0-9_\-]{{2,}})\b(?:\s+(?:file|module|class|function))?",
    re.IGNORECASE,
)


class ProximityStage:
    name = "proximity"

    def __init__(self, repo_files: list[str]):
        self._by_stem: dict[str, list[str]] = {}
        for f in repo_files:
            stem = PurePosixPath(f).stem.lower()
            self._by_stem.setdefault(stem, []).append(f)

    def extract(self, text: str) -> list[str]:
        if not text:
            return []
        hits: dict[str, None] = {}
        for token in _NEAR_RE.findall(text):
            candidates = self._by_stem.get(token.lower())
            if candidates and len(candidates) == 1:
                hits.setdefault(candidates[0], None)
        return list(hits.keys())
