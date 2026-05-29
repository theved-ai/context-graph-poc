from __future__ import annotations

from typing import Iterable

from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from ..exceptions import NetworkError, RateLimited
from ..logging_setup import get_logger
from ..ports import CacheStore
from .adapters.pygithub_adapter import PyGithubAdapter

log = get_logger(__name__)

_retry = retry(
    retry=retry_if_exception_type((RateLimited, NetworkError)),
    wait=wait_exponential(multiplier=2, min=2, max=120),
    stop=stop_after_attempt(6),
    reraise=True,
)


class CachedGithubClient:
    """Implements the composite GithubClient Protocol. Read-through cache around PyGithubAdapter."""

    def __init__(self, adapter: PyGithubAdapter, cache: CacheStore):
        self._adapter = adapter
        self._cache = cache

    def _cached(self, endpoint: str, key: str, fetch):
        hit = self._cache.get(endpoint, key)
        if hit is not None:
            return hit
        fresh = fetch()
        self._cache.put(endpoint, key, fresh)
        return fresh

    # ---- Org

    @_retry
    def list_members(self, org: str) -> list[dict]:
        return self._cached("org_members", org, lambda: self._adapter.list_org_members(org))

    # ---- Repo / labels / tree

    @_retry
    def list_repo_labels(self, repo: str) -> list[dict]:
        return self._cached("labels", repo.replace("/", "_"), lambda: self._adapter.list_repo_labels(repo))

    @_retry
    def get_default_branch_tree(self, repo: str) -> list[str]:
        return self._cached(
            "repo_inventory", repo.replace("/", "_"),
            lambda: self._adapter.get_default_branch_tree(repo),
        )

    # ---- Issues

    def list_issues(self, repo: str, state: str = "all", max_count: int | None = None) -> Iterable[dict]:
        # The index file holds just the number list — full payloads cached individually.
        index_key = f"{repo.replace('/', '_')}_{state}"
        index = self._cache.get("issues_index", index_key)
        if index is None:
            numbers: list[int] = []
            for issue in self._fetch_issue_stream(repo, state, max_count):
                self._cache.put("issues", str(issue["number"]), issue)
                numbers.append(issue["number"])
                yield issue
            self._cache.put("issues_index", index_key, numbers)
            return
        for n in index[: max_count or len(index)]:
            cached = self._cache.get("issues", str(n))
            if cached is None:
                fresh = self._fetch_issue(repo, n)
                self._cache.put("issues", str(n), fresh)
                yield fresh
            else:
                yield cached  # type: ignore[misc]

    @_retry
    def _fetch_issue_stream(self, repo: str, state: str, max_count: int | None):
        yield from self._adapter.list_issues(repo, state=state, max_count=max_count)

    @_retry
    def _fetch_issue(self, repo: str, number: int) -> dict:
        # PyGithub doesn't expose a single-issue dict cleanly; reuse list when missing.
        for issue in self._adapter.list_issues(repo, state="all"):
            if issue["number"] == number:
                return issue
        from ..exceptions import NotFound
        raise NotFound(f"issue {number}")

    @_retry
    def get_comments(self, repo: str, issue_number: int) -> list[dict]:
        return self._cached("issue_comments", str(issue_number),
                            lambda: self._adapter.get_comments(repo, issue_number))

    @_retry
    def get_events(self, repo: str, issue_number: int) -> list[dict]:
        return self._cached("issue_events", str(issue_number),
                            lambda: self._adapter.get_issue_events(repo, issue_number))

    @_retry
    def get_timeline(self, repo: str, issue_number: int) -> list[dict]:
        return self._cached("issue_timeline", str(issue_number),
                            lambda: self._adapter.get_timeline(repo, issue_number))

    # ---- PRs (on-demand, never bulk)

    @_retry
    def get_pr(self, repo: str, pr_number: int) -> dict:
        return self._cached("prs", str(pr_number), lambda: self._adapter.get_pr(repo, pr_number))

    @_retry
    def get_pr_files(self, repo: str, pr_number: int) -> list[dict]:
        return self._cached("pr_files", str(pr_number), lambda: self._adapter.get_pr_files(repo, pr_number))

    @_retry
    def get_pr_reviews(self, repo: str, pr_number: int) -> list[dict]:
        return self._cached("pr_reviews", str(pr_number), lambda: self._adapter.get_pr_reviews(repo, pr_number))

    @_retry
    def get_pr_review_requests(self, repo: str, pr_number: int) -> list[dict]:
        return self._cached("pr_review_requests", str(pr_number),
                            lambda: self._adapter.get_pr_review_requests(repo, pr_number))

    # ---- Users

    @_retry
    def get_user(self, login: str) -> dict:
        return self._cached("users", login, lambda: self._adapter.get_user(login))
