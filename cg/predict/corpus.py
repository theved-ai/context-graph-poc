from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.engine import Engine

from .kernel import QueryInput


@dataclass(slots=True)
class Trace:
    issue_id: int
    opened_at: datetime
    input_state: QueryInput
    mentions: dict[str, float]
    closure_type: str


def load_corpus(engine: Engine) -> list[Trace]:
    """Load all traces ordered by opened_at ASC."""
    sql = text(
        """
        SELECT dt.issue_id,
               dt.opened_at,
               dt.opened_by_role,
               dt.input_state,
               o.closure_type
        FROM decision_trace dt
        JOIN outcome o ON o.trace_id = dt.issue_id
        ORDER BY dt.opened_at ASC
        """
    )
    mentions_sql = text(
        """
        SELECT trace_id, mentioned_login, decisive_signal
        FROM mention_event_record
        """
    )
    traces: list[Trace] = []
    with engine.connect() as conn:
        rows = conn.execute(sql).all()
        mention_rows = conn.execute(mentions_sql).all()

    mentions_by_trace: dict[int, dict[str, float]] = {}
    for trace_id, login, sig in mention_rows:
        d = mentions_by_trace.setdefault(int(trace_id), {})
        d[login] = d.get(login, 0.0) + float(sig)

    for issue_id, opened_at, opened_role, input_state, closure_type in rows:
        files = frozenset(input_state.get("body_files_extracted") or [])
        labels = frozenset(input_state.get("initial_labels") or [])
        role = opened_role
        qi = QueryInput(files=files, labels=labels, role=role)
        traces.append(
            Trace(
                issue_id=int(issue_id),
                opened_at=opened_at,
                input_state=qi,
                mentions=mentions_by_trace.get(int(issue_id), {}),
                closure_type=closure_type,
            )
        )
    return traces
