"""GraphQL bulk puller for langgraph closed issues.

Writes the *same* on-disk JSON cache shapes the REST puller produces, so the
build path (cg/assemble/*) is untouched. Mapping table lives in
poc/srccode/.claude/plans/happy-growing-summit.md.
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from typing import Any

import httpx

from .. import config
from ..exceptions import CgError, NetworkError, RateLimited
from ..ingest.adapters.pygithub_adapter import PyGithubAdapter
from ..ingest.cache import FilesystemCacheStore
from ..ingest.github_client import CachedGithubClient
from ..logging_setup import get_logger

log = get_logger(__name__)

GRAPHQL_URL = "https://api.github.com/graphql"

ISSUES_QUERY = """
query($owner: String!, $name: String!, $cursor: String) {
  rateLimit { limit cost remaining resetAt }
  repository(owner: $owner, name: $name) {
    issues(first: 100, states: CLOSED, after: $cursor,
           orderBy: {field: CREATED_AT, direction: ASC}) {
      pageInfo { hasNextPage endCursor }
      nodes {
        number
        databaseId
        title
        body
        createdAt
        closedAt
        stateReason
        author { __typename login ... on User { databaseId } ... on Bot { databaseId } }
        labels(first: 30) { nodes { name } }
        comments(first: 100) {
          nodes {
            databaseId
            body
            createdAt
            author { __typename login ... on User { databaseId } ... on Bot { databaseId } }
          }
        }
        timelineItems(first: 100, itemTypes: [
          CROSS_REFERENCED_EVENT, CLOSED_EVENT, REOPENED_EVENT,
          LABELED_EVENT, UNLABELED_EVENT, ASSIGNED_EVENT, UNASSIGNED_EVENT
        ]) {
          nodes {
            __typename
            ... on ClosedEvent {
              createdAt
              stateReason
              actor { __typename login }
            }
            ... on ReopenedEvent {
              createdAt
              actor { __typename login }
            }
            ... on LabeledEvent {
              createdAt
              actor { __typename login }
              label { name }
            }
            ... on UnlabeledEvent {
              createdAt
              actor { __typename login }
              label { name }
            }
            ... on AssignedEvent {
              createdAt
              actor { __typename login }
              assignee {
                __typename
                ... on User { login databaseId }
                ... on Bot { login databaseId }
              }
            }
            ... on UnassignedEvent {
              createdAt
              actor { __typename login }
              assignee {
                __typename
                ... on User { login databaseId }
                ... on Bot { login databaseId }
              }
            }
            ... on CrossReferencedEvent {
              createdAt
              actor { __typename login }
              source {
                __typename
                ... on PullRequest {
                  number
                  repository { nameWithOwner }
                }
                ... on Issue {
                  number
                  repository { nameWithOwner }
                }
              }
            }
          }
        }
      }
    }
  }
}
"""


def _build_pr_batch_query(numbers: list[int]) -> str:
    aliases = []
    for n in numbers:
        aliases.append(
            f"""
  pr{n}: pullRequest(number: {n}) {{
    number
    databaseId
    title
    body
    createdAt
    merged
    mergedAt
    state
    mergedBy {{ __typename login ... on User {{ databaseId }} ... on Bot {{ databaseId }} }}
    author {{ __typename login ... on User {{ databaseId }} ... on Bot {{ databaseId }} }}
    files(first: 100) {{ nodes {{ path }} }}
    reviews(first: 100) {{
      nodes {{
        databaseId
        state
        submittedAt
        body
        author {{ __typename login ... on User {{ databaseId }} ... on Bot {{ databaseId }} }}
      }}
    }}
  }}"""
        )
    return (
        "query($owner: String!, $name: String!) {\n"
        "  rateLimit { limit cost remaining resetAt }\n"
        "  repository(owner: $owner, name: $name) {\n"
        + "\n".join(aliases)
        + "\n  }\n}\n"
    )


class GraphQLClient:
    """Thin httpx client for GitHub GraphQL v4 with response-driven rate limiting."""

    def __init__(self, token: str):
        if not token:
            raise CgError("GITHUB_TOKEN not set")
        self._client = httpx.Client(
            headers={
                "Authorization": f"bearer {token}",
                "Accept": "application/vnd.github+json",
                "User-Agent": "cg-graphql-pull/1.0",
            },
            timeout=60.0,
        )
        self.last_rate_limit: dict[str, Any] | None = None
        self.total_cost: int = 0

    def close(self):
        self._client.close()

    @staticmethod
    def _parse_reset(iso_str: str | None) -> float:
        if not iso_str:
            return time.time() + 60
        # GraphQL returns ISO8601 with Z
        s = iso_str.replace("Z", "+00:00")
        try:
            return datetime.fromisoformat(s).timestamp()
        except Exception:
            return time.time() + 60

    def _maybe_sleep_before(self, expected_cost: int):
        rl = self.last_rate_limit
        if rl is None:
            return
        remaining = rl.get("remaining")
        if remaining is None:
            return
        if remaining < expected_cost * 2:
            reset_ts = self._parse_reset(rl.get("resetAt"))
            sleep_s = max(0.0, reset_ts - time.time() + 5.0)
            if sleep_s > 0:
                log.warning("graphql_sleep_pre", remaining=remaining, sleep_s=sleep_s)
                time.sleep(sleep_s)

    def query(self, query: str, variables: dict, expected_cost: int = 5) -> dict:
        self._maybe_sleep_before(expected_cost)
        sleeps = 0
        while True:
            try:
                resp = self._client.post(
                    GRAPHQL_URL, json={"query": query, "variables": variables}
                )
            except httpx.HTTPError as e:
                raise NetworkError(cause=e) from e

            if resp.status_code == 429:
                if sleeps >= 3:
                    raise RateLimited(retry_after=None)
                hdr = resp.headers.get("x-ratelimit-reset")
                reset_ts = float(hdr) if hdr else time.time() + 60
                sleep_s = max(0.0, reset_ts - time.time() + 5.0)
                log.warning("graphql_429", sleep_s=sleep_s)
                time.sleep(sleep_s)
                sleeps += 1
                continue

            if resp.status_code >= 500:
                if sleeps >= 3:
                    raise NetworkError(cause=Exception(f"HTTP {resp.status_code}"))
                time.sleep(2 ** sleeps)
                sleeps += 1
                continue

            if resp.status_code != 200:
                raise NetworkError(
                    cause=Exception(f"HTTP {resp.status_code}: {resp.text[:300]}")
                )

            data = resp.json()
            errors = data.get("errors") or []
            rate_limited_err = any(
                (e.get("type") == "RATE_LIMITED") for e in errors
            )
            if rate_limited_err:
                if sleeps >= 3:
                    raise RateLimited(retry_after=None)
                hdr = resp.headers.get("x-ratelimit-reset")
                reset_ts = float(hdr) if hdr else time.time() + 60
                sleep_s = max(0.0, reset_ts - time.time() + 5.0)
                log.warning("graphql_rate_limited", sleep_s=sleep_s)
                time.sleep(sleep_s)
                sleeps += 1
                continue
            if errors:
                # Some errors are partial-data-friendly (e.g. NOT_FOUND on one alias).
                # Surface them as warnings; return data anyway if present.
                non_fatal = all(
                    e.get("type") in ("NOT_FOUND",) for e in errors
                )
                if not non_fatal:
                    raise NetworkError(
                        cause=Exception(f"GraphQL errors: {errors[:3]}")
                    )
                log.warning("graphql_partial_errors", count=len(errors))

            rl = (data.get("data") or {}).get("rateLimit")
            if rl:
                self.last_rate_limit = rl
                self.total_cost += int(rl.get("cost", 0))
                log.info(
                    "graphql_rate_limit",
                    cost=rl.get("cost"),
                    remaining=rl.get("remaining"),
                    total_cost=self.total_cost,
                )
            return data.get("data") or {}


# ---- Mapping helpers ---------------------------------------------------------

_STATE_REASON_MAP = {
    "COMPLETED": "completed",
    "NOT_PLANNED": "not_planned",
    "DUPLICATE": "duplicate",
    "REOPENED": None,
}

_REVIEW_STATE_MAP = {
    "APPROVED": "APPROVED",
    "CHANGES_REQUESTED": "CHANGES_REQUESTED",
    "COMMENTED": "COMMENTED",
    "DISMISSED": "DISMISSED",
    "PENDING": "PENDING",
}


def _typename_to_type(typename: str | None) -> str:
    if typename == "Bot":
        return "Bot"
    return "User"


def _map_actor(node: dict | None) -> dict | None:
    """Map a GraphQL actor/author to REST user shape: {login, type, id}.

    Returns None for ghost users (author == null).
    """
    if not node:
        return None
    login = node.get("login")
    if not login:
        return None
    return {
        "login": login,
        "type": _typename_to_type(node.get("__typename")),
        "id": node.get("databaseId") or 0,
    }


def _map_assignee(node: dict | None) -> dict | None:
    return _map_actor(node)


def _map_state_reason(sr: str | None) -> str | None:
    if sr is None:
        return None
    return _STATE_REASON_MAP.get(sr, sr.lower())


def _terminal_closed_actor(timeline_nodes: list[dict]) -> dict | None:
    """Return REST-shaped closed_by user from the last ClosedEvent in the timeline."""
    closer = None
    for item in timeline_nodes:
        if item.get("__typename") == "ClosedEvent":
            closer = _map_actor(item.get("actor"))
    return closer


def map_issue(node: dict) -> dict:
    timeline_nodes = ((node.get("timelineItems") or {}).get("nodes")) or []
    return {
        "number": node["number"],
        "id": node.get("databaseId"),
        "title": node.get("title") or "",
        "body": node.get("body") or "",
        "state": "closed",
        "state_reason": _map_state_reason(node.get("stateReason")),
        "user": _map_actor(node.get("author")),
        "labels": [{"name": x.get("name")} for x in ((node.get("labels") or {}).get("nodes") or [])],
        "created_at": node.get("createdAt"),
        "closed_at": node.get("closedAt"),
        "closed_by": _terminal_closed_actor(timeline_nodes),
    }


def map_comments(node: dict) -> list[dict]:
    out = []
    for c in ((node.get("comments") or {}).get("nodes") or []):
        out.append(
            {
                "id": c.get("databaseId"),
                "body": c.get("body") or "",
                "user": _map_actor(c.get("author")),
                "created_at": c.get("createdAt"),
            }
        )
    return out


_EVENT_TYPE_TO_REST = {
    "LabeledEvent": "labeled",
    "UnlabeledEvent": "unlabeled",
    "AssignedEvent": "assigned",
    "UnassignedEvent": "unassigned",
    "ClosedEvent": "closed",
    "ReopenedEvent": "reopened",
}


def map_events(node: dict) -> list[dict]:
    """Issue events shape (REST /issues/{n}/events)."""
    out = []
    saw_closed = False
    for item in ((node.get("timelineItems") or {}).get("nodes") or []):
        t = item.get("__typename")
        rest_name = _EVENT_TYPE_TO_REST.get(t)
        if rest_name is None:
            continue
        row = {
            "id": 0,
            "event": rest_name,
            "actor": _map_actor(item.get("actor")),
            "created_at": item.get("createdAt"),
            "label": None,
            "assignee": None,
            "commit_id": None,
        }
        if t in ("LabeledEvent", "UnlabeledEvent"):
            lbl = item.get("label") or {}
            if lbl.get("name") is not None:
                row["label"] = {"name": lbl.get("name")}
        if t in ("AssignedEvent", "UnassignedEvent"):
            row["assignee"] = _map_assignee(item.get("assignee"))
        if t == "ClosedEvent":
            saw_closed = True
        out.append(row)
    # Synthesize a ClosedEvent if the issue is closed but the first-100 timelineItems
    # window didn't include it (long-tail issues with >100 events).
    if not saw_closed and node.get("closedAt"):
        out.append(
            {
                "id": 0,
                "event": "closed",
                "actor": None,
                "created_at": node.get("closedAt"),
                "label": None,
                "assignee": None,
                "commit_id": None,
            }
        )
    return out


def map_timeline(node: dict, repo: str) -> tuple[list[dict], list[int]]:
    """Timeline shape for assembler: CrossReferencedEvent (same repo only) + ClosedEvent (with stateReason).

    Returns (timeline_rows, linked_pr_numbers).
    """
    rows: list[dict] = []
    linked: list[int] = []
    saw_closed = False
    for item in ((node.get("timelineItems") or {}).get("nodes") or []):
        t = item.get("__typename")
        if t == "ClosedEvent":
            saw_closed = True
            rows.append(
                {
                    "event": "closed",
                    "actor": _map_actor(item.get("actor")),
                    "created_at": item.get("createdAt"),
                    "state_reason": _map_state_reason(item.get("stateReason")),
                    "commit_id": None,
                }
            )
        elif t == "CrossReferencedEvent":
            src = item.get("source") or {}
            src_type = src.get("__typename")
            src_repo = (src.get("repository") or {}).get("nameWithOwner")
            if src_repo and src_repo != repo:
                # Drop cross-repo references at the source.
                continue
            src_num = src.get("number")
            is_pr = src_type == "PullRequest"
            row = {
                "event": "cross-referenced",
                "actor": _map_actor(item.get("actor")),
                "created_at": item.get("createdAt"),
                "source_issue_number": src_num,
                "source_is_pull_request": is_pr,
            }
            rows.append(row)
            if is_pr and src_num is not None:
                linked.append(src_num)
    if not saw_closed and node.get("closedAt"):
        rows.append(
            {
                "event": "closed",
                "actor": None,
                "created_at": node.get("closedAt"),
                "state_reason": _map_state_reason(node.get("stateReason")),
                "commit_id": None,
            }
        )
    return rows, linked


def map_pr(node: dict) -> dict:
    return {
        "number": node["number"],
        "id": node.get("databaseId"),
        "title": node.get("title") or "",
        "body": node.get("body") or "",
        "user": _map_actor(node.get("author")),
        "created_at": node.get("createdAt"),
        "merged": bool(node.get("merged")),
        "merged_by": _map_actor(node.get("mergedBy")) if node.get("mergedBy") else None,
        "merged_at": node.get("mergedAt"),
        "state": (node.get("state") or "").lower() or "open",
        "requested_reviewers": [],
    }


def map_pr_files(node: dict) -> list[dict]:
    return [
        {"filename": f.get("path"), "status": None}
        for f in ((node.get("files") or {}).get("nodes") or [])
    ]


def map_pr_reviews(node: dict) -> list[dict]:
    out = []
    for r in ((node.get("reviews") or {}).get("nodes") or []):
        out.append(
            {
                "id": r.get("databaseId"),
                "user": _map_actor(r.get("author")),
                "state": _REVIEW_STATE_MAP.get(r.get("state"), r.get("state")),
                "submitted_at": r.get("submittedAt"),
                "body": r.get("body") or "",
            }
        )
    return out


# ---- Orchestration -----------------------------------------------------------


def _chunks(items: list[int], n: int):
    for i in range(0, len(items), n):
        yield items[i : i + n]


def run_pull_graphql(repo: str, max_issues: int | None) -> None:
    if not config.GITHUB_TOKEN:
        raise CgError("GITHUB_TOKEN not set")

    owner, name = repo.split("/", 1)
    cache = FilesystemCacheStore(config.CACHE_DIR)
    rest_client = CachedGithubClient(PyGithubAdapter(config.GITHUB_TOKEN), cache)
    gql = GraphQLClient(config.GITHUB_TOKEN)

    try:
        # --- Org members + labels + repo inventory (cheap REST) ---
        log.info("pull_org_members", org=owner)
        org_members = rest_client.list_members(owner)
        log.info("pull_labels", repo=repo)
        labels = rest_client.list_repo_labels(repo)
        label_names = {label["name"].lower() for label in labels}
        for lbl_set, kind in (
            (config.EXTERNAL_LABELS, "external"),
            (config.INTERNAL_LABELS, "internal"),
        ):
            missing = [lbl for lbl in lbl_set if lbl.lower() not in label_names]
            if missing:
                log.warning("label_marker_missing", kind=kind, missing=missing)

        log.info("pull_repo_inventory", repo=repo)
        inventory = rest_client.get_default_branch_tree(repo)
        config.DATA_DIR.mkdir(parents=True, exist_ok=True)
        (config.DATA_DIR / "repo_inventory.json").write_text(json.dumps(inventory))

        # --- Issues via GraphQL paginated ---
        closer_logins: set[str] = set()
        merger_logins: set[str] = set()
        all_numbers: list[int] = []
        all_linked: set[int] = set()
        cursor: str | None = None
        pulled = 0

        while True:
            data = gql.query(
                ISSUES_QUERY,
                {"owner": owner, "name": name, "cursor": cursor},
                expected_cost=3,
            )
            repo_node = (data.get("repository") or {})
            issues_conn = repo_node.get("issues") or {}
            nodes = issues_conn.get("nodes") or []
            page_info = issues_conn.get("pageInfo") or {}

            for node in nodes:
                n = node["number"]
                issue_dict = map_issue(node)
                comments = map_comments(node)
                events = map_events(node)
                timeline, linked = map_timeline(node, repo)

                cache.put("issues", str(n), issue_dict)
                cache.put("issue_comments", str(n), comments)
                cache.put("issue_events", str(n), events)
                cache.put("issue_timeline", str(n), timeline)

                if (issue_dict.get("closed_by") or {}).get("login"):
                    closer_logins.add(issue_dict["closed_by"]["login"])

                all_numbers.append(n)
                for pr_num in linked:
                    all_linked.add(pr_num)

                pulled += 1
                log.info("pull_issue", n=n, pulled=pulled)
                if max_issues and pulled >= max_issues:
                    break

            if max_issues and pulled >= max_issues:
                break
            if not page_info.get("hasNextPage"):
                break
            cursor = page_info.get("endCursor")

        # Write issues index (closed)
        index_key = f"{repo.replace('/', '_')}_closed"
        cache.put("issues_index", index_key, all_numbers)
        log.info("issues_index_written", count=len(all_numbers))

        # --- PR batches ---
        sorted_prs = sorted(all_linked)
        log.info("pull_prs_start", count=len(sorted_prs))
        for batch in _chunks(sorted_prs, 50):
            query_str = _build_pr_batch_query(batch)
            data = gql.query(query_str, {"owner": owner, "name": name}, expected_cost=3)
            repo_node = data.get("repository") or {}
            for n in batch:
                node = repo_node.get(f"pr{n}")
                if not node:
                    # Cross-repo PR or deleted — skip silently.
                    log.warning("pr_missing", pr=n)
                    continue
                pr_dict = map_pr(node)
                cache.put("prs", str(n), pr_dict)
                cache.put("pr_files", str(n), map_pr_files(node))
                cache.put("pr_reviews", str(n), map_pr_reviews(node))
                if pr_dict.get("merged_by") and pr_dict["merged_by"].get("login"):
                    merger_logins.add(pr_dict["merged_by"]["login"])

        # --- Authority fallback ---
        public_logins = {m["login"] for m in org_members}
        comm_members = public_logins | closer_logins | merger_logins
        (config.DATA_DIR / "comm_members.json").write_text(
            json.dumps(sorted(comm_members))
        )
        log.info(
            "pull_complete",
            issues=pulled,
            prs=len(sorted_prs),
            comm_members=len(comm_members),
            graphql_total_cost=gql.total_cost,
        )
    finally:
        gql.close()
