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


def _mention_rec(mentioned, post_mention_actions):
    state = InputState(1, UserRef("zoe", "ext_member"), T0, "", [], [], [])
    return MentionEventRecord(
        event_index=0,
        placement="M1_early",
        mentioner=UserRef("zoe", "ext_member"),
        mentioned=mentioned,
        state_at_mention=state,
        post_mention_actions=post_mention_actions,
    )


def test_engaged_comm_responder_gets_zero_point_three():
    hint = UserRef("hinthornw", "comm_member")
    t = _trace(closure="closed_resolved_no_code", opener=UserRef("zoe", "ext_member"),
               events=[_close("bob")], prs=[])
    rec = _mention_rec(hint, [16, 24])
    assert DecisiveSignalV1().score(hint, t, rec) == 0.3


def test_engaged_responder_who_is_closer_stays_one():
    bob = UserRef("bob", "comm_member")
    t = _trace(closure="closed_resolved_no_code", opener=UserRef("zoe", "ext_member"),
               events=[_close("bob")], prs=[])
    rec = _mention_rec(bob, [1])
    assert DecisiveSignalV1().score(bob, t, rec) == 1.0


def test_engaged_responder_who_is_comm_opener_keeps_zero_point_two():
    alice = UserRef("alice", "comm_member")
    t = _trace(closure="closed_resolved_no_code", opener=alice,
               events=[_close("bob")], prs=[])
    rec = _mention_rec(alice, [2])
    # Predicate excludes opener; only issue_author credit applies.
    assert DecisiveSignalV1().score(alice, t, rec) == 0.2


def test_engaged_responder_in_non_resolution_closure_stays_zero():
    hint = UserRef("hinthornw", "comm_member")
    t = _trace(closure="closed_other", opener=UserRef("zoe", "ext_member"),
               events=[_close("bob")], prs=[])
    rec = _mention_rec(hint, [3])
    assert DecisiveSignalV1().score(hint, t, rec) == 0.0


def test_engaged_responder_with_no_post_mention_actions_stays_zero():
    hint = UserRef("hinthornw", "comm_member")
    t = _trace(closure="closed_resolved_no_code", opener=UserRef("zoe", "ext_member"),
               events=[_close("bob")], prs=[])
    rec = _mention_rec(hint, [])
    assert DecisiveSignalV1().score(hint, t, rec) == 0.0
