from __future__ import annotations

from dataclasses import dataclass

from .baseline import popularity_ranking, predict
from .corpus import Trace
from .kernel import KernelWeights

SKIP_CLOSURES = {"closed_other", "closed_stale"}


@dataclass(slots=True)
class EvalResult:
    config_name: str
    recall_at_5: float
    recall_at_10: float
    n_evaluable: int
    n_skipped: int


def _split(corpus: list[Trace], ratio: float = 0.8) -> tuple[list[Trace], list[Trace]]:
    sorted_corpus = sorted(corpus, key=lambda t: t.opened_at)
    n = len(sorted_corpus)
    cut = int(n * ratio)
    return sorted_corpus[:cut], sorted_corpus[cut:]


def _ground_truth(trace: Trace) -> set[str]:
    return {login for login, sig in trace.mentions.items() if sig > 0}


def _evaluable(trace: Trace) -> bool:
    if trace.closure_type in SKIP_CLOSURES:
        return False
    return any(sig > 0 for sig in trace.mentions.values())


def evaluate_kernel(corpus: list[Trace], weights: KernelWeights, name: str) -> EvalResult:
    train, test = _split(corpus)
    hits_5 = 0
    hits_10 = 0
    n_eval = 0
    n_skip = 0
    for tr in test:
        if not _evaluable(tr):
            n_skip += 1
            continue
        gt = _ground_truth(tr)
        ranked = predict(tr.input_state, train, weights)
        top5 = {l for l, _ in ranked[:5]}
        top10 = {l for l, _ in ranked[:10]}
        if top5 & gt:
            hits_5 += 1
        if top10 & gt:
            hits_10 += 1
        n_eval += 1
    if n_eval == 0:
        return EvalResult(name, 0.0, 0.0, 0, n_skip)
    return EvalResult(name, hits_5 / n_eval, hits_10 / n_eval, n_eval, n_skip)


def evaluate_popularity(corpus: list[Trace]) -> EvalResult:
    train, test = _split(corpus)
    ranked = popularity_ranking(train)
    top5 = {l for l, _ in ranked[:5]}
    top10 = {l for l, _ in ranked[:10]}
    hits_5 = 0
    hits_10 = 0
    n_eval = 0
    n_skip = 0
    for tr in test:
        if not _evaluable(tr):
            n_skip += 1
            continue
        gt = _ground_truth(tr)
        if top5 & gt:
            hits_5 += 1
        if top10 & gt:
            hits_10 += 1
        n_eval += 1
    if n_eval == 0:
        return EvalResult("global-popularity", 0.0, 0.0, 0, n_skip)
    return EvalResult("global-popularity", hits_5 / n_eval, hits_10 / n_eval, n_eval, n_skip)
