from __future__ import annotations

import click

from ..logging_setup import get_logger
from ..persist.db import get_engine
from ..predict.baseline import predict
from ..predict.corpus import load_corpus
from ..predict.kernel import KernelWeights

log = get_logger(__name__)


def run_predict(issue: int, alpha: float, beta: float, gamma: float) -> None:
    engine = get_engine()
    corpus = load_corpus(engine)
    target = next((t for t in corpus if t.issue_id == issue), None)
    if target is None:
        click.echo(f"Issue {issue} not found in corpus.")
        return
    train = [t for t in corpus if t.issue_id != issue]
    weights = KernelWeights(alpha=alpha, beta=beta, gamma=gamma)
    ranked = predict(target.input_state, train, weights)
    gt = {l for l, sig in target.mentions.items() if sig > 0}

    click.echo(f"Issue #{issue} closure={target.closure_type}")
    click.echo(f"  files={sorted(target.input_state.files)}")
    click.echo(f"  labels={sorted(target.input_state.labels)}")
    click.echo(f"  opener_role={target.input_state.role}")
    click.echo(f"Ground truth (decisive mentions): {sorted(gt) if gt else '(none)'}")
    click.echo("Top-10 predicted:")
    top10 = ranked[:10]
    for i, (login, score) in enumerate(top10, 1):
        hit = " <-- HIT" if login in gt else ""
        click.echo(f"  {i:2d}. {login:<30s} {score:.4f}{hit}")
    if gt:
        hit5 = any(l in gt for l, _ in ranked[:5])
        hit10 = any(l in gt for l, _ in top10)
        click.echo(f"recall@5 hit: {hit5}  recall@10 hit: {hit10}")
