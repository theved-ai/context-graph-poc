from __future__ import annotations

from collections import Counter

from ..logging_setup import get_logger
from ..persist.postgres_repository import PostgresTraceRepository
from ..schema.types import RESOLUTION_SET

log = get_logger(__name__)


def run_validate() -> None:
    repo = PostgresTraceRepository()
    total = 0
    closure_counts: Counter = Counter()
    code_counts: Counter = Counter()
    issues_with_mentions = 0

    for trace in repo.all_traces():
        total += 1
        assert trace.input_state is not None, f"trace {total} missing input_state"
        assert trace.outcome is not None
        assert trace.trajectory_type_code
        assert trace.schema_version
        closure_counts[trace.outcome.closure_type] += 1
        code_counts[trace.trajectory_type_code] += 1
        if trace.mention_events:
            issues_with_mentions += 1
        if trace.outcome.closure_type not in RESOLUTION_SET:
            for m in trace.mention_events:
                assert m.decisive_signal == 0.0, f"non-resolution should have 0 signal: {trace.input_state.issue_id}"

    log.info("validate_complete", total=total, closure=dict(closure_counts),
             trajectory=dict(code_counts), with_mentions=issues_with_mentions)
