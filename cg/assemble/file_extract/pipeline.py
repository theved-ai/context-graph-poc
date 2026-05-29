from __future__ import annotations

from typing import Protocol

from ...logging_setup import get_logger

log = get_logger(__name__)


class ExtractorStage(Protocol):
    name: str
    def extract(self, text: str) -> list[str]: ...


class LayeredFileExtractor:
    """Chain-of-Responsibility — first stage that returns ≥1 candidate wins.

    Every candidate is filtered against the repo inventory before being returned,
    so stages that produce hallucinated paths (the LLM stage in particular) cannot
    leak nonexistent paths downstream.
    """

    def __init__(self, stages: list[ExtractorStage], repo_files: set[str]):
        self._stages = stages
        self._inventory = repo_files

    def extract(self, text: str) -> list[str]:
        if not text:
            return []
        for stage in self._stages:
            try:
                candidates = stage.extract(text)
            except Exception as e:
                log.warning("extractor_stage_error", stage=stage.name, error=str(e))
                continue
            filtered = [p for p in candidates if p in self._inventory]
            if filtered:
                return filtered
        return []
