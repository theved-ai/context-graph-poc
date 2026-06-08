from __future__ import annotations

from datetime import datetime, timedelta, timezone

from cg.predict.corpus import Trace
from cg.predict.evaluate import _evaluable, _split, evaluate_kernel
from cg.predict.kernel import KernelWeights, QueryInput

T0 = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _trace(i, files, role, mentions, closure="merged_fix"):
    return Trace(
        issue_id=i,
        opened_at=T0 + timedelta(days=i),
        input_state=QueryInput(frozenset(files), frozenset(), role),
        mentions=mentions,
        closure_type=closure,
    )


def test_time_ordered_split_80_20():
    corpus = [_trace(i, ["a.py"], "ext_member", {"x": 1.0}) for i in range(10)]
    train, test = _split(corpus, 0.8)
    assert len(train) == 8
    assert len(test) == 2
    # Sorted ascending by opened_at
    assert train[-1].opened_at < test[0].opened_at


def test_split_orders_unsorted_input():
    a = _trace(1, ["a.py"], "ext_member", {"x": 1.0})
    b = _trace(2, ["a.py"], "ext_member", {"x": 1.0})
    c = _trace(3, ["a.py"], "ext_member", {"x": 1.0})
    train, test = _split([c, a, b], 0.67)
    assert [t.issue_id for t in train] == [1, 2]
    assert [t.issue_id for t in test] == [3]


def test_evaluable_excludes_closed_other_and_stale():
    assert not _evaluable(_trace(1, ["a.py"], "ext_member", {"x": 1.0}, closure="closed_other"))
    assert not _evaluable(_trace(2, ["a.py"], "ext_member", {"x": 1.0}, closure="closed_stale"))
    assert _evaluable(_trace(3, ["a.py"], "ext_member", {"x": 1.0}, closure="merged_fix"))


def test_evaluable_excludes_no_positive_signal():
    assert not _evaluable(_trace(1, ["a.py"], "ext_member", {"x": 0.0}))
    assert not _evaluable(_trace(2, ["a.py"], "ext_member", {}))


def test_recall_hit_calculation():
    # 8 train traces all about "a.py" with alice signal=1; 2 test, both about a.py
    train = [_trace(i, ["a.py"], "ext_member", {"alice": 1.0}) for i in range(8)]
    test = [
        _trace(100, ["a.py"], "ext_member", {"alice": 1.0}),  # alice in train -> hit
        _trace(101, ["a.py"], "ext_member", {"nobody_in_train": 1.0}),  # miss
    ]
    corpus = train + test
    w = KernelWeights(1.0, 0.0, 0.0)
    res = evaluate_kernel(corpus, w, "test")
    assert res.n_evaluable == 2
    assert res.recall_at_5 == 0.5
    assert res.recall_at_10 == 0.5


def test_recall_skips_filtered_traces():
    train = [_trace(i, ["a.py"], "ext_member", {"alice": 1.0}) for i in range(8)]
    test = [
        _trace(100, ["a.py"], "ext_member", {"alice": 1.0}, closure="closed_stale"),
        _trace(101, ["a.py"], "ext_member", {"alice": 1.0}),
    ]
    corpus = train + test
    res = evaluate_kernel(corpus, KernelWeights(1.0, 0.0, 0.0), "test")
    assert res.n_evaluable == 1
    assert res.n_skipped == 1
    assert res.recall_at_5 == 1.0
