from __future__ import annotations

import json

from ... import config
from ...exceptions import ExtractorFailure
from ...logging_setup import get_logger
from ...ports import LlmClient

log = get_logger(__name__)

_SYSTEM = (
    "You extract repo-relative source file paths from GitHub issue/PR text. "
    "Return a JSON array of strings only. Empty array if none apply. "
    "Only return paths that plausibly exist in the given repository inventory; "
    "do not invent paths."
)


class LlmStage:
    name = "llm"
    prompt_version = config.FILE_EXTRACT_PROMPT_VERSION

    def __init__(self, llm: LlmClient, repo_files: list[str], max_inventory: int = 600):
        self._llm = llm
        # Truncate inventory to keep prompts cheap; pick file paths likely to be referenced
        # (Python/TS sources first, then config/docs).
        self._inventory = repo_files[:max_inventory]

    def extract(self, text: str) -> list[str]:
        if not text or not text.strip():
            return []
        inventory_str = "\n".join(self._inventory)
        prompt = (
            f"Repository inventory (subset):\n{inventory_str}\n\n"
            f"Text:\n{text}\n\n"
            "Return JSON array of file paths from the inventory referenced by the text."
        )
        try:
            raw = self._llm.complete(prompt, system=_SYSTEM)
            arr = json.loads(_strip_fences(raw))
            if not isinstance(arr, list):
                return []
            return [str(p) for p in arr if isinstance(p, str)]
        except Exception as e:
            log.warning("llm_stage_failed", error=str(e))
            raise ExtractorFailure(stage=self.name, cause=e) from e


def _strip_fences(s: str) -> str:
    s = s.strip()
    if s.startswith("```"):
        # remove ```json ... ``` or ``` ... ```
        s = s.split("```", 2)[1] if s.count("```") >= 2 else s
        if s.startswith("json"):
            s = s[4:]
        s = s.strip("` \n")
    return s
