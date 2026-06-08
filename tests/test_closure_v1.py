from datetime import datetime, timedelta, timezone

from cg.assemble.strategies.closure_v1 import ClosureV1
from cg.schema.types import Event, LinkedPR, UserRef

T0 = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)

DEFAULT_OPENER = UserRef("zoe", "ext_member")


def _close(state_reason, actor_role="comm_member", actor="alice", offset_s=3600):
    return Event(
        timestamp=T0 + timedelta(seconds=offset_s),
        actor=UserRef(actor, actor_role),
        action_type="close",
        target=None,
        payload={"state_reason": state_reason},
    )


def _open(actor="zoe", role="ext_member"):
    return Event(T0, UserRef(actor, role), "comment", None, {"body": "x", "body_files_extracted": [], "reasoning_role": "discussion"})


def _comment(actor, role, offset_s, body="hi"):
    return Event(
        T0 + timedelta(seconds=offset_s),
        UserRef(actor, role),
        "comment",
        None,
        {"body": body, "body_files_extracted": [], "reasoning_role": "discussion"},
    )


def test_merged_fix_with_merged_pr():
    pr = LinkedPR(1, UserRef("alice", "comm_member"), T0, [], [], True, UserRef("bob", "comm_member"), T0, "fixes")
    o = ClosureV1().classify([_open(), _close("completed")], [pr], DEFAULT_OPENER)
    assert o.closure_type == "merged_fix"


def test_completed_without_pr_falls_to_other_without_engagement():
    # comm closer but no prior comment → closed_other.
    o = ClosureV1().classify([_open(), _close("completed")], [], DEFAULT_OPENER)
    assert o.closure_type == "closed_other"


def test_duplicate_fix():
    o = ClosureV1().classify([_open(), _close("duplicate")], [], DEFAULT_OPENER)
    assert o.closure_type == "duplicate_fix"


def test_wontfix():
    o = ClosureV1().classify([_open(), _close("not_planned")], [], DEFAULT_OPENER)
    assert o.closure_type == "closed_wontfix"


def test_stale_when_bot_closes_with_no_reason():
    o = ClosureV1().classify([_open(), _close(None, actor_role="bot", actor="stale[bot]")], [], DEFAULT_OPENER)
    assert o.closure_type == "closed_stale"


def test_manual_close_other():
    o = ClosureV1().classify([_open(), _close(None)], [], DEFAULT_OPENER)
    assert o.closure_type == "closed_other"


def test_resolved_no_code_when_comm_closer_commented():
    events = [
        _open(),
        _comment("alice", "comm_member", offset_s=600, body="not a langgraph issue"),
        _close("completed", actor_role="comm_member", actor="alice"),
    ]
    o = ClosureV1().classify(events, [], DEFAULT_OPENER)
    assert o.closure_type == "closed_resolved_no_code"


def test_resolved_no_code_requires_comment_engagement():
    # Comm closer but never commented before close → falls to closed_other.
    events = [_open(), _close("completed", actor_role="comm_member", actor="alice")]
    o = ClosureV1().classify(events, [], DEFAULT_OPENER)
    assert o.closure_type == "closed_other"


def test_resolved_no_code_requires_comm_closer():
    # ext_member closer with prior comment → not resolved_no_code.
    events = [
        _open(),
        _comment("ext1", "ext_member", offset_s=600),
        _close("completed", actor_role="ext_member", actor="ext1"),
    ]
    o = ClosureV1().classify(events, [], DEFAULT_OPENER)
    assert o.closure_type == "closed_other"


def test_resolved_no_code_self_resolve_falls_back():
    # Opener == closer → stays in group E even if they're comm with prior comment.
    opener = UserRef("alice", "comm_member")
    events = [
        _open(actor="alice", role="comm_member"),
        _comment("alice", "comm_member", offset_s=600),
        _close("completed", actor_role="comm_member", actor="alice"),
    ]
    o = ClosureV1().classify(events, [], opener)
    assert o.closure_type == "closed_other"
