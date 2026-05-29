from __future__ import annotations

import re
from datetime import datetime, timedelta

from ..schema.types import Event, InputState, MentionEventRecord, MentionPlacement, UserRef
from .roles import RoleResolver

_MENTION_RE = re.compile(r"(?<![A-Za-z0-9_])@([A-Za-z0-9][A-Za-z0-9_-]{0,38})")


def extract_mentioned_logins(text: str) -> list[str]:
    if not text:
        return []
    out: dict[str, None] = {}
    for m in _MENTION_RE.findall(text):
        out.setdefault(m, None)
    return list(out.keys())


def classify_placement(
    *,
    is_body: bool,
    mention_ts: datetime,
    opened_at: datetime,
    first_pr_link_ts: datetime | None,
    first_comment_ts: datetime | None,
) -> MentionPlacement:
    if is_body:
        return "M0_body"
    if first_pr_link_ts is not None and mention_ts > first_pr_link_ts:
        return "M3_post_pr"
    early_window = opened_at + timedelta(hours=2)
    if mention_ts <= early_window and (first_comment_ts is None or mention_ts <= first_comment_ts + timedelta(minutes=30)):
        return "M1_early"
    return "M2_mid"


def build_mention_events(
    *,
    events: list[Event],
    input_state: InputState,
    linked_prs: list,
    comm_members: set[str],
    role_resolver: RoleResolver,
) -> list[MentionEventRecord]:
    first_pr_link_ts = None
    first_comment_ts = None
    for e in events:
        if e.action_type == "pr_link" and first_pr_link_ts is None:
            first_pr_link_ts = e.timestamp
        if e.action_type == "comment" and first_comment_ts is None:
            first_comment_ts = e.timestamp

    records: list[MentionEventRecord] = []
    for i, e in enumerate(events):
        if e.action_type != "mention":
            continue
        mentioned = e.target if isinstance(e.target, UserRef) else None
        if mentioned is None or mentioned.user_id not in comm_members:
            continue
        is_body = bool(e.payload.get("is_body"))
        placement = classify_placement(
            is_body=is_body,
            mention_ts=e.timestamp,
            opened_at=input_state.opened_at,
            first_pr_link_ts=first_pr_link_ts,
            first_comment_ts=first_comment_ts,
        )
        post = [j for j, ev in enumerate(events) if j > i and isinstance(ev.actor, UserRef) and ev.actor.user_id == mentioned.user_id]
        records.append(
            MentionEventRecord(
                event_index=i,
                placement=placement,
                mentioner=e.actor,
                mentioned=mentioned,
                state_at_mention=input_state,
                post_mention_actions=post,
            )
        )

    # M4_self_pickup: comm-member PR opener with no prior mention pointing at them.
    already_mentioned = {r.mentioned.user_id for r in records}
    for pr in linked_prs:
        opener: UserRef = pr.opened_by
        if opener.role != "comm_member" or opener.user_id in already_mentioned:
            continue
        records.append(
            MentionEventRecord(
                event_index=-1,
                placement="M4_self_pickup",
                mentioner=None,
                mentioned=opener,
                state_at_mention=input_state,
                post_mention_actions=[],
            )
        )

    return records


__all__ = ["extract_mentioned_logins", "classify_placement", "build_mention_events"]
