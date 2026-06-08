from __future__ import annotations

from ...schema.types import ClosureType, Event, LinkedPR, Outcome, UserRef


class ClosureV1:
    """Implements trace_schema §6: deterministic closure_type assignment from the terminal close event."""

    name = "closure_v1"

    def classify(self, events: list[Event], linked_prs: list[LinkedPR], opener: UserRef) -> Outcome:
        closes = [e for e in events if e.action_type == "close"]
        if not closes:
            raise ValueError("trace has no close event")
        terminal = closes[-1]
        state_reason = terminal.payload.get("state_reason")

        merged_prs = [pr for pr in linked_prs if pr.merged]
        closure_type: ClosureType

        if state_reason == "completed":
            if merged_prs:
                closure_type = "merged_fix"
            elif self._is_resolved_no_code(events, terminal, opener):
                closure_type = "closed_resolved_no_code"
            else:
                closure_type = "closed_other"
        elif state_reason == "duplicate":
            closure_type = "duplicate_fix"
        elif state_reason == "not_planned":
            closure_type = "closed_wontfix"
        elif state_reason is None:
            actor: UserRef = terminal.actor
            closure_type = "closed_stale" if actor.role == "bot" else "closed_other"
        else:
            closure_type = "closed_other"

        opens = [e for e in events if e.action_type == "reopen"]
        reopen_count = len(opens)

        opened_at = events[0].timestamp if events else terminal.timestamp
        return Outcome(
            closure_type=closure_type,
            state_reason=state_reason,
            closed_by=terminal.actor,
            closed_at=terminal.timestamp,
            time_to_close_seconds=int((terminal.timestamp - opened_at).total_seconds()),
            reopen_count=reopen_count,
        )

    @staticmethod
    def _is_resolved_no_code(events: list[Event], terminal: Event, opener: UserRef) -> bool:
        closer = terminal.actor
        if closer.role != "comm_member":
            return False
        if opener.user_id == closer.user_id:
            return False
        # Engagement gate: closer made >=1 comment at or before the terminal close.
        for e in events:
            if e is terminal:
                continue
            if e.timestamp > terminal.timestamp:
                continue
            if e.action_type == "comment" and e.actor.user_id == closer.user_id:
                return True
        return False
