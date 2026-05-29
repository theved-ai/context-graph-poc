from __future__ import annotations

import re

from .. import config

_LINK_RE = re.compile(config.PR_LINK_REGEX, re.IGNORECASE)


def linked_pr_numbers(timeline: list[dict], issue_body: str = "") -> list[int]:
    """Authoritative: issue's own timeline `cross-referenced` / `closed` events that point at a PR."""
    found: dict[int, None] = {}
    for item in timeline:
        if item.get("event") == "cross-referenced" and item.get("source_is_pull_request"):
            n = item.get("source_issue_number")
            if isinstance(n, int):
                found.setdefault(n, None)
        elif item.get("event") == "closed" and item.get("commit_id"):
            # commit-based close — the PR linkage will surface via the PR's own merge metadata,
            # but the issue timeline alone doesn't give us the PR number here.
            continue
    return list(found.keys())


def fallback_pr_link_phrase(pr_body: str, target_issue_number: int) -> str | None:
    """If a PR body says 'fixes #N' for our issue, return the phrase used. Used only when the
    timeline missed the linkage."""
    for match in _LINK_RE.finditer(pr_body or ""):
        if int(match.group(1)) == target_issue_number:
            return match.group(0).split()[0].lower()
    return None
