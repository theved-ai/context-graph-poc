from __future__ import annotations

import click
from dotenv import load_dotenv

load_dotenv()

from .. import config  # noqa: E402
from ..logging_setup import configure_logging, get_logger  # noqa: E402
from .build import run_build  # noqa: E402
from .pull import run_pull  # noqa: E402
from .validate import run_validate  # noqa: E402

log = get_logger(__name__)


@click.group()
def main() -> None:
    configure_logging()


@main.command("pull")
@click.option("--max-issues", type=int, default=None, help="Limit for smoke runs")
@click.option("--repo", default=config.REPO)
def pull_cmd(max_issues: int | None, repo: str) -> None:
    run_pull(repo=repo, max_issues=max_issues)


@main.command("build")
@click.option("--max-issues", type=int, default=None)
@click.option("--repo", default=config.REPO)
@click.option("--use-llm/--no-llm", default=True)
def build_cmd(max_issues: int | None, repo: str, use_llm: bool) -> None:
    run_build(repo=repo, max_issues=max_issues, use_llm=use_llm)


@main.command("validate")
def validate_cmd() -> None:
    run_validate()


if __name__ == "__main__":
    main()
