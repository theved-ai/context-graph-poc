from __future__ import annotations

from datetime import timedelta

from cg.assemble.trace_factory import TraceFactory
from tests.conftest import (
    T0,
    closed_event,
    closed_timeline,
    comment,
    labeled_event,
    make_issue,
    make_pr,
    review,
    xref_timeline,
)


def test_a1_mention_then_comm_fixer_merged_fix(gh, role_resolver, file_extractor, comm_members):
    """
    A1: open → label → mention(alice) → alice comments → PR(alice) merged → close completed.
    Expected: closure=merged_fix; trajectory in A group; alice's decisive_signal = 1.0 (PR author).
    """
    issue = make_issue(1, opener="zoe", body="`@alice` — failing in libs/checkpoint/sqlite.py")
    gh.issues = [issue]
    gh.events[1] = [
        labeled_event("github-actions[bot]", "bug", T0 + timedelta(seconds=60)),
        closed_event("alice", T0 + timedelta(hours=2), state_reason=None),
    ]
    gh.timelines[1] = [
        xref_timeline(pr_number=100, ts=T0 + timedelta(minutes=30)),
        closed_timeline("alice", T0 + timedelta(hours=2), state_reason="completed"),
    ]
    gh.comments[1] = [comment("alice", "I'll take this", T0 + timedelta(minutes=20))]
    gh.prs[100] = make_pr(100, opener="alice", merged=True, merged_by="bob",
                          opened_at=T0 + timedelta(minutes=30), body="Fixes #1")
    gh.pr_files[100] = [{"filename": "libs/checkpoint/sqlite.py", "status": "modified"}]
    gh.pr_reviews[100] = [review("carol", "APPROVED", T0 + timedelta(minutes=45))]
    gh.tree = ["libs/checkpoint/sqlite.py"]

    factory = TraceFactory(
        repo="x/y",
        issue_fetcher=gh,
        pr_fetcher=gh,
        role_resolver=role_resolver,
        file_extractor=file_extractor,
        comm_members=comm_members,
    )

    trace = factory.build(issue)

    assert trace.outcome.closure_type == "merged_fix"
    assert trace.trajectory_type_code in {"A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8"}
    # alice authored the merged PR.
    alice_record = next(m for m in trace.mention_events if m.mentioned.user_id == "alice")
    assert alice_record.decisive_signal == 1.0
    # body extraction caught the path.
    assert "libs/checkpoint/sqlite.py" in trace.input_state.body_files_extracted
    # carol's approval → 0.7
    from cg.assemble.strategies.decisive_signal_v1 import DecisiveSignalV1
    from cg.schema.types import UserRef
    assert DecisiveSignalV1().score(UserRef("carol", "comm_member"), trace) == 0.7


def test_d1_stale_closes_zero_signal(gh, role_resolver, file_extractor, comm_members):
    issue = make_issue(2, opener="zoe", body="generic problem")
    gh.issues = [issue]
    gh.events[2] = [
        labeled_event("github-actions[bot]", "bug", T0 + timedelta(seconds=60)),
        closed_event("stale[bot]", T0 + timedelta(days=60), state_reason=None),
    ]
    gh.timelines[2] = [
        closed_timeline("stale[bot]", T0 + timedelta(days=60), state_reason=None),
    ]
    gh.comments[2] = []
    gh.tree = []
    factory = TraceFactory(
        repo="x/y", issue_fetcher=gh, pr_fetcher=gh,
        role_resolver=role_resolver, file_extractor=file_extractor, comm_members=comm_members,
    )
    trace = factory.build(issue)
    assert trace.outcome.closure_type == "closed_stale"
    assert trace.trajectory_type_code in {"D1", "D2"}
    for m in trace.mention_events:
        assert m.decisive_signal == 0.0
