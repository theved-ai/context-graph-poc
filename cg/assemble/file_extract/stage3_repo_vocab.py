from __future__ import annotations

import re
from pathlib import PurePosixPath


class RepoVocabStage:
    name = "repo_vocab"

    def __init__(self, repo_files: list[str], min_token_len: int = 4):
        self._files = repo_files
        self._min = min_token_len
        # index: stem (no extension) → list of full paths
        self._by_stem: dict[str, list[str]] = {}
        for f in repo_files:
            stem = PurePosixPath(f).stem.lower()
            self._by_stem.setdefault(stem, []).append(f)

    def extract(self, text: str) -> list[str]:
        if not text:
            return []
        tokens = re.findall(r"[A-Za-z][A-Za-z0-9_]+", text)
        hits: dict[str, None] = {}
        for tok in tokens:
            if len(tok) < self._min:
                continue
            candidates = self._by_stem.get(tok.lower())
            if candidates and len(candidates) == 1:
                # unambiguous stem match — accept
                hits.setdefault(candidates[0], None)
        return list(hits.keys())
