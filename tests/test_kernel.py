from __future__ import annotations

import math

from cg.predict.kernel import KernelWeights, QueryInput, compute_K, jaccard


def test_jaccard_identical():
    assert jaccard({"a", "b"}, {"a", "b"}) == 1.0


def test_jaccard_disjoint():
    assert jaccard({"a"}, {"b"}) == 0.0


def test_jaccard_both_empty():
    assert jaccard(set(), set()) == 0.0


def test_jaccard_partial():
    assert math.isclose(jaccard({"a", "b"}, {"a", "c"}), 1 / 3)


def test_compute_K_files_only():
    w = KernelWeights(1.0, 0.0, 0.0)
    a = QueryInput(frozenset({"a.py", "b.py"}), frozenset(), "comm_member")
    b = QueryInput(frozenset({"a.py"}), frozenset(), "ext_member")
    # jaccard = 1/2
    assert math.isclose(compute_K(a, b, w), 0.5)


def test_compute_K_labels_only():
    w = KernelWeights(0.0, 1.0, 0.0)
    a = QueryInput(frozenset(), frozenset({"bug"}), "comm_member")
    b = QueryInput(frozenset(), frozenset({"bug"}), "ext_member")
    assert compute_K(a, b, w) == 1.0


def test_compute_K_role_only_match():
    w = KernelWeights(0.0, 0.0, 1.0)
    a = QueryInput(frozenset(), frozenset(), "comm_member")
    b = QueryInput(frozenset(), frozenset(), "comm_member")
    assert compute_K(a, b, w) == 1.0


def test_compute_K_role_only_mismatch():
    w = KernelWeights(0.0, 0.0, 1.0)
    a = QueryInput(frozenset(), frozenset(), "comm_member")
    b = QueryInput(frozenset(), frozenset(), "ext_member")
    assert compute_K(a, b, w) == 0.0


def test_compute_K_combined():
    w = KernelWeights(0.6, 0.3, 0.1)
    a = QueryInput(frozenset({"a.py"}), frozenset({"bug"}), "comm_member")
    b = QueryInput(frozenset({"a.py"}), frozenset({"bug", "x"}), "comm_member")
    # files jaccard = 1, labels jaccard = 1/2, role match = 1
    expected = 0.6 * 1.0 + 0.3 * 0.5 + 0.1 * 1.0
    assert math.isclose(compute_K(a, b, w), expected)
