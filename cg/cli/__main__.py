from __future__ import annotations

import click
from dotenv import load_dotenv

load_dotenv()

from .. import config  # noqa: E402
from ..logging_setup import configure_logging, get_logger  # noqa: E402
from ..persist.migrate import upgrade_to_head  # noqa: E402
from .build import run_build  # noqa: E402
from .evaluate import run_evaluate  # noqa: E402
from .predict import run_predict  # noqa: E402
from .pull import run_pull  # noqa: E402
from .validate import run_validate  # noqa: E402

log = get_logger(__name__)


@click.group()
@click.option("--skip-migrate", is_flag=True, help="Skip Alembic upgrade on startup")
def main(skip_migrate: bool) -> None:
    configure_logging()
    if not skip_migrate:
        try:
            upgrade_to_head()
        except Exception as e:
            log.error("alembic_upgrade_failed", error=str(e))
            raise


@main.command("pull")
@click.option("--max-issues", type=int, default=None, help="Limit for smoke runs")
@click.option("--repo", default=config.REPO)
@click.option("--graphql/--no-graphql", default=True, help="Use the bulk GraphQL puller (default).")
def pull_cmd(max_issues: int | None, repo: str, graphql: bool) -> None:
    run_pull(repo=repo, max_issues=max_issues, graphql=graphql)


@main.command("build")
@click.option("--max-issues", type=int, default=None)
@click.option("--repo", default=config.REPO)
@click.option("--use-llm/--no-llm", default=True)
def build_cmd(max_issues: int | None, repo: str, use_llm: bool) -> None:
    run_build(repo=repo, max_issues=max_issues, use_llm=use_llm)


@main.command("validate")
def validate_cmd() -> None:
    run_validate()


@main.command("predict")
@click.option("--issue", type=int, required=True)
@click.option("--alpha", type=float, default=0.6)
@click.option("--beta", type=float, default=0.3)
@click.option("--gamma", type=float, default=0.1)
def predict_cmd(issue: int, alpha: float, beta: float, gamma: float) -> None:
    run_predict(issue=issue, alpha=alpha, beta=beta, gamma=gamma)


@main.command("evaluate")
@click.option("--alpha", type=float, default=0.6)
@click.option("--beta", type=float, default=0.3)
@click.option("--gamma", type=float, default=0.1)
@click.option("--ablate", is_flag=True)
def evaluate_cmd(alpha: float, beta: float, gamma: float, ablate: bool) -> None:
    run_evaluate(alpha=alpha, beta=beta, gamma=gamma, ablate=ablate)


if __name__ == "__main__":
    main()
