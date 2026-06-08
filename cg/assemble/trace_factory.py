from __future__ import annotations

import structlog

from .. import config
from ..logging_setup import get_logger
from ..ports import FileExtractor, IssueFetcher, PRFetcher
from ..schema.types import DecisionTrace
from .event_builder import EventBuilder
from .input_state import build_input_state
from .mentions import build_mention_events
from .pr_discovery import linked_pr_numbers
from .pr_enricher import PrEnricher
from .roles import RoleResolver
from .strategies.closure_v1 import ClosureV1
from .strategies.decisive_signal_v1 import DecisiveSignalV1
from .strategies.trajectory_rules_v1 import TrajectoryTypeV1

log = get_logger(__name__)


class TraceFactory:
    def __init__(
        self,
        *,
        repo: str,
        issue_fetcher: IssueFetcher,
        pr_fetcher: PRFetcher,
        role_resolver: RoleResolver,
        file_extractor: FileExtractor,
        comm_members: set[str],
        closure: ClosureV1 | None = None,
        decisive: DecisiveSignalV1 | None = None,
        trajectory: TrajectoryTypeV1 | None = None,
    ):
        self._repo = repo
        self._issues = issue_fetcher
        self._roles = role_resolver
        self._files = file_extractor
        self._comm = comm_members
        self._enricher = PrEnricher(repo, pr_fetcher, role_resolver)
        self._closure = closure or ClosureV1()
        self._decisive = decisive or DecisiveSignalV1()
        self._trajectory = trajectory or TrajectoryTypeV1()

    def build(self, issue: dict) -> DecisionTrace:
        n = issue["number"]
        structlog.contextvars.bind_contextvars(issue_id=n)

        comments = self._issues.get_comments(self._repo, n)
        raw_events = self._issues.get_events(self._repo, n)
        timeline = self._issues.get_timeline(self._repo, n)

        builder = EventBuilder(self._roles, self._files, self._comm)

        # Issue body @-mentions (M0_body).
        opened_at = _parse_dt(issue["created_at"])
        user = issue.get("user") or {}
        opener_initial = self._roles.resolve(user.get("login"), user.get("type"))
        builder.add_body_mentions(body=issue.get("body", ""), opened_at=opened_at, opener=opener_initial)

        for c in comments:
            builder.add_comment(c)
        for ev in raw_events:
            builder.add_issue_event(ev)
        # Timeline endpoint sometimes carries state_reason that events misses.
        for ti in timeline:
            builder.add_timeline_close(ti)

        # PR linkage.
        pr_numbers = linked_pr_numbers(timeline, issue.get("body", ""))
        linked_prs = []
        all_review_events = []
        for pr_num in pr_numbers:
            try:
                linked, review_events = self._enricher.enrich(pr_num, n)
            except Exception as e:
                log.warning("pr_enrich_failed", pr=pr_num, error=str(e))
                continue
            linked_prs.append(linked)
            builder.add_pr_link(linked)
            all_review_events.extend(review_events)
        builder.add_review_events(all_review_events)

        events_partial = builder.build()

        # Input state built off the partial events (label state needs label_add events).
        input_state = build_input_state(
            issue=issue,
            issue_events=events_partial,
            role_resolver=self._roles,
            file_extractor=self._files,
            comm_members=self._comm,
        )

        outcome = self._closure.classify(events_partial, linked_prs, input_state.opened_by)
        trajectory_code = self._trajectory.classify(
            events_partial, outcome, linked_prs, input_state.opened_by
        )
        mention_events = build_mention_events(
            events=events_partial,
            input_state=input_state,
            linked_prs=linked_prs,
            comm_members=self._comm,
            role_resolver=self._roles,
        )

        trace = DecisionTrace(
            schema_version=config.SCHEMA_VERSION,
            input_state=input_state,
            events=events_partial,
            linked_prs=linked_prs,
            outcome=outcome,
            mention_events=mention_events,
            trajectory_type_code=trajectory_code,
        )

        for rec in trace.mention_events:
            rec.decisive_signal = self._decisive.score(rec.mentioned, trace, rec)

        structlog.contextvars.unbind_contextvars("issue_id")
        return trace


def _parse_dt(s: str):
    from datetime import datetime
    return datetime.fromisoformat(s.replace("Z", "+00:00"))
