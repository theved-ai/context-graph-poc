from datetime import datetime, timedelta, timezone

from cg.assemble.strategies.closure_v1 import ClosureV1
from cg.schema.types import Event, LinkedPR, UserRef

T0 = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)


def _close(state_reason, actor_role="comm_member", actor="alice", offset_s=3600):
    return Event(
        timestamp=T0 + timedelta(seconds=offset_s),
        actor=UserRef(actor, actor_role),
        action_type="close",
        target=None,
        payload={"state_reason": state_reason},
    )


def _open(actor="zoe"):
    return Event(T0, UserRef(actor, "ext_member"), "comment", None, {"body": "x", "body_files_extracted": [], "reasoning_role": "discussion"})


def test_merged_fix_with_merged_pr():
    pr = LinkedPR(1, UserRef("alice", "comm_member"), T0, [], [], True, UserRef("bob", "comm_member"), T0, "fixes")
    o = ClosureV1().classify([_open(), _close("completed")], [pr])
    assert o.closure_type == "merged_fix"


def test_completed_without_pr_is_other():
    o = ClosureV1().classify([_open(), _close("completed")], [])
    assert o.closure_type == "closed_other"


def test_duplicate_fix():
    o = ClosureV1().classify([_open(), _close("duplicate")], [])
    assert o.closure_type == "duplicate_fix"


def test_wontfix():
    o = ClosureV1().classify([_open(), _close("not_planned")], [])
    assert o.closure_type == "closed_wontfix"


def test_stale_when_bot_closes_with_no_reason():
    o = ClosureV1().classify([_open(), _close(None, actor_role="bot", actor="stale[bot]")], [])
    assert o.closure_type == "closed_stale"


def test_manual_close_other():
    o = ClosureV1().classify([_open(), _close(None)], [])
    assert o.closure_type == "closed_other"
