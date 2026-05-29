from __future__ import annotations

from .. import config
from ..schema.types import Role, UserRef


class RoleResolver:
    def __init__(self, comm_members: set[str], bots: set[str] | None = None):
        # comm_members = public org members ∪ authority fallback (closers + mergers)
        self._comm = comm_members
        self._bots = set(config.BOT_ALLOWLIST) | (bots or set())

    def resolve(self, login: str | None, github_user_type: str | None = None) -> UserRef:
        if not login:
            return UserRef(user_id="<unknown>", role="ext_member")
        if login in self._bots or login.endswith("[bot]") or github_user_type == "Bot":
            return UserRef(user_id=login, role="bot")
        role: Role = "comm_member" if login in self._comm else "ext_member"
        return UserRef(user_id=login, role=role)

    def apply_label_overlay(self, user: UserRef, labels: list[str]) -> UserRef:
        """Per-issue label override for the issue author only — see trace_schema §2."""
        label_names = {label.lower() for label in labels}
        if any(lbl.lower() in label_names for lbl in config.INTERNAL_LABELS):
            return UserRef(user_id=user.user_id, role="comm_member")
        if any(lbl.lower() in label_names for lbl in config.EXTERNAL_LABELS):
            return UserRef(user_id=user.user_id, role="ext_member")
        return user
