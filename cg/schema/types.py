from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal, Optional

Role = Literal["comm_member", "ext_member", "bot"]

ActionType = Literal[
    "comment",
    "mention",
    "assign", "unassign",
    "label_add", "label_remove",
    "pr_link", "pr_unlink",
    "review_request",
    "review_verdict",
    "close",
    "reopen",
]

ReviewVerdict = Literal["approve", "request_changes", "comment"]

ReasoningRole = Literal[
    "duplicate_pointer",
    "design_rationale",
    "fix_proposal",
    "ask_clarification",
    "discussion",
    "stale_warning",
]

ClosureType = Literal[
    "merged_fix",
    "duplicate_fix",
    "closed_wontfix",
    "closed_stale",
    "closed_resolved_no_code",
    "closed_other",
]

RESOLUTION_SET: frozenset[ClosureType] = frozenset(
    {"merged_fix", "duplicate_fix", "closed_wontfix", "closed_resolved_no_code"}
)

MentionPlacement = Literal["M0_body", "M1_early", "M2_mid", "M3_post_pr", "M4_self_pickup"]

TrajectoryTypeCode = Literal[
    "A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8",
    "B1", "B2", "B3",
    "C1", "C2",
    "D1", "D2",
    "E1", "E2",
    "F1", "F2",
]


@dataclass(slots=True)
class UserRef:
    user_id: str
    role: Role


@dataclass(slots=True)
class InputState:
    issue_id: int
    opened_by: UserRef
    opened_at: datetime
    body_raw: str
    body_files_extracted: list[str]
    body_mentioned_users: list[UserRef]
    initial_labels: list[str]


@dataclass(slots=True)
class Event:
    timestamp: datetime
    actor: UserRef
    action_type: ActionType
    target: Optional[object]  # UserRef | str | None
    payload: dict = field(default_factory=dict)


@dataclass(slots=True)
class LinkedPR:
    pr_id: int
    opened_by: UserRef
    opened_at: datetime
    files_touched: list[str]
    review_history: list[Event]
    merged: bool
    merged_by: Optional[UserRef]
    merged_at: Optional[datetime]
    closes_via_link_phrase: Optional[str]


@dataclass(slots=True)
class Outcome:
    closure_type: ClosureType
    state_reason: Optional[str]
    closed_by: UserRef
    closed_at: datetime
    time_to_close_seconds: int
    reopen_count: int


@dataclass(slots=True)
class MentionEventRecord:
    event_index: int
    placement: MentionPlacement
    mentioner: Optional[UserRef]
    mentioned: UserRef
    state_at_mention: InputState
    post_mention_actions: list[int]
    decisive_signal: float = 0.0


@dataclass(slots=True)
class DecisionTrace:
    schema_version: str
    input_state: InputState
    events: list[Event]
    linked_prs: list[LinkedPR]
    outcome: Outcome
    mention_events: list[MentionEventRecord]
    trajectory_type_code: TrajectoryTypeCode
