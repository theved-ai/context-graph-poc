from __future__ import annotations

import math
from datetime import datetime, timedelta, timezone

from cg.predict.baseline import predict
from cg.predict.corpus import Trace
from cg.predict.kernel import KernelWeights, QueryInput

T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _trace(issue_id, files, labels, role, mentions, closure="merged_fix"):
    return Trace(
        issue_id=issue_id,
        opened_at=T0 + timedelta(days=issue_id),
        input_state=QueryInput(frozenset(files), frozenset(labels), role),
        mentions=mentions,
        closure_type=closure,
    )


def test_predict_simple_three_traces():
    w = KernelWeights(1.0, 0.0, 0.0)  # files-only for hand calc
    corpus = [
        _trace(1, ["a.py"], [], "ext_member", {"alice": 1.0}),
        _trace(2, ["b.py"], [], "ext_member", {"bob": 1.0}),
        _trace(3, ["a.py", "b.py"], [], "ext_member", {"carol": 1.0}),
    ]
    q = QueryInput(frozenset({"a.py"}), frozenset(), "ext_member")
    # K1 = jaccard({a},{a}) = 1
    # K2 = jaccard({a},{b}) = 0  (skipped)
    # K3 = jaccard({a},{a,b}) = 0.5
    # denom = 1.5
    # alice = 1 * 1 / 1.5 = 0.6666
    # carol = 0.5 * 1 / 1.5 = 0.3333
    ranked = predict(q, corpus, w)
    assert ranked[0][0] == "alice"
    assert math.isclose(ranked[0][1], 1.0 / 1.5)
    assert ranked[1][0] == "carol"
    assert math.isclose(ranked[1][1], 0.5 / 1.5)
    assert "bob" not in {l for l, _ in ranked}


def test_predict_ties_break_alphabetically():
    w = KernelWeights(1.0, 0.0, 0.0)
    corpus = [
        _trace(1, ["a.py"], [], "ext_member", {"zed": 1.0, "alice": 1.0}),
    ]
    q = QueryInput(frozenset({"a.py"}), frozenset(), "ext_member")
    ranked = predict(q, corpus, w)
    assert [l for l, _ in ranked] == ["alice", "zed"]


def test_predict_empty_corpus():
    q = QueryInput(frozenset({"a.py"}), frozenset(), "ext_member")
    assert predict(q, [], KernelWeights()) == []


def test_predict_no_overlap_returns_empty():
    w = KernelWeights(1.0, 0.0, 0.0)
    corpus = [_trace(1, ["b.py"], [], "ext_member", {"bob": 1.0})]
    q = QueryInput(frozenset({"a.py"}), frozenset(), "ext_member")
    assert predict(q, corpus, w) == []
