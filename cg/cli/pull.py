from __future__ import annotations

import json

from .. import config
from ..exceptions import CgError, NotFound
from ..ingest.adapters.pygithub_adapter import PyGithubAdapter
from ..ingest.cache import FilesystemCacheStore
from ..ingest.github_client import CachedGithubClient
from ..logging_setup import get_logger

log = get_logger(__name__)


def run_pull(*, repo: str, max_issues: int | None, graphql: bool = True) -> None:
    if not config.GITHUB_TOKEN:
        raise CgError("GITHUB_TOKEN not set")
    if graphql:
        from ..ingest.graphql_pull import run_pull_graphql
        run_pull_graphql(repo=repo, max_issues=max_issues)
        return
    cache = FilesystemCacheStore(config.CACHE_DIR)
    client = CachedGithubClient(PyGithubAdapter(config.GITHUB_TOKEN), cache)

    org = repo.split("/")[0]
    log.info("pull_org_members", org=org)
    org_members = client.list_members(org)
    log.info("pull_labels", repo=repo)
    labels = client.list_repo_labels(repo)
    label_names = {label["name"].lower() for label in labels}
    for lbl_set, kind in ((config.EXTERNAL_LABELS, "external"), (config.INTERNAL_LABELS, "internal")):
        missing = [lbl for lbl in lbl_set if lbl.lower() not in label_names]
        if missing:
            log.warning("label_marker_missing", kind=kind, missing=missing)

    log.info("pull_repo_inventory", repo=repo)
    inventory = client.get_default_branch_tree(repo)
    (config.DATA_DIR / "repo_inventory.json").write_text(json.dumps(inventory))

    # Issues pass.
    closer_logins: set[str] = set()
    merger_logins: set[str] = set()
    pulled = 0
    for issue in client.list_issues(repo, state="closed", max_count=max_issues):
        n = issue["number"]
        log.info("pull_issue", n=n)
        client.get_comments(repo, n)
        client.get_events(repo, n)
        timeline = client.get_timeline(repo, n)

        if (issue.get("closed_by") or {}).get("login"):
            closer_logins.add(issue["closed_by"]["login"])

        # Per-issue PR discovery + on-demand PR fetch.
        for item in timeline:
            if item.get("event") == "cross-referenced" and item.get("source_is_pull_request"):
                pr_num = item.get("source_issue_number")
                if pr_num is None:
                    continue
                try:
                    pr = client.get_pr(repo, pr_num)
                    client.get_pr_files(repo, pr_num)
                    client.get_pr_reviews(repo, pr_num)
                except NotFound as e:
                    # Cross-repo reference (PR lives in a fork or different repo) — skip.
                    log.warning("pr_not_found", issue=n, pr=pr_num, error=str(e))
                    continue
                if pr.get("merged_by"):
                    merger_logins.add(pr["merged_by"]["login"])

        pulled += 1
        if max_issues and pulled >= max_issues:
            break

    # Authority fallback set.
    public_logins = {m["login"] for m in org_members}
    comm_members = public_logins | closer_logins | merger_logins
    (config.DATA_DIR / "comm_members.json").write_text(json.dumps(sorted(comm_members)))
    log.info("pull_complete", issues=pulled, comm_members=len(comm_members))
