from __future__ import annotations

import re

from ... import config

_BARE_RE = re.compile(
    r"(?<![\w./])([A-Za-z0-9_\-]+\.(?:%s))(?![\w])"
    % "|".join(ext.lstrip(".") for ext in config.FILE_EXTENSIONS),
    re.IGNORECASE,
)


class ExtensionStage:
    name = "extension"

    def extract(self, text: str) -> list[str]:
        if not text:
            return []
        seen: dict[str, None] = {}
        for match in _BARE_RE.findall(text):
            seen.setdefault(match, None)
        return list(seen.keys())
