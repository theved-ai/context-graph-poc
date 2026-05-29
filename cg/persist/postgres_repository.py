from __future__ import annotations

from dataclasses import asdict
from datetime import datetime
from typing import Iterable

from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from ..exceptions import PersistError, WriteConflict
from ..schema.types import (
    DecisionTrace,
    Event,
    InputState,
    LinkedPR,
    MentionEventRecord,
    Outcome,
    UserRef,
)
from .db import get_session
from .models import (
    DecisionTraceRow,
    EventRow,
    LinkedPrRow,
    MentionEventRow,
    OutcomeRow,
)


def _userref(d: dict | None) -> UserRef:
    if d is None:
        return UserRef("<unknown>", "ext_member")
    return UserRef(user_id=d["user_id"], role=d["role"])


def _input_state_to_json(s: InputState) -> dict:
    d = asdict(s)
    d["opened_at"] = s.opened_at.isoformat()
    return d


def _event_to_row(trace_id: int, idx: int, e: Event) -> EventRow:
    target_kind: str | None
    target_value: str | None
    if isinstance(e.target, UserRef):
        target_kind, target_value = "user", e.target.user_id
    elif isinstance(e.target, str):
        target_kind, target_value = "string", e.target
    elif e.target is None:
        target_kind, target_value = None, None
    else:
        target_kind, target_value = "object", str(e.target)
    payload = dict(e.payload)
    # UserRef inside payload (e.g. review_verdict target) → dict
    for k, v in list(payload.items()):
        if isinstance(v, UserRef):
            payload[k] = asdict(v)
    return EventRow(
        trace_id=trace_id,
        event_index=idx,
        timestamp=e.timestamp,
        actor_login=e.actor.user_id,
        actor_role=e.actor.role,
        action_type=e.action_type,
        target_kind=target_kind,
        target_value=target_value,
        payload=payload,
    )


def _review_history_to_json(events: list[Event]) -> list:
    out = []
    for e in events:
        out.append({
            "timestamp": e.timestamp.isoformat(),
            "actor": asdict(e.actor),
            "action_type": e.action_type,
            "payload": {k: (asdict(v) if isinstance(v, UserRef) else v) for k, v in e.payload.items()},
        })
    return out


class PostgresTraceRepository:
    def __init__(self, session_factory=get_session):
        self._sf = session_factory

    def upsert(self, trace: DecisionTrace) -> None:
        try:
            with self._sf() as s:  # type: Session
                self._upsert_in_session(s, trace)
                s.commit()
        except Exception as e:
            raise PersistError(f"upsert failed: {e}") from e

    def _upsert_in_session(self, s: Session, trace: DecisionTrace) -> None:
        issue_id = trace.input_state.issue_id

        # Replace child rows by deleting first (simple, deterministic).
        s.query(EventRow).filter_by(trace_id=issue_id).delete()
        s.query(LinkedPrRow).filter_by(trace_id=issue_id).delete()
        s.query(MentionEventRow).filter_by(trace_id=issue_id).delete()
        s.query(OutcomeRow).filter_by(trace_id=issue_id).delete()

        # Root upsert.
        root_stmt = pg_insert(DecisionTraceRow).values(
            issue_id=issue_id,
            schema_version=trace.schema_version,
            trajectory_type_code=trace.trajectory_type_code,
            input_state=_input_state_to_json(trace.input_state),
            opened_at=trace.input_state.opened_at,
            opened_by_login=trace.input_state.opened_by.user_id,
            opened_by_role=trace.input_state.opened_by.role,
        )
        root_stmt = root_stmt.on_conflict_do_update(
            index_elements=["issue_id"],
            set_={
                "schema_version": root_stmt.excluded.schema_version,
                "trajectory_type_code": root_stmt.excluded.trajectory_type_code,
                "input_state": root_stmt.excluded.input_state,
                "opened_at": root_stmt.excluded.opened_at,
                "opened_by_login": root_stmt.excluded.opened_by_login,
                "opened_by_role": root_stmt.excluded.opened_by_role,
            },
        )
        s.execute(root_stmt)

        for i, e in enumerate(trace.events):
            s.add(_event_to_row(issue_id, i, e))

        for pr in trace.linked_prs:
            s.add(LinkedPrRow(
                trace_id=issue_id,
                pr_id=pr.pr_id,
                opened_by_login=pr.opened_by.user_id,
                opened_at=pr.opened_at,
                files_touched=list(pr.files_touched),
                merged=pr.merged,
                merged_by_login=pr.merged_by.user_id if pr.merged_by else None,
                merged_at=pr.merged_at,
                closes_via_link_phrase=pr.closes_via_link_phrase,
                review_history=_review_history_to_json(pr.review_history),
            ))

        s.add(OutcomeRow(
            trace_id=issue_id,
            closure_type=trace.outcome.closure_type,
            state_reason=trace.outcome.state_reason,
            closed_by_login=trace.outcome.closed_by.user_id,
            closed_at=trace.outcome.closed_at,
            time_to_close_seconds=trace.outcome.time_to_close_seconds,
            reopen_count=trace.outcome.reopen_count,
        ))

        seen_pks: set[tuple[int, int]] = set()
        for m in trace.mention_events:
            idx = m.event_index
            # Synthetic M4 records share event_index=-1; give each a unique negative idx.
            while (issue_id, idx) in seen_pks:
                idx -= 1
            seen_pks.add((issue_id, idx))
            s.add(MentionEventRow(
                trace_id=issue_id,
                event_index=idx,
                placement=m.placement,
                mentioner_login=m.mentioner.user_id if m.mentioner else None,
                mentioned_login=m.mentioned.user_id,
                mentioned_role=m.mentioned.role,
                decisive_signal=m.decisive_signal,
                state_at_mention=_input_state_to_json(m.state_at_mention),
                post_mention_action_indices=list(m.post_mention_actions),
            ))

    def get(self, issue_id: int) -> DecisionTrace | None:
        with self._sf() as s:
            row = s.get(DecisionTraceRow, issue_id)
            if row is None:
                return None
            return _row_to_trace(row)

    def all_traces(self) -> Iterable[DecisionTrace]:
        with self._sf() as s:
            for row in s.query(DecisionTraceRow).all():
                yield _row_to_trace(row)


def _row_to_trace(row: DecisionTraceRow) -> DecisionTrace:
    input_state_dict = dict(row.input_state)
    input_state_dict["opened_at"] = datetime.fromisoformat(input_state_dict["opened_at"])
    input_state_dict["opened_by"] = _userref(input_state_dict["opened_by"])
    input_state_dict["body_mentioned_users"] = [_userref(u) for u in input_state_dict.get("body_mentioned_users", [])]
    input_state = InputState(**input_state_dict)

    events = [
        Event(
            timestamp=e.timestamp,
            actor=UserRef(e.actor_login, e.actor_role),  # type: ignore[arg-type]
            action_type=e.action_type,  # type: ignore[arg-type]
            target=e.target_value if e.target_kind == "string" else (
                UserRef(e.target_value, "ext_member") if e.target_kind == "user" else None
            ),
            payload=e.payload or {},
        )
        for e in sorted(row.events, key=lambda x: x.event_index)
    ]

    linked_prs = [
        LinkedPR(
            pr_id=p.pr_id,
            opened_by=UserRef(p.opened_by_login, "ext_member"),  # type: ignore[arg-type]
            opened_at=p.opened_at,
            files_touched=list(p.files_touched or []),
            review_history=[],
            merged=p.merged,
            merged_by=UserRef(p.merged_by_login, "ext_member") if p.merged_by_login else None,  # type: ignore[arg-type]
            merged_at=p.merged_at,
            closes_via_link_phrase=p.closes_via_link_phrase,
        )
        for p in row.linked_prs
    ]

    o = row.outcome
    outcome = Outcome(
        closure_type=o.closure_type,  # type: ignore[arg-type]
        state_reason=o.state_reason,
        closed_by=UserRef(o.closed_by_login, "ext_member"),  # type: ignore[arg-type]
        closed_at=o.closed_at,
        time_to_close_seconds=o.time_to_close_seconds,
        reopen_count=o.reopen_count,
    )

    mentions = [
        MentionEventRecord(
            event_index=m.event_index,
            placement=m.placement,  # type: ignore[arg-type]
            mentioner=UserRef(m.mentioner_login, "ext_member") if m.mentioner_login else None,  # type: ignore[arg-type]
            mentioned=UserRef(m.mentioned_login, m.mentioned_role),  # type: ignore[arg-type]
            state_at_mention=input_state,
            post_mention_actions=list(m.post_mention_action_indices or []),
            decisive_signal=float(m.decisive_signal),
        )
        for m in row.mentions
    ]

    return DecisionTrace(
        schema_version=row.schema_version,
        input_state=input_state,
        events=events,
        linked_prs=linked_prs,
        outcome=outcome,
        mention_events=mentions,
        trajectory_type_code=row.trajectory_type_code,  # type: ignore[arg-type]
    )


# Re-export to make WriteConflict usable from this module
__all__ = ["PostgresTraceRepository", "WriteConflict"]
