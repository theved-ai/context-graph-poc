from __future__ import annotations

from datetime import datetime

from .. import config
from ..ports import FileExtractor
from ..schema.types import Event, InputState, UserRef
from .mentions import extract_mentioned_logins
from .roles import RoleResolver


def build_input_state(
    *,
    issue: dict,
    issue_events: list[Event],
    role_resolver: RoleResolver,
    file_extractor: FileExtractor,
    comm_members: set[str],
) -> InputState:
    opened_at = datetime.fromisoformat(issue["created_at"].replace("Z", "+00:00"))
    snapshot_until = opened_at + config.DELTA_INITIAL

    user = issue.get("user") or {}
    opener = role_resolver.resolve(user.get("login"), user.get("type"))

    body = issue.get("body") or ""
    body_files = file_extractor.extract(body)
    body_mentions = [
        UserRef(user_id=login, role="comm_member")
        for login in extract_mentioned_logins(body)
        if login in comm_members
    ]

    initial_labels: list[str] = [label["name"] for label in issue.get("labels", [])]
    # Adjust against label_add events that landed before the snapshot window:
    label_state = set(initial_labels)
    for e in issue_events:
        if e.timestamp > snapshot_until:
            break
        if e.action_type == "label_add" and isinstance(e.target, str):
            label_state.add(e.target)
        elif e.action_type == "label_remove" and isinstance(e.target, str):
            label_state.discard(e.target)

    label_overlay_opener = role_resolver.apply_label_overlay(opener, list(label_state))

    return InputState(
        issue_id=issue["number"],
        opened_by=label_overlay_opener,
        opened_at=opened_at,
        body_raw=body,
        body_files_extracted=body_files,
        body_mentioned_users=body_mentions,
        initial_labels=sorted(label_state),
    )
