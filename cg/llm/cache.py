from __future__ import annotations

import hashlib
import json
from pathlib import Path

from ..ports import LlmClient


class FilesystemLlmCache(LlmClient):
    """Decorator: short-circuits if a previous (model, system, prompt) tuple has a cached completion."""

    def __init__(self, inner: LlmClient, root: Path, default_model: str):
        self._inner = inner
        self._root = root
        self._root.mkdir(parents=True, exist_ok=True)
        self._default_model = default_model

    def _key(self, model: str, system: str | None, prompt: str) -> str:
        h = hashlib.sha256()
        h.update(model.encode())
        h.update(b"\x00")
        h.update((system or "").encode())
        h.update(b"\x00")
        h.update(prompt.encode())
        return h.hexdigest()

    def complete(self, prompt: str, *, model: str | None = None, system: str | None = None) -> str:
        m = model or self._default_model
        key = self._key(m, system, prompt)
        path = self._root / f"{key}.json"
        if path.exists():
            return json.loads(path.read_text())["completion"]
        completion = self._inner.complete(prompt, model=m, system=system)
        path.write_text(json.dumps({"model": m, "completion": completion}))
        return completion
