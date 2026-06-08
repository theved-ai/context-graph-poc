from __future__ import annotations

from typing import Any, Iterable, Protocol, runtime_checkable

from .schema.types import DecisionTrace, Event, MentionEventRecord, Outcome, TrajectoryTypeCode, UserRef


@runtime_checkable
class CacheStore(Protocol):
    def get(self, endpoint: str, key: str) -> dict | list | None: ...
    def put(self, endpoint: str, key: str, value: dict | list) -> None: ...
    def exists(self, endpoint: str, key: str) -> bool: ...


@runtime_checkable
class OrgFetcher(Protocol):
    def list_members(self, org: str) -> list[dict]: ...


@runtime_checkable
class IssueFetcher(Protocol):
    def list_issues(self, repo: str, state: str = "all", max_count: int | None = None) -> Iterable[dict]: ...
    def get_comments(self, repo: str, issue_number: int) -> list[dict]: ...
    def get_events(self, repo: str, issue_number: int) -> list[dict]: ...
    def get_timeline(self, repo: str, issue_number: int) -> list[dict]: ...


@runtime_checkable
class PRFetcher(Protocol):
    def get_pr(self, repo: str, pr_number: int) -> dict: ...
    def get_pr_files(self, repo: str, pr_number: int) -> list[dict]: ...
    def get_pr_reviews(self, repo: str, pr_number: int) -> list[dict]: ...
    def get_pr_review_requests(self, repo: str, pr_number: int) -> list[dict]: ...


@runtime_checkable
class UserFetcher(Protocol):
    def get_user(self, login: str) -> dict: ...


@runtime_checkable
class RepoTreeFetcher(Protocol):
    def get_default_branch_tree(self, repo: str) -> list[str]: ...
    def list_repo_labels(self, repo: str) -> list[dict]: ...


@runtime_checkable
class GithubClient(
    OrgFetcher, IssueFetcher, PRFetcher, UserFetcher, RepoTreeFetcher, Protocol
):
    """Composite for the composition root; downstream code prefers narrow Protocols."""


@runtime_checkable
class LlmClient(Protocol):
    def complete(self, prompt: str, *, model: str | None = None, system: str | None = None) -> str: ...


@runtime_checkable
class FileExtractor(Protocol):
    def extract(self, text: str) -> list[str]: ...


@runtime_checkable
class ClosureClassifier(Protocol):
    def classify(self, events: list[Event], linked_prs: list, opener: UserRef) -> Outcome: ...


@runtime_checkable
class DecisiveSignalScorer(Protocol):
    def score(self, member: Any, trace_view: Any) -> float: ...


@runtime_checkable
class TrajectoryRule(Protocol):
    code: TrajectoryTypeCode
    def matches(self, events: list[Event], outcome: Outcome, linked_prs: list) -> bool: ...


@runtime_checkable
class TrajectoryClassifier(Protocol):
    def classify(self, events: list[Event], outcome: Outcome, linked_prs: list, opener: UserRef) -> TrajectoryTypeCode: ...


@runtime_checkable
class TraceRepository(Protocol):
    def upsert(self, trace: DecisionTrace) -> None: ...
    def get(self, issue_id: int) -> DecisionTrace | None: ...
    def all_traces(self) -> Iterable[DecisionTrace]: ...
