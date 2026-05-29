from __future__ import annotations

import json
import re
from pathlib import Path


class FilesystemCacheStore:
    def __init__(self, root: Path):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _safe(key: str) -> str:
        return re.sub(r"[^A-Za-z0-9_.\-]", "_", key)

    def _path(self, endpoint: str, key: str) -> Path:
        bucket = self.root / endpoint
        bucket.mkdir(parents=True, exist_ok=True)
        return bucket / f"{self._safe(key)}.json"

    def get(self, endpoint: str, key: str) -> dict | list | None:
        p = self._path(endpoint, key)
        if not p.exists():
            return None
        return json.loads(p.read_text())

    def put(self, endpoint: str, key: str, value: dict | list) -> None:
        p = self._path(endpoint, key)
        p.write_text(json.dumps(value, default=str))

    def exists(self, endpoint: str, key: str) -> bool:
        return self._path(endpoint, key).exists()
