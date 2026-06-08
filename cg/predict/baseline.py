from __future__ import annotations

from .corpus import Trace
from .kernel import KernelWeights, QueryInput, compute_K


def predict(
    query_input: QueryInput,
    corpus: list[Trace],
    weights: KernelWeights,
) -> list[tuple[str, float]]:
    numer: dict[str, float] = {}
    denom = 0.0
    for tr in corpus:
        k = compute_K(query_input, tr.input_state, weights)
        if k == 0.0:
            continue
        denom += k
        for login, signal in tr.mentions.items():
            numer[login] = numer.get(login, 0.0) + k * signal
    if denom == 0.0 or not numer:
        return []
    scored = [(login, score / denom) for login, score in numer.items()]
    # Sort by score desc, then login asc for ties.
    scored.sort(key=lambda x: (-x[1], x[0]))
    return scored


def popularity_ranking(corpus: list[Trace]) -> list[tuple[str, float]]:
    """Global popularity: rank users by total decisive_signal across corpus."""
    totals: dict[str, float] = {}
    for tr in corpus:
        for login, sig in tr.mentions.items():
            totals[login] = totals.get(login, 0.0) + sig
    scored = [(login, score) for login, score in totals.items() if score > 0]
    scored.sort(key=lambda x: (-x[1], x[0]))
    return scored
