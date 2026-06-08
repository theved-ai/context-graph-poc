from __future__ import annotations

import click

from ..logging_setup import get_logger
from ..persist.db import get_engine
from ..predict.corpus import load_corpus
from ..predict.evaluate import evaluate_kernel, evaluate_popularity
from ..predict.kernel import KernelWeights

log = get_logger(__name__)


def _fmt_table(rows: list[tuple[str, float, float, int]]) -> str:
    lines = [
        "| Configuration | recall@5 | recall@10 | n_evaluable |",
        "|---|---|---|---|",
    ]
    for name, r5, r10, n in rows:
        lines.append(f"| {name} | {r5:.3f} | {r10:.3f} | {n} |")
    return "\n".join(lines)


def run_evaluate(alpha: float, beta: float, gamma: float, ablate: bool) -> None:
    engine = get_engine()
    corpus = load_corpus(engine)
    click.echo(f"Loaded {len(corpus)} traces.")

    rows: list[tuple[str, float, float, int]] = []
    if ablate:
        configs = [
            ("files-only (1.0, 0, 0)", KernelWeights(1.0, 0.0, 0.0)),
            ("labels-only (0, 1.0, 0)", KernelWeights(0.0, 1.0, 0.0)),
            ("role-only (0, 0, 1.0)", KernelWeights(0.0, 0.0, 1.0)),
            ("combined (0.6, 0.3, 0.1)", KernelWeights(0.6, 0.3, 0.1)),
        ]
        for name, w in configs:
            res = evaluate_kernel(corpus, w, name)
            rows.append((res.config_name, res.recall_at_5, res.recall_at_10, res.n_evaluable))
        pop = evaluate_popularity(corpus)
        rows.append((pop.config_name, pop.recall_at_5, pop.recall_at_10, pop.n_evaluable))
    else:
        w = KernelWeights(alpha, beta, gamma)
        name = f"kernel ({alpha}, {beta}, {gamma})"
        res = evaluate_kernel(corpus, w, name)
        rows.append((res.config_name, res.recall_at_5, res.recall_at_10, res.n_evaluable))
        pop = evaluate_popularity(corpus)
        rows.append((pop.config_name, pop.recall_at_5, pop.recall_at_10, pop.n_evaluable))

    click.echo(_fmt_table(rows))
