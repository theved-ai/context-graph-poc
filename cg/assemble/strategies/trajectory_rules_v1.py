from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from ...schema.types import Event, LinkedPR, Outcome, TrajectoryTypeCode, UserRef


@dataclass
class TrajectoryRule:
    code: TrajectoryTypeCode
    predicate: Callable[[list[Event], Outcome, list[LinkedPR]], bool]


def _opener(events: list[Event]) -> UserRef | None:
    # The opener identity is encoded by the very first non-bot event when state_at_open is absent;
    # in practice we resolve it from the input_state outside this module. Here we infer from
    # the first mention/comment author if any. Returns None if undetermined.
    for e in events:
        if isinstance(e.actor, UserRef):
            return e.actor
    return None


def _has_mention(events: list[Event]) -> bool:
    return any(e.action_type == "mention" and e.payload.get("is_body") for e in events)


def _has_any_mention(events: list[Event]) -> bool:
    return any(e.action_type == "mention" for e in events)


def _has_pr_link(events: list[Event]) -> bool:
    return any(e.action_type == "pr_link" for e in events)


def _has_request_changes_then_approve(events: list[Event]) -> bool:
    saw_request = False
    for e in events:
        if e.action_type == "review_verdict":
            v = e.payload.get("verdict")
            if v == "request_changes":
                saw_request = True
            elif v == "approve" and saw_request:
                return True
    return False


def _multi_pr_links(events: list[Event]) -> bool:
    return sum(1 for e in events if e.action_type == "pr_link") >= 2


def _pr_first(events: list[Event]) -> bool:
    """A pr_link event with the earliest timestamp (reverse-linked)."""
    if not events:
        return False
    return events[0].action_type == "pr_link"


# Group A — merged_fix --------------------------------------------------

def _a1(events: list[Event], outcome: Outcome, prs: list[LinkedPR]) -> bool:
    return outcome.closure_type == "merged_fix" and _has_any_mention(events) and _has_pr_link(events)


def _a3(events: list[Event], outcome: Outcome, prs: list[LinkedPR]) -> bool:
    if outcome.closure_type != "merged_fix":
        return False
    return _has_request_changes_then_approve(events) and any(pr.opened_by.role == "ext_member" for pr in prs)


def _a4(events: list[Event], outcome: Outcome, prs: list[LinkedPR]) -> bool:
    if outcome.closure_type != "merged_fix":
        return False
    # Author of issue is the author of a merged PR.
    issue_opener = _opener(events)
    if issue_opener is None:
        return False
    return any(pr.opened_by.user_id == issue_opener.user_id for pr in prs if pr.merged)


def _a5(events: list[Event], outcome: Outcome, prs: list[LinkedPR]) -> bool:
    if outcome.closure_type != "merged_fix":
        return False
    opener = _opener(events)
    return opener is not None and opener.role == "comm_member" and any(pr.merged for pr in prs)


def _a6(events: list[Event], outcome: Outcome, prs: list[LinkedPR]) -> bool:
    if outcome.closure_type != "merged_fix":
        return False
    # Mid-stream mention (a mention event after at least one comment, before pr_link).
    seen_comment = False
    for e in events:
        if e.action_type == "comment":
            seen_comment = True
        if e.action_type == "mention" and seen_comment and not _pr_link_seen_yet(events, e.timestamp):
            return True
    return False


def _pr_link_seen_yet(events: list[Event], cutoff) -> bool:
    return any(e.action_type == "pr_link" and e.timestamp <= cutoff for e in events)


def _a7(events: list[Event], outcome: Outcome, prs: list[LinkedPR]) -> bool:
    return outcome.closure_type == "merged_fix" and _multi_pr_links(events)


def _a8(events: list[Event], outcome: Outcome, prs: list[LinkedPR]) -> bool:
    return outcome.closure_type == "merged_fix" and _pr_first(events)


def _a2(events: list[Event], outcome: Outcome, prs: list[LinkedPR]) -> bool:
    """Self-pickup: comm-member PR opener with no mention pointing at them, merged. Fallback within merged_fix."""
    if outcome.closure_type != "merged_fix":
        return False
    return any(pr.opened_by.role == "comm_member" and pr.merged for pr in prs) and not _has_any_mention(events)


# Group B — duplicate_fix ----------------------------------------------

def _b3(events: list[Event], outcome: Outcome, prs: list[LinkedPR]) -> bool:
    if outcome.closure_type != "duplicate_fix":
        return False
    opener = _opener(events)
    return opener is not None and outcome.closed_by.user_id == opener.user_id


def _b2(events: list[Event], outcome: Outcome, prs: list[LinkedPR]) -> bool:
    if outcome.closure_type != "duplicate_fix":
        return False
    # Multiple comments before the close.
    comment_count = sum(1 for e in events if e.action_type == "comment")
    return comment_count >= 2


def _b1(events: list[Event], outcome: Outcome, prs: list[LinkedPR]) -> bool:
    return outcome.closure_type == "duplicate_fix"  # catchall in B


# Group C — closed_wontfix ---------------------------------------------

def _c2(events: list[Event], outcome: Outcome, prs: list[LinkedPR]) -> bool:
    if outcome.closure_type != "closed_wontfix":
        return False
    comment_count = sum(1 for e in events if e.action_type == "comment")
    return comment_count >= 2


def _c1(events: list[Event], outcome: Outcome, prs: list[LinkedPR]) -> bool:
    return outcome.closure_type == "closed_wontfix"


# Group D — closed_stale -----------------------------------------------

def _d2(events: list[Event], outcome: Outcome, prs: list[LinkedPR]) -> bool:
    if outcome.closure_type != "closed_stale":
        return False
    return any(e.action_type == "comment" and e.actor.role != "bot" for e in events)


def _d1(events: list[Event], outcome: Outcome, prs: list[LinkedPR]) -> bool:
    return outcome.closure_type == "closed_stale"


# Group E — closed_other -----------------------------------------------

def _e1(events: list[Event], outcome: Outcome, prs: list[LinkedPR]) -> bool:
    return outcome.closure_type == "closed_other"


RULES_V1: list[TrajectoryRule] = [
    # Specific-before-general inside each group.
    TrajectoryRule("A8", _a8),
    TrajectoryRule("A7", _a7),
    TrajectoryRule("A4", _a4),
    TrajectoryRule("A5", _a5),
    TrajectoryRule("A3", _a3),
    TrajectoryRule("A6", _a6),
    TrajectoryRule("A1", _a1),
    TrajectoryRule("A2", _a2),
    TrajectoryRule("B3", _b3),
    TrajectoryRule("B2", _b2),
    TrajectoryRule("B1", _b1),
    TrajectoryRule("C2", _c2),
    TrajectoryRule("C1", _c1),
    TrajectoryRule("D2", _d2),
    TrajectoryRule("D1", _d1),
    TrajectoryRule("E1", _e1),
]


class TrajectoryTypeV1:
    name = "trajectory_type_v1"

    def __init__(self, rules: list[TrajectoryRule] | None = None):
        self._rules = rules or RULES_V1

    def classify(self, events: list[Event], outcome: Outcome, linked_prs: list[LinkedPR]) -> TrajectoryTypeCode:
        for rule in self._rules:
            if rule.predicate(events, outcome, linked_prs):
                return rule.code
        # Defensive fallback: should never hit because E1 catches closed_other.
        return "E1"
