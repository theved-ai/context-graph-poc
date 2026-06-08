from __future__ import annotations

from dataclasses import dataclass


def jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 0.0
    inter = len(a & b)
    union = len(a | b)
    if union == 0:
        return 0.0
    return inter / union


@dataclass(slots=True, frozen=True)
class KernelWeights:
    alpha: float = 0.6
    beta: float = 0.3
    gamma: float = 0.1


@dataclass(slots=True, frozen=True)
class QueryInput:
    files: frozenset[str]
    labels: frozenset[str]
    role: str


def compute_K(new_input: QueryInput, trace_input: QueryInput, w: KernelWeights) -> float:
    files_j = jaccard(set(new_input.files), set(trace_input.files))
    labels_j = jaccard(set(new_input.labels), set(trace_input.labels))
    role_match = 1.0 if new_input.role == trace_input.role else 0.0
    return w.alpha * files_j + w.beta * labels_j + w.gamma * role_match
