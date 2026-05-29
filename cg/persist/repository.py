from __future__ import annotations

from typing import Iterable, Protocol, runtime_checkable

from ..schema.types import DecisionTrace


@runtime_checkable
class TraceRepository(Protocol):
    def upsert(self, trace: DecisionTrace) -> None: ...
    def get(self, issue_id: int) -> DecisionTrace | None: ...
    def all_traces(self) -> Iterable[DecisionTrace]: ...
