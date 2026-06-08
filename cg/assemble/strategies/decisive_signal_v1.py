from __future__ import annotations

from dataclasses import dataclass

from ...schema.types import DecisionTrace, Event, LinkedPR, MentionEventRecord, RESOLUTION_SET, UserRef


@dataclass
class _TraceView:
    """Subset of DecisionTrace fields the §7 function needs."""
    input_state_opened_by: UserRef
    closure_type: str
    events: list[Event]
    linked_prs: list[LinkedPR]


class DecisiveSignalV1:
    """Verbatim implementation of trace_schema.md §7.

    Computes a [0,1] score for one (member, trajectory) pair.
    Take max across all of M's qualifying actions in the trajectory.
    """

    name = "decisive_signal_v1"

    def score(
        self,
        member: UserRef,
        trace: DecisionTrace,
        mention_record: MentionEventRecord | None = None,
    ) -> float:
        view = _TraceView(
            input_state_opened_by=trace.input_state.opened_by,
            closure_type=trace.outcome.closure_type,
            events=trace.events,
            linked_prs=trace.linked_prs,
        )
        base = self._score_view(member, view)

        # Engaged comm-member responder credit (v2):
        # comm_member who was mentioned, took post-mention action, and is
        # neither the closer nor the issue author earns partial credit.
        if (
            mention_record is not None
            and member.role == "comm_member"
            and view.closure_type in RESOLUTION_SET
            and mention_record.post_mention_actions
            and member.user_id != view.input_state_opened_by.user_id
            and not self._is_closer(member, view)
        ):
            base = max(base, 0.3)

        return min(base, 1.0)

    def _score_view(self, M: UserRef, t: _TraceView) -> float:
        issue_author_credit = (
            [0.2] if (M.user_id == t.input_state_opened_by.user_id and t.input_state_opened_by.role == "comm_member") else []
        )

        if t.closure_type == "merged_fix":
            candidates = list(issue_author_credit)
            merged = [pr for pr in t.linked_prs if pr.merged]
            for pr in merged:
                if pr.opened_by.user_id == M.user_id:
                    candidates.append(1.0)
                if pr.merged_by is not None and pr.merged_by.user_id == M.user_id:
                    candidates.append(0.9)
                for rev in pr.review_history:
                    if rev.actor.user_id != M.user_id:
                        continue
                    verdict = rev.payload.get("verdict")
                    if verdict == "approve":
                        candidates.append(0.7)
                    elif verdict == "request_changes":
                        candidates.append(0.5)
            if self._is_closer(M, t):
                candidates.append(0.6)
            return max(candidates, default=0.0)

        if t.closure_type == "duplicate_fix":
            candidates = list(issue_author_credit)
            if self._is_closer(M, t):
                candidates.append(1.0)
            return max(candidates, default=0.0)

        if t.closure_type == "closed_wontfix":
            candidates = list(issue_author_credit)
            if self._is_closer(M, t):
                candidates.append(1.0)
            return max(candidates, default=0.0)

        if t.closure_type == "closed_resolved_no_code":
            candidates = list(issue_author_credit)
            if self._is_closer(M, t):
                candidates.append(1.0)
            return max(candidates, default=0.0)

        # closed_stale or closed_other → no expertise to measure
        return 0.0

    @staticmethod
    def _is_closer(M: UserRef, t: _TraceView) -> bool:
        closes = [e for e in t.events if e.action_type == "close"]
        if not closes:
            return False
        return closes[-1].actor.user_id == M.user_id
