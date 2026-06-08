from __future__ import annotations

import json
import os
from pathlib import Path
from unittest import mock


def _fixture_issue_node() -> dict:
    return {
        "number": 42,
        "databaseId": 4200,
        "title": "graph compile fails on cycles",
        "body": "see runner.py",
        "createdAt": "2026-01-01T00:00:00Z",
        "closedAt": "2026-01-02T00:00:00Z",
        "stateReason": "COMPLETED",
        "author": {"__typename": "User", "login": "alice", "databaseId": 1},
        "labels": {"nodes": [{"name": "bug"}, {"name": "external"}]},
        "comments": {
            "nodes": [
                {
                    "databaseId": 1001,
                    "body": "I can reproduce",
                    "createdAt": "2026-01-01T01:00:00Z",
                    "author": {"__typename": "User", "login": "bob", "databaseId": 2},
                },
                {
                    "databaseId": 1002,
                    "body": "Working on a fix",
                    "createdAt": "2026-01-01T02:00:00Z",
                    "author": {"__typename": "Bot", "login": "ghost-bot", "databaseId": 3},
                },
            ]
        },
        "timelineItems": {
            "nodes": [
                {
                    "__typename": "LabeledEvent",
                    "createdAt": "2026-01-01T00:05:00Z",
                    "actor": {"__typename": "User", "login": "alice"},
                    "label": {"name": "bug"},
                },
                {
                    "__typename": "CrossReferencedEvent",
                    "createdAt": "2026-01-01T03:00:00Z",
                    "actor": {"__typename": "User", "login": "bob"},
                    "source": {
                        "__typename": "PullRequest",
                        "number": 99,
                        "repository": {"nameWithOwner": "langchain-ai/langgraph"},
                    },
                },
                {
                    # Cross-repo ref — must be dropped.
                    "__typename": "CrossReferencedEvent",
                    "createdAt": "2026-01-01T04:00:00Z",
                    "actor": {"__typename": "User", "login": "bob"},
                    "source": {
                        "__typename": "PullRequest",
                        "number": 7,
                        "repository": {"nameWithOwner": "someone/fork"},
                    },
                },
                {
                    "__typename": "ClosedEvent",
                    "createdAt": "2026-01-02T00:00:00Z",
                    "stateReason": "COMPLETED",
                    "actor": {"__typename": "User", "login": "carol"},
                },
            ]
        },
    }


def _fixture_pr_node() -> dict:
    return {
        "number": 99,
        "databaseId": 9900,
        "title": "fix cycles",
        "body": "Fixes #42",
        "createdAt": "2026-01-01T03:00:00Z",
        "merged": True,
        "mergedAt": "2026-01-02T00:00:00Z",
        "state": "MERGED",
        "mergedBy": {"__typename": "User", "login": "carol", "databaseId": 9},
        "author": {"__typename": "User", "login": "bob", "databaseId": 2},
        "files": {"nodes": [{"path": "runner.py"}, {"path": "libs/core/runner.py"}]},
        "reviews": {
            "nodes": [
                {
                    "databaseId": 5001,
                    "state": "APPROVED",
                    "submittedAt": "2026-01-01T23:00:00Z",
                    "body": "lgtm",
                    "author": {"__typename": "User", "login": "carol", "databaseId": 9},
                }
            ]
        },
    }


def test_pure_mapping_functions():
    from cg.ingest import graphql_pull as gp

    node = _fixture_issue_node()
    issue = gp.map_issue(node)
    assert issue["number"] == 42
    assert issue["id"] == 4200
    assert issue["state"] == "closed"
    assert issue["state_reason"] == "completed"
    assert issue["user"] == {"login": "alice", "type": "User", "id": 1}
    assert issue["labels"] == [{"name": "bug"}, {"name": "external"}]
    assert issue["created_at"] == "2026-01-01T00:00:00Z"
    assert issue["closed_at"] == "2026-01-02T00:00:00Z"
    assert issue["closed_by"] == {"login": "carol", "type": "User", "id": 0}

    comments = gp.map_comments(node)
    assert len(comments) == 2
    assert comments[0] == {
        "id": 1001,
        "body": "I can reproduce",
        "user": {"login": "bob", "type": "User", "id": 2},
        "created_at": "2026-01-01T01:00:00Z",
    }
    # Bot typename → "Bot"
    assert comments[1]["user"]["type"] == "Bot"

    events = gp.map_events(node)
    # LabeledEvent + ClosedEvent are events; CrossReferenced is NOT.
    kinds = [e["event"] for e in events]
    assert kinds == ["labeled", "closed"]
    assert events[0]["label"] == {"name": "bug"}
    assert events[1]["actor"]["login"] == "carol"

    timeline, linked = gp.map_timeline(node, "langchain-ai/langgraph")
    # Same-repo PR ref kept, cross-repo dropped, ClosedEvent included with state_reason.
    events_t = [t["event"] for t in timeline]
    assert events_t.count("cross-referenced") == 1
    assert events_t.count("closed") == 1
    closed_row = [t for t in timeline if t["event"] == "closed"][0]
    assert closed_row["state_reason"] == "completed"
    xref_row = [t for t in timeline if t["event"] == "cross-referenced"][0]
    assert xref_row["source_issue_number"] == 99
    assert xref_row["source_is_pull_request"] is True
    assert linked == [99]


def test_pr_mapping():
    from cg.ingest import graphql_pull as gp

    node = _fixture_pr_node()
    pr = gp.map_pr(node)
    assert pr["number"] == 99
    assert pr["merged"] is True
    assert pr["merged_by"] == {"login": "carol", "type": "User", "id": 9}
    assert pr["state"] == "merged"
    assert pr["user"] == {"login": "bob", "type": "User", "id": 2}

    files = gp.map_pr_files(node)
    assert files == [
        {"filename": "runner.py", "status": None},
        {"filename": "libs/core/runner.py", "status": None},
    ]

    reviews = gp.map_pr_reviews(node)
    assert reviews == [
        {
            "id": 5001,
            "user": {"login": "carol", "type": "User", "id": 9},
            "state": "APPROVED",
            "submitted_at": "2026-01-01T23:00:00Z",
            "body": "lgtm",
        }
    ]


def test_run_pull_graphql_writes_rest_shapes(tmp_path, monkeypatch):
    """End-to-end mapping check: stub the GraphQLClient + REST adapter and verify
    the on-disk JSON files match the REST contract the assembler reads."""
    # Override DATA_DIR before importing config-derived modules.
    monkeypatch.setenv("CG_DATA_DIR", str(tmp_path))
    monkeypatch.setenv("GITHUB_TOKEN", "ghp_fake")

    # Reload config + downstream modules so DATA_DIR/CACHE_DIR pick up the env.
    import importlib

    import cg.config as cfg
    importlib.reload(cfg)
    from cg.ingest import graphql_pull as gp
    importlib.reload(gp)

    issue_data = {
        "repository": {
            "issues": {
                "pageInfo": {"hasNextPage": False, "endCursor": None},
                "nodes": [_fixture_issue_node()],
            }
        }
    }
    pr_data = {"repository": {"pr99": _fixture_pr_node()}}

    fake_gql = mock.MagicMock()
    fake_gql.query.side_effect = [issue_data, pr_data]
    fake_gql.total_cost = 4

    fake_rest = mock.MagicMock()
    fake_rest.list_members.return_value = [{"login": "alice", "id": 1}]
    fake_rest.list_repo_labels.return_value = [
        {"name": "external"},
        {"name": "internal"},
    ]
    fake_rest.get_default_branch_tree.return_value = ["runner.py", "libs/core/runner.py"]

    monkeypatch.setattr(gp, "GraphQLClient", lambda token: fake_gql)
    monkeypatch.setattr(gp, "CachedGithubClient", lambda adapter, cache: fake_rest)
    monkeypatch.setattr(gp, "PyGithubAdapter", lambda token: None)

    gp.run_pull_graphql(repo="langchain-ai/langgraph", max_issues=10)

    cache_root = Path(tmp_path) / "cache"
    issue = json.loads((cache_root / "issues" / "42.json").read_text())
    assert issue["state"] == "closed"
    assert issue["state_reason"] == "completed"
    assert issue["closed_by"]["login"] == "carol"

    comments = json.loads((cache_root / "issue_comments" / "42.json").read_text())
    assert len(comments) == 2

    events = json.loads((cache_root / "issue_events" / "42.json").read_text())
    assert [e["event"] for e in events] == ["labeled", "closed"]

    timeline = json.loads((cache_root / "issue_timeline" / "42.json").read_text())
    xrefs = [t for t in timeline if t["event"] == "cross-referenced"]
    assert len(xrefs) == 1
    assert xrefs[0]["source_issue_number"] == 99

    index = json.loads(
        (cache_root / "issues_index" / "langchain-ai_langgraph_closed.json").read_text()
    )
    assert index == [42]

    pr = json.loads((cache_root / "prs" / "99.json").read_text())
    assert pr["merged"] is True
    assert pr["merged_by"]["login"] == "carol"

    pr_files = json.loads((cache_root / "pr_files" / "99.json").read_text())
    assert pr_files[0] == {"filename": "runner.py", "status": None}

    pr_reviews = json.loads((cache_root / "pr_reviews" / "99.json").read_text())
    assert pr_reviews[0]["state"] == "APPROVED"

    comm = json.loads((Path(tmp_path) / "comm_members.json").read_text())
    # alice (org member) + carol (closer + merger)
    assert "alice" in comm
    assert "carol" in comm
