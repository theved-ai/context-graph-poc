from __future__ import annotations

from datetime import datetime
from typing import Iterable

from ..ports import PRFetcher
from ..schema.types import Event, LinkedPR, UserRef
from .pr_discovery import fallback_pr_link_phrase
from .roles import RoleResolver

_REVIEW_VERDICT_MAP = {
    "APPROVED": "approve",
    "CHANGES_REQUESTED": "request_changes",
    "COMMENTED": "comment",
}


def _parse_dt(s: str | None) -> datetime | None:
    if not s:
        return None
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


class PrEnricher:
    def __init__(self, repo: str, pr_fetcher: PRFetcher, roles: RoleResolver):
        self._repo = repo
        self._pr = pr_fetcher
        self._roles = roles

    def enrich(self, pr_number: int, target_issue_number: int) -> tuple[LinkedPR, list[Event]]:
        pr = self._pr.get_pr(self._repo, pr_number)
        files = self._pr.get_pr_files(self._repo, pr_number)
        reviews = self._pr.get_pr_reviews(self._repo, pr_number)

        opener_login = (pr.get("user") or {}).get("login")
        opener_type = (pr.get("user") or {}).get("type")
        opened_by = self._roles.resolve(opener_login, opener_type)

        merged_by = None
        if pr.get("merged_by"):
            mb = pr["merged_by"]
            merged_by = self._roles.resolve(mb.get("login"), mb.get("type"))

        review_events: list[Event] = []
        for r in reviews:
            verdict_raw = (r.get("state") or "").upper()
            verdict = _REVIEW_VERDICT_MAP.get(verdict_raw)
            if verdict is None:
                continue
            reviewer = self._roles.resolve((r.get("user") or {}).get("login"), (r.get("user") or {}).get("type"))
            ts = _parse_dt(r.get("submitted_at"))
            if ts is None:
                continue
            review_events.append(
                Event(
                    timestamp=ts,
                    actor=reviewer,
                    action_type="review_verdict",
                    target=reviewer,
                    payload={"pr_id": pr_number, "verdict": verdict, "body": r.get("body", "")},
                )
            )

        linked = LinkedPR(
            pr_id=pr_number,
            opened_by=opened_by,
            opened_at=_parse_dt(pr.get("created_at")) or datetime.min,
            files_touched=[f["filename"] for f in files],
            review_history=review_events,
            merged=bool(pr.get("merged")),
            merged_by=merged_by,
            merged_at=_parse_dt(pr.get("merged_at")),
            closes_via_link_phrase=fallback_pr_link_phrase(pr.get("body", ""), target_issue_number),
        )
        return linked, review_events


def merge_review_events_into(events: list[Event], review_events: Iterable[Event]) -> list[Event]:
    out = list(events) + list(review_events)
    out.sort(key=lambda e: e.timestamp)
    return out


__all__ = ["PrEnricher", "merge_review_events_into", "UserRef"]
