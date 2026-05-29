from __future__ import annotations

import re

from ... import config

_PATH_RE = re.compile(
    r"(?<![\w./])([A-Za-z0-9_\-./]+/[A-Za-z0-9_\-./]+\.(?:%s))(?![\w])"
    % "|".join(ext.lstrip(".") for ext in config.FILE_EXTENSIONS),
    re.IGNORECASE,
)


class PathRegexStage:
    name = "path_regex"

    def extract(self, text: str) -> list[str]:
        if not text:
            return []
        seen: dict[str, None] = {}
        for match in _PATH_RE.findall(text):
            seen.setdefault(match.lstrip("./"), None)
        return list(seen.keys())
