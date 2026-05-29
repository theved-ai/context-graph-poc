from __future__ import annotations

import json
from collections import Counter

from .. import config
from ..assemble.file_extract.pipeline import LayeredFileExtractor
from ..assemble.file_extract.stage1_path_regex import PathRegexStage
from ..assemble.file_extract.stage2_extension import ExtensionStage
from ..assemble.file_extract.stage3_repo_vocab import RepoVocabStage
from ..assemble.file_extract.stage4_proximity import ProximityStage
from ..assemble.file_extract.stage5_llm import LlmStage
from ..assemble.roles import RoleResolver
from ..assemble.trace_factory import TraceFactory
from ..exceptions import CgError
from ..ingest.adapters.pygithub_adapter import PyGithubAdapter
from ..ingest.cache import FilesystemCacheStore
from ..ingest.github_client import CachedGithubClient
from ..llm.cache import FilesystemLlmCache
from ..llm.openrouter_client import OpenRouterLlmClient
from ..logging_setup import get_logger
from ..persist.postgres_repository import PostgresTraceRepository

log = get_logger(__name__)


def run_build(*, repo: str, max_issues: int | None, use_llm: bool) -> None:
    inventory_path = config.DATA_DIR / "repo_inventory.json"
    comm_path = config.DATA_DIR / "comm_members.json"
    if not inventory_path.exists() or not comm_path.exists():
        raise CgError("Run `cg pull` first — repo_inventory.json or comm_members.json missing")

    inventory: list[str] = json.loads(inventory_path.read_text())
    inventory_set = set(inventory)
    comm_members: set[str] = set(json.loads(comm_path.read_text()))

    stages = [
        PathRegexStage(),
        ExtensionStage(),
        RepoVocabStage(inventory),
        ProximityStage(inventory),
    ]
    if use_llm and config.OPENROUTER_API_KEY:
        llm = FilesystemLlmCache(
            OpenRouterLlmClient(), config.LLM_CACHE_DIR, default_model=config.OPENROUTER_MODEL
        )
        stages.append(LlmStage(llm, inventory))
    file_extractor = LayeredFileExtractor(stages, inventory_set)

    roles = RoleResolver(comm_members=comm_members)
    cache = FilesystemCacheStore(config.CACHE_DIR)
    client = CachedGithubClient(PyGithubAdapter(config.GITHUB_TOKEN or "dummy"), cache)

    factory = TraceFactory(
        repo=repo,
        issue_fetcher=client,
        pr_fetcher=client,
        role_resolver=roles,
        file_extractor=file_extractor,
        comm_members=comm_members,
    )

    repository = PostgresTraceRepository()
    counters: Counter = Counter()
    failures: Counter = Counter()
    processed = 0

    for issue in client.list_issues(repo, state="closed", max_count=max_issues):
        try:
            trace = factory.build(issue)
            repository.upsert(trace)
            counters[trace.trajectory_type_code] += 1
            processed += 1
        except CgError as e:
            failures[type(e).__name__] += 1
            log.error("issue_failed", issue=issue.get("number"), error=str(e))
        if max_issues and processed >= max_issues:
            break

    log.info("build_complete", processed=processed,
             trajectory_counts=dict(counters), failure_counts=dict(failures))
