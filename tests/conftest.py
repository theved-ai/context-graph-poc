from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Iterable

import pytest

from cg.assemble.file_extract.pipeline import LayeredFileExtractor
from cg.assemble.file_extract.stage1_path_regex import PathRegexStage
from cg.assemble.file_extract.stage2_extension import ExtensionStage
from cg.assemble.file_extract.stage3_repo_vocab import RepoVocabStage
from cg.assemble.file_extract.stage4_proximity import ProximityStage
from cg.assemble.roles import RoleResolver
from cg.schema.types import DecisionTrace


T0 = datetime(2026, 1, 1, 12, 0, 0, tzinfo=timezone.utc)


def _user(login: str, type_: str = "User") -> dict:
    return {"login": login, "type": type_, "id": hash(login) & 0xFFFFFF}


def _iso(dt: datetime) -> str:
    return dt.isoformat()


class InMemoryGithubClient:
    """Implements all *Fetcher Protocols for tests."""

    def __init__(self):
        self.issues: list[dict] = []
        self.comments: dict[int, list[dict]] = {}
        self.events: dict[int, list[dict]] = {}
        self.timelines: dict[int, list[dict]] = {}
        self.prs: dict[int, dict] = {}
        self.pr_files: dict[int, list[dict]] = {}
        self.pr_reviews: dict[int, list[dict]] = {}
        self.org_members: list[dict] = []
        self.tree: list[str] = []

    def list_issues(self, repo: str, state: str = "all", max_count: int | None = None) -> Iterable[dict]:
        for i in self.issues[: max_count or None]:
            yield i

    def get_comments(self, repo, n):
        return self.comments.get(n, [])

    def get_events(self, repo, n):
        return self.events.get(n, [])

    def get_timeline(self, repo, n):
        return self.timelines.get(n, [])

    def get_pr(self, repo, n):
        return self.prs[n]

    def get_pr_files(self, repo, n):
        return self.pr_files.get(n, [])

    def get_pr_reviews(self, repo, n):
        return self.pr_reviews.get(n, [])

    def get_pr_review_requests(self, repo, n):
        return []

    def get_user(self, login):
        return {"login": login, "type": "User", "id": 0}

    def list_members(self, org):
        return self.org_members

    def list_repo_labels(self, repo):
        return [{"name": "bug"}, {"name": "external"}, {"name": "internal"}]

    def get_default_branch_tree(self, repo):
        return self.tree


@pytest.fixture
def gh():
    return InMemoryGithubClient()


@pytest.fixture
def comm_members():
    return {"alice", "bob", "carol"}  # comm members


@pytest.fixture
def role_resolver(comm_members):
    return RoleResolver(comm_members=comm_members)


@pytest.fixture
def file_extractor():
    inv = ["libs/checkpoint/sqlite.py", "libs/core/runner.py"]
    stages = [
        PathRegexStage(),
        ExtensionStage(),
        RepoVocabStage(inv),
        ProximityStage(inv),
    ]
    return LayeredFileExtractor(stages, set(inv))


class DictRepository:
    def __init__(self):
        self.store: dict[int, DecisionTrace] = {}

    def upsert(self, trace):
        self.store[trace.input_state.issue_id] = trace

    def get(self, issue_id):
        return self.store.get(issue_id)

    def all_traces(self):
        return iter(self.store.values())


@pytest.fixture
def repository():
    return DictRepository()


# Convenience builders for fixture trajectories

def make_issue(number: int, opener: str, body: str = "", labels=None, opened_at: datetime = T0) -> dict:
    return {
        "number": number,
        "id": number,
        "title": f"Issue {number}",
        "body": body,
        "state": "closed",
        "state_reason": None,
        "user": _user(opener),
        "labels": [{"name": label} for label in (labels or [])],
        "created_at": _iso(opened_at),
        "closed_at": _iso(opened_at + timedelta(hours=1)),
        "closed_by": _user(opener),
    }


def labeled_event(actor: str, label_name: str, ts: datetime) -> dict:
    return {"id": 0, "event": "labeled", "actor": _user(actor), "created_at": _iso(ts), "label": {"name": label_name}, "assignee": None, "commit_id": None}


def closed_event(actor: str, ts: datetime, state_reason: str | None) -> dict:
    return {"id": 0, "event": "closed", "actor": _user(actor), "created_at": _iso(ts),
            "label": None, "assignee": None, "commit_id": None}


def closed_timeline(actor: str, ts: datetime, state_reason: str | None) -> dict:
    return {"event": "closed", "actor": _user(actor), "created_at": _iso(ts), "state_reason": state_reason, "commit_id": None}


def comment(actor: str, body: str, ts: datetime, cid: int = 1) -> dict:
    return {"id": cid, "body": body, "user": _user(actor), "created_at": _iso(ts)}


def xref_timeline(pr_number: int, ts: datetime) -> dict:
    return {"event": "cross-referenced", "actor": None, "created_at": _iso(ts),
            "source_issue_number": pr_number, "source_is_pull_request": True}


def make_pr(number: int, opener: str, merged: bool, merged_by: str | None, opened_at: datetime, body: str = "") -> dict:
    return {
        "number": number,
        "id": number,
        "title": f"PR {number}",
        "body": body,
        "user": _user(opener),
        "created_at": _iso(opened_at),
        "merged": merged,
        "merged_by": _user(merged_by) if merged_by else None,
        "merged_at": _iso(opened_at + timedelta(minutes=30)) if merged else None,
        "state": "closed" if merged else "open",
        "requested_reviewers": [],
    }


def review(actor: str, state: str, ts: datetime) -> dict:
    return {"id": 0, "user": _user(actor), "state": state, "submitted_at": _iso(ts), "body": ""}
