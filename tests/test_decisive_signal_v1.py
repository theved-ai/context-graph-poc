from datetime import datetime, timedelta, timezone

from cg.assemble.strategies.decisive_signal_v1 import DecisiveSignalV1
from cg.schema.types import (
    DecisionTrace,
    Event,
    InputState,
    LinkedPR,
    MentionEventRecord,
    Outcome,
    UserRef,
)

T0 = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)


def _trace(*, closure, opener, events, prs):
    state = InputState(1, opener, T0, "", [], [], [])
    outcome = Outcome(closure, None, opener, T0 + timedelta(hours=1), 3600, 0)
    return DecisionTrace("v0", state, events, prs, outcome, [], "A2")


def _close(actor, state_reason=None, role="comm_member"):
    return Event(T0 + timedelta(hours=1), UserRef(actor, role), "close", None, {"state_reason": state_reason})


def test_pr_author_gets_one():
    pr = LinkedPR(10, UserRef("alice", "comm_member"), T0, [], [], True,
                  UserRef("bob", "comm_member"), T0, None)
    t = _trace(closure="merged_fix", opener=UserRef("zoe", "ext_member"),
               events=[_close("bob")], prs=[pr])
    assert DecisiveSignalV1().score(UserRef("alice", "comm_member"), t) == 1.0


def test_merger_gets_zero_point_nine():
    pr = LinkedPR(10, UserRef("alice", "comm_member"), T0, [], [], True,
                  UserRef("bob", "comm_member"), T0, None)
    t = _trace(closure="merged_fix", opener=UserRef("zoe", "ext_member"),
               events=[_close("bob")], prs=[pr])
    assert DecisiveSignalV1().score(UserRef("bob", "comm_member"), t) == 0.9


def test_approver_gets_zero_point_seven():
    review = Event(T0 + timedelta(minutes=15), UserRef("carol", "comm_member"),
                   "review_verdict", UserRef("carol", "comm_member"),
                   {"pr_id": 10, "verdict": "approve", "body": ""})
    pr = LinkedPR(10, UserRef("alice", "comm_member"), T0, [], [review], True,
                  UserRef("bob", "comm_member"), T0, None)
    t = _trace(closure="merged_fix", opener=UserRef("zoe", "ext_member"),
               events=[_close("bob")], prs=[pr])
    assert DecisiveSignalV1().score(UserRef("carol", "comm_member"), t) == 0.7


def test_comm_issue_author_gets_zero_point_two_for_dup():
    t = _trace(closure="duplicate_fix", opener=UserRef("alice", "comm_member"),
               events=[_close("bob")], prs=[])
    assert DecisiveSignalV1().score(UserRef("alice", "comm_member"), t) == 0.2


def test_dup_closer_gets_one():
    t = _trace(closure="duplicate_fix", opener=UserRef("zoe", "ext_member"),
               events=[_close("bob")], prs=[])
    assert DecisiveSignalV1().score(UserRef("bob", "comm_member"), t) == 1.0


def test_ext_issue_author_no_credit():
    t = _trace(closure="merged_fix", opener=UserRef("zoe", "ext_member"),
               events=[_close("bob")], prs=[])
    assert DecisiveSignalV1().score(UserRef("zoe", "ext_member"), t) == 0.0


def test_stale_returns_zero():
    t = _trace(closure="closed_stale", opener=UserRef("alice", "comm_member"),
               events=[_close("stale[bot]", role="bot")], prs=[])
    assert DecisiveSignalV1().score(UserRef("alice", "comm_member"), t) == 0.0
