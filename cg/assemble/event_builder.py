from __future__ import annotations

from datetime import datetime
from typing import Iterable

from ..ports import FileExtractor
from ..schema.types import Event, LinkedPR, ReasoningRole, UserRef
from .mentions import extract_mentioned_logins
from .roles import RoleResolver


def _parse_dt(s: str | None) -> datetime | None:
    if not s:
        return None
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def _classify_reasoning(text: str) -> ReasoningRole:
    t = (text or "").lower()
    if "dup" in t and "#" in t:
        return "duplicate_pointer"
    if any(k in t for k in ("by design", "intended", "won't fix", "wontfix", "not planned")):
        return "design_rationale"
    if any(k in t for k in ("could you", "can you provide", "repro", "reproduce", "what version", "more details")):
        return "ask_clarification"
    if any(k in t for k in ("you can fix", "try this", "the fix is", "here's a patch")):
        return "fix_proposal"
    if any(k in t for k in ("stale", "marking as stale", "no activity")):
        return "stale_warning"
    return "discussion"


class EventBuilder:
    """Accumulates Event[] for one issue from heterogeneous raw sources, returns time-ordered list."""

    def __init__(self, role_resolver: RoleResolver, file_extractor: FileExtractor, comm_members: set[str]):
        self._roles = role_resolver
        self._files = file_extractor
        self._comm = comm_members
        self._events: list[Event] = []

    def add_comment(self, comment: dict) -> None:
        ts = _parse_dt(comment.get("created_at"))
        if ts is None:
            return
        user = comment.get("user") or {}
        actor = self._roles.resolve(user.get("login"), user.get("type"))
        body = comment.get("body") or ""
        self._events.append(
            Event(
                timestamp=ts,
                actor=actor,
                action_type="comment",
                target=None,
                payload={
                    "body": body,
                    "body_files_extracted": self._files.extract(body),
                    "reasoning_role": _classify_reasoning(body),
                    "comment_id": comment.get("id"),
                },
            )
        )
        # Surface @-mentions to comm members as separate mention events.
        for mentioned_login in extract_mentioned_logins(body):
            if mentioned_login not in self._comm:
                continue
            mentioned_ref = UserRef(user_id=mentioned_login, role="comm_member")
            self._events.append(
                Event(
                    timestamp=ts,
                    actor=actor,
                    action_type="mention",
                    target=mentioned_ref,
                    payload={"enclosing_comment_id": comment.get("id"), "is_body": False},
                )
            )

    def add_body_mentions(self, *, body: str, opened_at: datetime, opener: UserRef) -> None:
        for mentioned_login in extract_mentioned_logins(body):
            if mentioned_login not in self._comm:
                continue
            mentioned_ref = UserRef(user_id=mentioned_login, role="comm_member")
            self._events.append(
                Event(
                    timestamp=opened_at,
                    actor=opener,
                    action_type="mention",
                    target=mentioned_ref,
                    payload={"enclosing_comment_id": None, "is_body": True},
                )
            )

    def add_issue_event(self, raw: dict) -> None:
        ts = _parse_dt(raw.get("created_at"))
        if ts is None:
            return
        actor_dict = raw.get("actor") or {}
        actor = self._roles.resolve(actor_dict.get("login"), actor_dict.get("type"))
        event_name = raw.get("event")

        if event_name == "labeled":
            self._events.append(Event(ts, actor, "label_add", raw["label"]["name"], {}))
        elif event_name == "unlabeled":
            self._events.append(Event(ts, actor, "label_remove", raw["label"]["name"], {}))
        elif event_name == "assigned":
            assignee = raw.get("assignee") or {}
            self._events.append(
                Event(ts, actor, "assign",
                      self._roles.resolve(assignee.get("login"), assignee.get("type")), {})
            )
        elif event_name == "unassigned":
            assignee = raw.get("assignee") or {}
            self._events.append(
                Event(ts, actor, "unassign",
                      self._roles.resolve(assignee.get("login"), assignee.get("type")), {})
            )
        elif event_name == "closed":
            self._events.append(
                Event(ts, actor, "close", None, {"state_reason": raw.get("state_reason")})
            )
        elif event_name == "reopened":
            self._events.append(Event(ts, actor, "reopen", None, {}))

    def add_timeline_close(self, raw_timeline_item: dict) -> None:
        """Timeline `closed` events carry state_reason; issue events endpoint may lose it."""
        if raw_timeline_item.get("event") != "closed":
            return
        ts = _parse_dt(raw_timeline_item.get("created_at"))
        if ts is None:
            return
        actor_dict = raw_timeline_item.get("actor") or {}
        actor = self._roles.resolve(actor_dict.get("login"), actor_dict.get("type"))
        self._events.append(
            Event(ts, actor, "close", None, {"state_reason": raw_timeline_item.get("state_reason")})
        )

    def add_pr_link(self, linked_pr: LinkedPR) -> None:
        self._events.append(
            Event(
                timestamp=linked_pr.opened_at,
                actor=linked_pr.opened_by,
                action_type="pr_link",
                target=str(linked_pr.pr_id),
                payload={"link_phrase": linked_pr.closes_via_link_phrase or "timeline"},
            )
        )

    def add_review_events(self, review_events: Iterable[Event]) -> None:
        self._events.extend(review_events)

    def build(self) -> list[Event]:
        # Issue-events and timeline endpoints both emit `closed`; prefer the one whose payload
        # carries state_reason, then dedupe everything else by (ts, action, actor, target).
        by_key: dict[tuple, Event] = {}
        for e in sorted(self._events, key=lambda x: x.timestamp):
            target_key = e.target.user_id if isinstance(e.target, UserRef) else e.target
            key = (e.timestamp, e.action_type, e.actor.user_id, target_key)
            existing = by_key.get(key)
            if existing is None:
                by_key[key] = e
                continue
            if e.action_type == "close":
                existing_has_reason = existing.payload.get("state_reason") is not None
                new_has_reason = e.payload.get("state_reason") is not None
                if new_has_reason and not existing_has_reason:
                    by_key[key] = e
        return sorted(by_key.values(), key=lambda x: x.timestamp)
