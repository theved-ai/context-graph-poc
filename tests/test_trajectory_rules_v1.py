from datetime import datetime, timedelta, timezone

from cg.assemble.strategies.trajectory_rules_v1 import TrajectoryTypeV1
from cg.schema.types import Event, Outcome, UserRef

T0 = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)


def _comment(actor, role, offset_s, body="hi"):
    return Event(
        T0 + timedelta(seconds=offset_s),
        UserRef(actor, role),
        "comment",
        None,
        {"body": body, "body_files_extracted": [], "reasoning_role": "discussion"},
    )


def _close(actor, role, offset_s, state_reason):
    return Event(
        T0 + timedelta(seconds=offset_s),
        UserRef(actor, role),
        "close",
        None,
        {"state_reason": state_reason},
    )


def _outcome(closure_type, closer_id, closer_role, state_reason=None, closed_at_offset_s=3600):
    return Outcome(
        closure_type=closure_type,
        state_reason=state_reason,
        closed_by=UserRef(closer_id, closer_role),
        closed_at=T0 + timedelta(seconds=closed_at_offset_s),
        time_to_close_seconds=closed_at_offset_s,
        reopen_count=0,
    )


def test_e1_author_closes_own():
    opener = UserRef("zoe", "ext_member")
    events = [_comment("zoe", "ext_member", 0), _close("zoe", "ext_member", 3600, None)]
    outcome = _outcome("closed_other", "zoe", "ext_member")
    code = TrajectoryTypeV1().classify(events, outcome, [], opener)
    assert code == "E1"


def test_e2_closed_other_opener_not_closer():
    opener = UserRef("zoe", "ext_member")
    events = [_comment("zoe", "ext_member", 0), _close("alice", "comm_member", 3600, None)]
    outcome = _outcome("closed_other", "alice", "comm_member")
    code = TrajectoryTypeV1().classify(events, outcome, [], opener)
    assert code == "E2"


def test_f1_resolved_no_code_with_closer_comment():
    # Issue-33 shape: ext opener, comm closer who commented before close.
    opener = UserRef("zoe", "ext_member")
    events = [
        _comment("zoe", "ext_member", 0),
        _comment("alice", "comm_member", 600, body="not a langgraph issue"),
        _close("alice", "comm_member", 3600, "completed"),
    ]
    outcome = _outcome("closed_resolved_no_code", "alice", "comm_member", state_reason="completed")
    code = TrajectoryTypeV1().classify(events, outcome, [], opener)
    assert code == "F1"


def test_f2_resolved_no_code_terse_close():
    # Closer didn't comment before close (still gated through somehow; here we
    # assert F2 is the fallback within group F).
    opener = UserRef("zoe", "ext_member")
    events = [
        _comment("zoe", "ext_member", 0),
        _close("alice", "comm_member", 3600, "completed"),
    ]
    outcome = _outcome("closed_resolved_no_code", "alice", "comm_member", state_reason="completed")
    code = TrajectoryTypeV1().classify(events, outcome, [], opener)
    assert code == "F2"
